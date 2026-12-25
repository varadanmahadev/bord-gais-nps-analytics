"""Clean the raw survey export into de-identified tables for SQL, the forecast and Power BI.

Usage: python python/01_prepare.py "<path to raw survey csv>"
The raw export holds free-text customer comments, so it is never committed. Only coded
answers, a running row number and yes/no theme flags leave this script.
"""
import re, sys
from pathlib import Path
import pandas as pd

OUT = Path(__file__).resolve().parents[1] / "data"
raw = pd.read_csv(sys.argv[1], encoding="utf-8-sig", dtype=str)
col = lambda start: next(c for c in raw.columns if c.startswith(start))

d = pd.DataFrame({"response_key": range(1, len(raw) + 1)})
# The export writes September as "Sept", which %b does not parse. Without this, the month vanishes.
d["response_date"] = pd.to_datetime(raw["DATEID"].str.replace("Sept", "Sep"), format="%d-%b-%y")
d["week_start"] = d.response_date - pd.to_timedelta(d.response_date.dt.weekday, unit="D")
d["finished"] = raw["Finished"].str.lower().eq("true").astype(int)
EASE = ["Extremely difficult", "Very difficult", "Slightly difficult", "Neither easy nor difficult",
        "Slightly easy", "Very easy", "Extremely easy"]
SAT = ["Extremely dissatisfied", "Very dissatisfied", "Slightly dissatisfied",
       "Neither satisfied nor dissatisfied", "Slightly satisfied", "Very satisfied", "Extremely satisfied"]
d["ease_score"] = raw["Net Easy"].map({v: i for i, v in enumerate(EASE, 1)}).astype("Int64")
d["satisfaction_score"] = raw["Satisfaction"].map({v: i for i, v in enumerate(SAT, 1)}).astype("Int64")
d["nps_score"] = pd.to_numeric(raw["NPS"]).astype("Int64")
d["contact_reason"] = raw[col("So we can improve our services")]
d["contact_reason"] = d.contact_reason.fillna("Not answered")
d["calls_to_resolve"] = raw[col("May we ask, how many times")].replace({"2+ times": "Three or more"}).fillna("Not answered")

ch = raw[col("We have a number of channels")]
NONE = "I did not use any other"
CH = {"Our website": "Website", "The mobile app": "Mobile app", "Email": "Email",
      "The self service option from the phone menu": "Phone self-service", "Webchat": "Webchat"}
rows = [(k, short) for k, v in zip(d.response_key, ch.fillna("")) for full, short in CH.items() if full in v]
channels = pd.DataFrame(rows, columns=["response_key", "channel"])
used = set(channels.response_key)
# Blank answers are "Not answered". They are not evidence that a channel was used.
d["prior_channel_use"] = ["Tried another channel" if k in used else "Phoned first" if NONE in str(v) else "Not answered"
                          for k, v in zip(d.response_key, ch)]

text = raw[[c for c in raw.columns if "DONE" in c]].fillna("").agg(" ".join, axis=1).str.lower()
d["has_comment"] = text.str.strip().ne("").astype(int)
THEMES = {
    "Agent quality": r"\b(helpful|polite|friendly|courteous|professional|knowledgeable|patient|pleasant|lovely|rude|agent|advisor|adviser|operator)\b",
    "Wait time": r"\b(wait(ing|ed)?|on hold|queue|hold time|long time|slow to answer)\b",
    "Unresolved issue": r"(not resolved|unresolved|still (not|no|waiting)|no resolution|never (got|received|called)|no(t)? call(ed)? back|call ?back|follow(ed)?[ -]?up)",
    "Billing and credit": r"\b(bills?|billing|billed|credit|refund|charged?|overcharged|direct debit|payments?)\b",
    "Digital problem": r"\b(website|web site|app|online|log ?in|password|webchat|chat ?bot)\b",
    "Repeat contact": r"(several times|many times|multiple (times|calls)|(called|rang|phoned|call|ring) (again|twice)|(second|third|2nd|3rd|fourth) (time|call))",
}
themes = pd.concat([pd.DataFrame({"response_key": d.response_key[text.str.contains(re.compile(p))], "theme": t})
                    for t, p in THEMES.items()])
OUT.mkdir(exist_ok=True)
d.to_csv(OUT / "fact_responses.csv", index=False)
channels.to_csv(OUT / "bridge_channel.csv", index=False)
themes.to_csv(OUT / "bridge_theme.csv", index=False)
print(len(d), "responses,", d.response_date.isna().sum(), "undated,", len(channels), "channel rows,", len(themes), "theme rows")
