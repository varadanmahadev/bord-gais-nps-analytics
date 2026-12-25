"""Generate the Power BI project (PBIP: TMDL model + PBIR report) from the CSVs in data/.

The rows are embedded in the model, the same way Power BI's "Enter data" stores them, so the
project opens on any computer without file paths to fix.
"""
import base64, json, shutil, zlib
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PB = ROOT / "powerbi"; NAME = "BordGaisNPS"
shutil.rmtree(PB, ignore_errors=True)
SM = PB / f"{NAME}.SemanticModel"; RP = PB / f"{NAME}.Report"
def put(p, s):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(s if isinstance(s, str) else json.dumps(s, indent=2, ensure_ascii=False), encoding="utf-8")

# ---------------------------------------------------------------- data
EASE = ["Not answered", "Extremely difficult", "Very difficult", "Slightly difficult", "Neither", "Slightly easy", "Very easy", "Extremely easy"]
f = pd.read_csv(ROOT / "data/fact_responses.csv")
e = f.ease_score.fillna(0).astype(int)
resp = pd.DataFrame({
    "Response Key": f.response_key, "Date": f.response_date, "NPS Score": f.nps_score, "Ease Score": f.ease_score,
    "Satisfaction Score": f.satisfaction_score, "Ease": e.map(lambda i: EASE[i]), "Ease Order": e,
    "Contact Reason": f.contact_reason.replace({"Moving house or closing an account": "Moving or closing", "HomeCare - Boiler or Hive": "HomeCare"}),
    "Calls to Resolve": f.calls_to_resolve, "Calls Order": f.calls_to_resolve.map({"Not answered": 0, "Once": 1, "Twice": 2, "Three or more": 3}),
    "Prior Channel Use": f.prior_channel_use, "Has Comment": f.has_comment})
cal = pd.DataFrame({"d": pd.date_range("2025-01-01", "2025-12-31")})
cal = pd.DataFrame({"Date": cal.d.dt.strftime("%Y-%m-%d"), "Month": cal.d.dt.strftime("%b"), "Month Number": cal.d.dt.month,
                    "Quarter": "Q" + cal.d.dt.quarter.astype(str), "Week Start": (cal.d - pd.to_timedelta(cal.d.dt.weekday, unit="D")).dt.strftime("%Y-%m-%d"),
                    "Period": cal.d.dt.month.map(lambda m: "Jan-Aug" if m < 9 else "Sep-Dec")})
wk = pd.read_csv(ROOT / "sql/results/03_weekly_trend.csv"); fc = pd.read_csv(ROOT / "data/forecast.csv")
fn, fr = (fc[fc.metric == m].set_index("week_start") for m in ("NPS", "Responses"))
out = wk.set_index("week_start")[["nps", "nps_4wk", "responses"]].join(fn[["forecast", "low_80", "high_80"]], how="outer").join(fr[["forecast"]].rename(columns={"forecast": "rf"}), how="outer").reset_index()
out.columns = ["Week", "Weekly", "Average4", "Actual", "Expected", "Low", "High", "ExpectedResponses"]
bt = pd.read_csv(ROOT / "data/forecast_backtest.csv"); bt["method"] = bt.method.replace({"13-week straight line": "Straight line", "Average of last 4 weeks": "4-wk mean", "Average of all weeks": "Year mean", "Local level model": "Local level", "Last week repeated": "Last week"}); bt = bt[bt.metric == "NPS"][["method", "mean_abs_error"]].set_axis(["Method", "Error"], axis=1)
ch = pd.read_csv(ROOT / "data/bridge_channel.csv").set_axis(["Response Key", "Channel"], axis=1)
th = pd.read_csv(ROOT / "data/bridge_theme.csv").set_axis(["Response Key", "Theme"], axis=1)

I, D, S, T = "int64", "double", "string", "dateTime"
TABLES = {
    "Responses": (resp, {"Response Key": I, "Date": T, "NPS Score": I, "Ease Score": I, "Satisfaction Score": I, "Ease": S, "Ease Order": I,
                         "Contact Reason": S, "Calls to Resolve": S, "Calls Order": I, "Prior Channel Use": S, "Has Comment": I}),
    "Calendar": (cal, {"Date": T, "Month": S, "Month Number": I, "Quarter": S, "Week Start": T, "Period": S}),
    "Channels": (ch, {"Response Key": I, "Channel": S}), "Themes": (th, {"Response Key": I, "Theme": S}),
    "Outlook": (out, {"Week": T, "Weekly": D, "Average4": D, "Actual": I, "Expected": D, "Low": D, "High": D, "ExpectedResponses": D}),
    "Backtest": (bt, {"Method": S, "Error": D})}
SORT = {("Responses", "Ease"): "Ease Order", ("Responses", "Calls to Resolve"): "Calls Order", ("Calendar", "Month"): "Month Number"}
SHOW = {("Responses", c) for c in ["Ease", "Contact Reason", "Calls to Resolve", "Prior Channel Use"]} | {("Calendar", c) for c in cal.columns if c != "Month Number"} | {("Channels", "Channel"), ("Themes", "Theme"), ("Outlook", "Week"), ("Backtest", "Method")}
MT = {I: "Int64.Type", D: "type number", S: "type text", T: "type date"}
q = lambda n: f"'{n}'" if not n.replace("_", "").isalnum() else n

def m_source(df, types):
    rows = [[None if pd.isna(v) else str(int(v)) if types[c] == I else str(v) for c, v in zip(df.columns, r)] for r in df.itertuples(index=False)]
    c = zlib.compressobj(9, zlib.DEFLATED, -15); z = c.compress(json.dumps(rows).encode()) + c.flush()
    cols = ", ".join(f'#"{c}" = nullable text' for c in df.columns); conv = ", ".join('{"%s", %s}' % (c, MT[t]) for c, t in types.items())
    return ["let", f'    Source = Table.FromRows(Json.Document(Binary.Decompress(Binary.FromText("{base64.b64encode(z).decode()}", BinaryEncoding.Base64), Compression.Deflate)), type table [{cols}]),',
            f'    Typed = Table.TransformColumnTypes(Source, {{{conv}}}, "en-US")', "in", "    Typed"]

R = "Responses"
A = "NOT ISBLANK ( Responses[NPS Score] )"
MEASURES = [  # name, DAX, format
    ("Responses Count", "COUNTROWS ( Responses )", "#,0"),
    ("NPS Answers", "COUNT ( Responses[NPS Score] )", "#,0"),
    ("Promoters", "CALCULATE ( COUNTROWS ( Responses ), KEEPFILTERS ( Responses[NPS Score] >= 9 ) )", "#,0"),
    ("Passives", "CALCULATE ( COUNTROWS ( Responses ), KEEPFILTERS ( Responses[NPS Score] IN { 7, 8 } ) )", "#,0"),
    ("Detractors", "CALCULATE ( COUNTROWS ( Responses ), KEEPFILTERS ( Responses[NPS Score] <= 6 && " + A + " ) )", "#,0"),
    ("Detractor %", "DIVIDE ( [Detractors], [NPS Answers] )", "0%"),
    ("NPS", "IF ( [NPS Answers] > 0, 100 * DIVIDE ( [Promoters] - [Detractors], [NPS Answers] ) )", "+0.0;-0.0;0.0"),
    ("Easy %", "DIVIDE ( CALCULATE ( COUNTROWS ( Responses ), KEEPFILTERS ( Responses[Ease Score] >= 6 ) ), COUNT ( Responses[Ease Score] ) )", "0%"),
    ("Satisfaction", "AVERAGE ( Responses[Satisfaction Score] )", "0.0"),
    ("NPS Jan-Aug", "CALCULATE ( [NPS], KEEPFILTERS ( 'Calendar'[Period] = \"Jan-Aug\" ) )", "+0.0;-0.0;0.0"),
    ("NPS Sep-Dec", "CALCULATE ( [NPS], KEEPFILTERS ( 'Calendar'[Period] = \"Sep-Dec\" ) )", "+0.0;-0.0;0.0"),
    ("NPS Change", "IF ( NOT ISBLANK ( [NPS Jan-Aug] ) && NOT ISBLANK ( [NPS Sep-Dec] ), [NPS Sep-Dec] - [NPS Jan-Aug] )", "+0.0;-0.0;0.0"),
    ("Share of Detractors", "DIVIDE ( [Detractors], CALCULATE ( [Detractors], ALLSELECTED ( Responses[Ease], Responses[Ease Order] ) ) )", "0%"),
    ("Reason Impact", "VAR AllNps = CALCULATE ( [NPS], ALLSELECTED ( Responses[Contact Reason] ) ) VAR AllN = CALCULATE ( [NPS Answers], ALLSELECTED ( Responses[Contact Reason] ) ) RETURN IF ( [NPS Answers] > 0, ( [NPS] - AllNps ) * DIVIDE ( [NPS Answers], AllN ) )", "+0.0;-0.0;0.0"),
    ("Detractors Mentioning", "DIVIDE ( [Detractors], CALCULATE ( [Detractors], REMOVEFILTERS ( Themes ), Responses[Has Comment] = 1 ) )", "0%"),
    ("Promoters Mentioning", "DIVIDE ( [Promoters], CALCULATE ( [Promoters], REMOVEFILTERS ( Themes ), Responses[Has Comment] = 1 ) )", "0%"),
    ("Weekly NPS", "SUM ( Outlook[Weekly] )", "+0;-0;0"), ("4-week average", "SUM ( Outlook[Average4] )", "+0;-0;0"),
    ("Forecast", "SUM ( Outlook[Expected] )", "+0;-0;0"), ("Low (80%)", "SUM ( Outlook[Low] )", "+0;-0;0"), ("High (80%)", "SUM ( Outlook[High] )", "+0;-0;0"),
    ("Actual responses", "SUM ( Outlook[Actual] )", "#,0"), ("Forecast responses", "SUM ( Outlook[ExpectedResponses] )", "#,0"),
    ("Average miss", "SUM ( Backtest[Error] )", "0.0"),
    ("NPS Colour", 'IF ( [NPS] < 0, "#ec4647", "#257de0" )', None), ("Impact Colour", 'IF ( [Reason Impact] < 0, "#ec4647", "#257de0" )', None)]

put(PB / f"{NAME}.pbip", {"$schema": "https://developer.microsoft.com/json-schemas/fabric/pbip/pbipProperties/1.0.0/schema.json", "version": "1.0",
    "artifacts": [{"report": {"path": f"{NAME}.Report"}}], "settings": {"enableAutoRecovery": True}})
put(SM / "definition.pbism", {"version": "4.2", "settings": {}})
put(SM / "definition/database.tmdl", "database\n\tcompatibilityLevel: 1567\n")
put(SM / "definition/model.tmdl", "model Model\n\tculture: en-US\n\tdefaultPowerBIDataSourceVersion: powerBI_V3\n\tsourceQueryCulture: en-IE\n\tdataAccessOptions\n\t\tlegacyRedirects\n\t\treturnErrorValuesAsNull\n\n"
    "annotation __PBI_TimeIntelligenceEnabled = 0\n\n" + "".join(f"ref table {q(t)}\n" for t in [*TABLES, "Key Measures"]))
rel = lambda n, a, b, both=False: f"relationship {n}\n" + ("\tcrossFilteringBehavior: bothDirections\n" if both else "") + f"\tfromColumn: {a}\n\ttoColumn: {b}\n\n"
put(SM / "definition/relationships.tmdl", rel("responses_calendar", "Responses.Date", "Calendar.Date") +
    rel("channels_responses", "Channels.'Response Key'", "Responses.'Response Key'", True) + rel("themes_responses", "Themes.'Response Key'", "Responses.'Response Key'", True))
for t, (df, types) in TABLES.items():
    s = f"table {q(t)}\n" + ("\tdataCategory: Time\n" if t == "Calendar" else "") + "\n"
    for c, ty in types.items():
        s += f"\tcolumn {q(c)}\n\t\tdataType: {ty}\n"
        if (t, c) not in SHOW: s += "\t\tisHidden\n"
        if (t, c) in {("Responses", "Response Key"), ("Calendar", "Date")}: s += "\t\tisKey\n"
        if ty == T: s += "\t\tformatString: dd mmm yyyy\n"
        s += "\t\tsummarizeBy: none\n" + f"\t\tsourceColumn: {c}\n"
        if (t, c) in SORT: s += f"\t\tsortByColumn: {q(SORT[t, c])}\n"
        s += "\n"
    s += f"\tpartition {q(t)} = m\n\t\tmode: import\n\t\tsource =\n" + "".join("\t\t\t\t" + l + "\n" for l in m_source(df, types))
    put(SM / f"definition/tables/{t}.tmdl", s)
s = "table 'Key Measures'\n\n"
for n, dax, fmt in MEASURES:
    s += f"\tmeasure {q(n)} = {dax}\n" + (f"\t\tformatString: {fmt}\n" if fmt else "\t\tisHidden\n") + "\n"
s += "\tcolumn Placeholder\n\t\tdataType: string\n\t\tisHidden\n\t\tsummarizeBy: none\n\t\tsourceColumn: Placeholder\n\n\tpartition 'Key Measures' = m\n\t\tmode: import\n\t\tsource =\n\t\t\t\tlet\n\t\t\t\t    Source = #table(type table [Placeholder = text], {})\n\t\t\t\tin\n\t\t\t\t    Source\n"
put(SM / "definition/tables/Key Measures.tmdl", s)

# ---------------------------------------------------------------- report
INK, MUTED, BLUE, PALE, RED, ORANGE, AQUA, GRID, CANVAS, NAVY = "#191919", "#5c6470", "#257de0", "#b9c3d0", "#ec4647", "#f47230", "#00b894", "#e6eaf0", "#f3f6fa", "#0f2742"
lit = lambda v: {"expr": {"Literal": {"Value": v}}}
st = lambda v: lit(f"'{v}'"); b = lambda v: lit("true" if v else "false"); n = lambda v: lit(f"{v}D"); col = lambda h: {"solid": {"color": st(h)}}
SCH = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/"
def fld(x):
    t, p = x
    k = "Measure" if t == "Key Measures" else "Column"
    return {k: {"Expression": {"SourceRef": {"Entity": t}}, "Property": p}}
M = lambda p: ("Key Measures", p)
def proj(x): return {"field": fld(x), "queryRef": ".".join(x), "nativeQueryRef": x[1]}
def container(title=None, sub=None, card=True):
    o = {"title": [{"properties": {"show": b(bool(title)), **({"text": st(title.replace("'", "''")), "fontSize": n(12), "bold": b(True), "fontColor": col(INK), "fontFamily": st("Segoe UI")} if title else {})}}],
         "background": [{"properties": {"show": b(card), **({"color": col("#ffffff"), "transparency": n(0)} if card else {})}}],
         "border": [{"properties": {"show": b(card), **({"color": col(GRID), "radius": n(10)} if card else {})}}],
         "dropShadow": [{"properties": {"show": b(False)}}], "visualHeader": [{"properties": {"show": b(False)}}]}
    if card: o["padding"] = [{"properties": {k: n(12) for k in ("top", "bottom", "left", "right")}}]
    if sub: o["subTitle"] = [{"properties": {"show": b(True), "text": st(sub.replace("'", "''")), "fontSize": n(9.5), "fontColor": col(MUTED), "fontFamily": st("Segoe UI")}}]
    return o
class Page:
    def __init__(s, pid, name): s.id, s.name, s.v = pid, name, []
    def add(s, kind, x, y, w, h, roles=None, objects=None, cont=None, sort=None, filters=None, extra=None):
        vis = {"visualType": kind}
        if roles:
            vis["query"] = {"queryState": {r: {"projections": [{**proj(f), **({"active": True} if r in ("Category", "Values") and kind != "tableEx" else {})} for f in fs]} for r, fs in roles.items()}}
            if sort: vis["query"]["sortDefinition"] = {"sort": [{"field": fld(sort[0]), "direction": sort[1]}], "isDefaultSort": False}
        vis["objects"] = objects or {}; vis["visualContainerObjects"] = cont or container(card=False); vis["drillFilterOtherVisuals"] = True; vis.update(extra or {})
        i = len(s.v); d = {"$schema": SCH + "visualContainer/2.0.0/schema.json", "name": f"{s.id}_v{i:02d}", "position": {"x": x, "y": y, "z": i * 1000, "height": h, "width": w, "tabOrder": i * 1000}, "visual": vis}
        if filters: d["filterConfig"] = {"filters": filters}
        s.v.append(d)
    def text(s, x, y, w, h, paras, card=False):
        P = [{"textRuns": [{"value": t, "textStyle": {"fontFamily": "Segoe UI", "fontSize": f"{z}pt", "color": c, **({"fontWeight": "bold"} if bold else {})}} for t, z, c, bold in runs]} for runs in paras]
        s.add("textbox", x, y, w, h, objects={"general": [{"properties": {"paragraphs": P}}]}, cont=container(card=card))
def exclude(x, val, i=0):
    a = x[0][0].lower()
    return {"name": f"flt_{x[1].replace(' ', '')}{i}", "field": fld(x), "type": "Categorical", "filter": {"Version": 2, "From": [{"Name": a, "Entity": x[0], "Type": 0}],
        "Where": [{"Condition": {"Not": {"Expression": {"In": {"Expressions": [{"Column": {"Expression": {"SourceRef": {"Source": a}}, "Property": x[1]}}], "Values": [[{"Literal": {"Value": "null" if val is None else f"'{val}'"}}]]}}}}}]}, "howCreated": "User"}
def axes(cat=True, val=False, labels=True, fmt=None, colour=None, by=None, fs=10):
    o = {"categoryAxis": [{"properties": {"show": b(cat), "showAxisTitle": b(False), "fontSize": n(fs), "labelColor": col(MUTED), "gridlineShow": b(False)}}],
         "valueAxis": [{"properties": {"show": b(val), "showAxisTitle": b(False), "fontSize": n(9), "labelColor": col(MUTED), "gridlineShow": b(val), "gridlineColor": col(GRID)}}],
         "labels": [{"properties": {"show": b(labels), "fontSize": n(10), "color": col(INK)}}], "legend": [{"properties": {"show": b(False)}}]}
    if by: o["dataPoint"] = [{"properties": {"fill": {"solid": {"color": {"expr": fld(M(by))}}}}, "selector": {"data": [{"dataViewWildcard": {"matchingOption": 1}}]}}]
    elif colour: o["dataPoint"] = [{"properties": {"fill": col(colour)}}]
    return o
def series(cols, legend=True, **k):
    o = axes(**k); o["dataPoint"] = [{"properties": {"fill": col(c)}, "selector": {"metadata": f"Key Measures.{m}"}} for m, c in cols.items()]
    o["legend"] = [{"properties": {"show": b(legend), "position": st("Top"), "fontSize": n(10), "labelColor": col(MUTED), "showTitle": b(False)}}]; return o

PAGES = [("overview", "Overview"), ("trend", "Trend and forecast"), ("effort", "Customer effort"), ("reasons", "Contact reasons"), ("channels", "Channels and comments")]
def shell(pid, name, head, slicers=True):
    p = Page(pid, name)
    p.add("shape", 0, 0, 1280, 64, objects={"shape": [{"properties": {"tileShape": st("rectangle")}}], "fill": [{"properties": {"show": b(True)}}, {"properties": {"fillColor": col(NAVY), "transparency": n(0)}, "selector": {"id": "default"}}], "outline": [{"properties": {"show": b(False)}}]})
    p.text(16, 10, 300, 46, [[("Customer NPS 2025", 17, "#ffffff", True)]])
    for i, (tid, tn) in enumerate(PAGES):
        on = tid == pid
        cont = container(card=False); cont["visualLink"] = [{"properties": {"show": b(True), "type": st("PageNavigation"), "navigationSection": st(tid)}}]
        p.add("actionButton", 384 + i * 176, 14, 172, 36, objects={"icon": [{"properties": {"show": b(False)}}], "outline": [{"properties": {"show": b(False)}}],
            "text": [{"properties": {"show": b(True)}}, {"properties": {"text": st(tn), "fontSize": n(10.5), "bold": b(on), "fontColor": col(NAVY if on else "#d5e0ee"), "fontFamily": st("Segoe UI")}, "selector": {"id": "default"}}],
            "fill": [{"properties": {"show": b(True)}}, {"properties": {"fillColor": col("#ffffff" if on else NAVY), "transparency": n(0)}, "selector": {"id": "default"}}],
            "shape": [{"properties": {"tileShape": st("rectangleRounded"), "roundEdge": n(10)}}]}, cont=cont)
    p.text(16, 72, 800 if slicers else 1248, 44, [[(head, 15, INK, True)]])
    if slicers:
        for j, (f_, lab) in enumerate([(("Calendar", "Month"), "Month"), (("Responses", "Contact Reason"), "Contact reason")]):
            p.add("slicer", 840 + j * 214, 68, 210, 56, {"Values": [f_]}, {"data": [{"properties": {"mode": st("Dropdown")}}], "selection": [{"properties": {"singleSelect": b(False), "selectAllCheckboxEnabled": b(True)}}],
                "header": [{"properties": {"show": b(True), "text": st(lab), "fontColor": col(MUTED), "textSize": n(9)}}], "items": [{"properties": {"fontColor": col(INK), "textSize": n(10)}}]},
                extra={"syncGroup": {"groupName": lab, "fieldChanges": True, "filterChanges": True}})
    return p
def kpi(p, x, w, meas, label, colour=INK, y=128, h=96):
    o = {"labels": [{"properties": {"fontSize": n(26), "color": col(colour), "fontFamily": st("Segoe UI Semibold"), "labelDisplayUnits": n(1)}}], "categoryLabels": [{"properties": {"show": b(False)}}]}
    p.add("card", x, y, w, h, {"Values": [M(meas)]}, o, container(label))
def note(p, x, y, w, h, title, lines):
    paras = [[(title, 12, INK, True)]]
    for l in lines: paras += [[(" ", 5, INK, False)], [(l, 11, "#333a44", False)]]
    p.text(x, y, w, h, paras, card=True)

sql = lambda k: pd.read_csv(ROOT / f"sql/results/{k}.csv")
hd = sql("02_headline").set_index("period"); ef = sql("05_effort").set_index("ease_score"); dr = sql("10_autumn_drop"); rp = sql("07_repeat_calls").set_index("calls_to_resolve")
info = json.loads((ROOT / "data/forecast_summary.json").read_text()); F = lambda v: f"{v:+.0f}".replace("-", "\u2212")
mix, rate = dr.total_mix_effect[0], dr.total_rate_effect[0]; hard3 = ef.share_of_detractors[[1, 2, 3]].sum()

p1 = shell("overview", "Overview", "NPS fell from about +20 to below zero in autumn 2025")
for i, (m, l, c) in enumerate([("NPS", "Net Promoter Score", BLUE), ("NPS Jan-Aug", "NPS, Jan to Aug", INK), ("NPS Sep-Dec", "NPS, Sep to Dec", RED), ("Easy %", "Found it easy", INK), ("Responses Count", "Responses", INK)]): kpi(p1, 16 + i * 251.2, 243.2, m, l, c)
p1.add("clusteredColumnChart", 16, 236, 800, 264, {"Category": [("Calendar", "Month")], "Y": [M("NPS")]}, axes(by="NPS Colour"), container("NPS by month", "Percent scoring 9 or 10, minus percent scoring 0 to 6"), (("Calendar", "Month"), "Ascending"), [exclude(("Calendar", "Month"), None)])
p1.add("hundredPercentStackedBarChart", 16, 512, 800, 192, {"Category": [("Calendar", "Period")], "Y": [M("Detractors"), M("Passives"), M("Promoters")]}, series({"Detractors": RED, "Passives": PALE, "Promoters": BLUE}), container("Promoters, passives and detractors", "Share of customers who gave a score"), (("Calendar", "Period"), "Ascending"), [exclude(("Calendar", "Period"), None)])
note(p1, 828, 236, 436, 468, "What the full year shows", [
    f"NPS was {F(hd.nps['Jan-Aug'])} from January to August and {F(hd.nps['Sep-Dec'])} from September to December. The drop starts in the week of 15 September.",
    f"Effort explains most of it. About {abs(mix):.0f} points came from more customers finding contact difficult, and {abs(rate):.0f} from lower scores at the same level of effort.",
    f"Customers who found contact difficult give {hard3:.0f}% of all detractor scores.",
    "Bill questions pull the score down more than any other contact reason.",
    "The survey does not say what changed in September. Check it against bills, price changes and staffing from that month."])
p2 = shell("trend", "Trend and forecast", "NPS is likely to stay near or below zero into February", False)
p2.add("lineChart", 16, 128, 1248, 332, {"Category": [("Outlook", "Week")], "Y": [M(x) for x in ("Weekly NPS", "4-week average", "Forecast", "Low (80%)", "High (80%)")]}, {
    **series({"Weekly NPS": PALE, "4-week average": BLUE, "Forecast": ORANGE, "Low (80%)": "#f7b48f", "High (80%)": "#f7b48f"}, labels=False, val=True),
    "lineStyles": [{"properties": {"strokeWidth": n(2)}}] + [{"properties": {"strokeWidth": n(w_), "lineStyle": st(ls)}, "selector": {"metadata": f"Key Measures.{m}"}} for m, w_, ls in [("Weekly NPS", 1, "solid"), ("4-week average", 3, "solid"), ("Forecast", 3, "solid"), ("Low (80%)", 1, "dashed"), ("High (80%)", 1, "dashed")]]},
    container("Weekly NPS and eight-week forecast", "Dashed lines mark the range that should hold about 8 weeks in 10"), (("Outlook", "Week"), "Ascending"))
p2.add("clusteredColumnChart", 16, 472, 480, 232, {"Category": [("Outlook", "Week")], "Y": [M("Actual responses"), M("Forecast responses")]}, series({"Actual responses": BLUE, "Forecast responses": ORANGE}, labels=False, val=True), container("Responses per week"), (("Outlook", "Week"), "Ascending"))
p2.add("clusteredBarChart", 508, 472, 372, 232, {"Category": [("Backtest", "Method")], "Y": [M("Average miss")]}, axes(colour=BLUE), container("Forecast methods compared", "Average miss in NPS points. Lower is better"), (M("Average miss"), "Ascending"))
note(p2, 892, 472, 372, 232, "How far to trust it", [f"Tested on weeks it had not seen, the chosen method missed by {info['NPS']['mean_abs_error']:.0f} points on average. Read it as a direction, not a target.",
    "One year of data cannot show a seasonal pattern, so a yearly autumn dip cannot be ruled out."])
p3 = shell("effort", "Customer effort", "The harder the contact, the lower the score")
p3.add("clusteredColumnChart", 16, 128, 800, 288, {"Category": [("Responses", "Ease")], "Y": [M("NPS")]}, axes(by="NPS Colour"), container("NPS by how easy the contact was"), (("Responses", "Ease"), "Ascending"), [exclude(("Responses", "Ease"), "Not answered")])
p3.add("clusteredColumnChart", 16, 428, 800, 276, {"Category": [("Responses", "Ease")], "Y": [M("Share of Detractors")]}, axes(colour=RED), container("Where detractors come from", "Share of all detractors"), (("Responses", "Ease"), "Ascending"), [exclude(("Responses", "Ease"), "Not answered")])
p3.add("clusteredColumnChart", 828, 128, 436, 288, {"Category": [("Responses", "Calls to Resolve")], "Y": [M("NPS")]}, axes(by="NPS Colour"), container("NPS by calls needed to resolve", "Customers who answered this question"), (("Responses", "Calls to Resolve"), "Ascending"), [exclude(("Responses", "Calls to Resolve"), "Not answered")])
note(p3, 828, 428, 436, 276, "What the full year shows", [f"NPS runs from {F(ef.nps[1])} when contact was extremely difficult to {F(ef.nps[7])} when it was extremely easy.",
    f"Solving the issue in one call goes with an NPS of {F(rp.nps['Once'])}. With two calls it is {F(rp.nps['Twice'])}, and with three or more it is {F(rp.nps['Three or more'])}.",
    "These are links, not proof of cause. A hard problem can bring both extra calls and a low score."])
na = [exclude(("Responses", "Contact Reason"), "Not answered")]
p4 = shell("reasons", "Contact reasons", "Bill questions cost the most NPS points")
p4.add("clusteredBarChart", 16, 128, 618, 360, {"Category": [("Responses", "Contact Reason")], "Y": [M("Reason Impact")]}, axes(by="Impact Colour"), container("Effect on overall NPS", "Points each reason adds or takes away, given its size and score"), (M("Reason Impact"), "Ascending"), na)
p4.add("clusteredBarChart", 646, 128, 618, 360, {"Category": [("Responses", "Contact Reason")], "Y": [M("NPS")]}, axes(by="NPS Colour"), container("NPS by contact reason", "Prepayment meter and Rewards have only 29 answers each"), (M("NPS"), "Ascending"), na)
p4.add("tableEx", 16, 500, 1248, 204, {"Values": [("Responses", "Contact Reason")] + [M(x) for x in ("NPS Answers", "NPS", "Detractor %", "Easy %", "NPS Jan-Aug", "NPS Sep-Dec", "NPS Change")]},
    {"grid": [{"properties": {"gridVertical": b(False), "gridHorizontalColor": col(GRID), "rowPadding": n(3)}}], "columnHeaders": [{"properties": {"fontColor": col(MUTED), "bold": b(True), "fontSize": n(10), "backColor": col("#ffffff")}}],
     "values": [{"properties": {"fontSize": n(10), "fontColorPrimary": col(INK), "fontColorSecondary": col(INK), "backColorPrimary": col("#ffffff"), "backColorSecondary": col("#f8fafc")}}], "total": [{"properties": {"totals": b(True)}}],
     "columnWidth": [{"properties": {"value": n(250 if c[1] == "Contact Reason" else 134)}, "selector": {"metadata": ".".join(c)}} for c in [("Responses", "Contact Reason")] + [M(x) for x in ("NPS Answers", "NPS", "Detractor %", "Easy %", "NPS Jan-Aug", "NPS Sep-Dec", "NPS Change")]]}, container("Detail by reason"), (M("NPS Answers"), "Descending"), na)
p5 = shell("channels", "Channels and comments", "Webchat and email users score lowest when they end up phoning")
p5.add("clusteredBarChart", 16, 128, 618, 280, {"Category": [("Channels", "Channel")], "Y": [M("NPS")]}, axes(by="NPS Colour"), container("NPS by channel tried before phoning", "Customers can name more than one"), (M("NPS"), "Descending"))
p5.add("clusteredColumnChart", 646, 128, 618, 280, {"Category": [("Responses", "Prior Channel Use")], "Y": [M("NPS")]}, axes(by="NPS Colour"), container("Did they try another channel first?"), (M("NPS"), "Descending"), [exclude(("Responses", "Prior Channel Use"), "Not answered")])
p5.add("clusteredBarChart", 16, 420, 800, 284, {"Category": [("Themes", "Theme")], "Y": [M("Detractors Mentioning"), M("Promoters Mentioning")]}, series({"Detractors Mentioning": RED, "Promoters Mentioning": BLUE}), container("What customers write about", "Share of commenting detractors and promoters who mention each theme"), (M("Detractors Mentioning"), "Descending"))
note(p5, 828, 420, 436, 284, "What the full year shows", ["Every self-service or written channel goes with a lower score than phoning first. The survey does not say why they moved to the phone.",
    "Detractors write about bills and unresolved issues. Promoters write about helpful staff.", "Themes come from keyword matching, so treat them as approximate."])

put(RP / "definition.pbir", {"version": "4.0", "datasetReference": {"byPath": {"path": f"../{NAME}.SemanticModel"}}})
put(RP / "definition/version.json", {"$schema": SCH + "versionMetadata/1.0.0/schema.json", "version": "2.0.0"})
theme = {"name": "NPSClean", "dataColors": [BLUE, ORANGE, AQUA, "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", RED], "background": "#ffffff", "foreground": INK, "tableAccent": BLUE}
put(RP / "StaticResources/RegisteredResources/NPSClean.json", theme)
put(RP / "definition/report.json", {"$schema": SCH + "report/1.0.0/schema.json", "layoutOptimization": "None", "themeCollection": {"customTheme": {"name": "NPSClean.json", "reportVersionAtImport": "5.60", "type": "RegisteredResources"}},
    "resourcePackages": [{"name": "RegisteredResources", "type": "RegisteredResources", "items": [{"name": "NPSClean.json", "path": "NPSClean.json", "type": "CustomTheme"}]}],
    "settings": {"useStylableVisualContainerHeader": True, "exportDataMode": "AllowSummarized", "defaultDrillFilterOtherVisuals": True, "useEnhancedTooltips": True}})
P = [p1, p2, p3, p4, p5]
put(RP / "definition/pages/pages.json", {"$schema": SCH + "pagesMetadata/1.0.0/schema.json", "pageOrder": [p.id for p in P], "activePageName": "overview"})
for p in P:
    put(RP / f"definition/pages/{p.id}/page.json", {"$schema": SCH + "page/1.0.0/schema.json", "name": p.id, "displayName": p.name, "displayOption": "FitToPage", "height": 720, "width": 1280,
        "objects": {"background": [{"properties": {"color": col(CANVAS), "transparency": n(0)}}]}})
    for v in p.v: put(RP / f"definition/pages/{p.id}/visuals/{v['name']}/visual.json", v)
print(sum(len(p.v) for p in P), "visuals on", len(P), "pages")
