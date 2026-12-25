"""Forecast weekly NPS and response volume eight weeks ahead.

Weekly NPS rests on 4 to 120 answers, so much of its movement is sampling noise. The local
level model is told how noisy each week is (its squared standard error) and learns only
how fast the underlying level moves. It competes with simple baselines in a rolling-origin
backtest, and the method with the lowest error is the one that ships.
"""
import json
from pathlib import Path
import numpy as np, pandas as pd
from scipy.optimize import minimize_scalar

ROOT = Path(__file__).resolve().parents[1]
H, START = 8, 26
w = pd.read_csv(ROOT / "sql/results/03_weekly_trend.csv", parse_dates=["week_start"])
assert (w.week_start.diff().dropna() == pd.Timedelta(7, "D")).all(), "weeks are not contiguous"

def kalman(y, r, q):
    level, p, ll = y[0], r[0] + 1e4, 0.0
    for t in range(len(y)):
        if t: p += q
        f = p + r[t]; e = y[t] - level
        if t: ll -= 0.5 * (np.log(f) + e * e / f)
        k = p / f; level += k * e; p *= 1 - k
    return level, p, ll

def local_level(y, r):
    q = np.exp(minimize_scalar(lambda lq: -kalman(y, r, np.exp(lq))[2], bounds=(-6, 6), method="bounded").x)
    level, p, _ = kalman(y, r, q)
    return level, p, q

def methods(y, r, n):
    t = np.arange(len(y)); s = np.polyfit(t[-13:], y[-13:], 1, w=np.sqrt(n[-13:]))
    lvl = local_level(y, r)[0]
    return {"Last week repeated": np.full(H, y[-1]), "Average of last 4 weeks": np.full(H, np.average(y[-4:], weights=n[-4:])),
            "Average of all weeks": np.full(H, np.average(y, weights=n)),
            "13-week straight line": np.polyval(s, len(y) + np.arange(H)), "Local level model": np.full(H, lvl)}

def backtest(y, r, n):
    rows = []
    for o in range(START, len(y)):
        for name, f in methods(y[:o], r[:o], n[:o]).items():
            for h in range(min(H, len(y) - o)):
                rows.append((name, o, h + 1, y[o + h] - f[h], n[o + h]))
    return pd.DataFrame(rows, columns=["method", "origin", "horizon", "error", "answers"])

def summarise(b, metric):
    s = b.groupby("method").error.agg(mean_abs_error=lambda e: e.abs().mean(), bias="mean", forecasts="size").reset_index()
    s.insert(0, "metric", metric); return s.sort_values("mean_abs_error")

future = pd.date_range(w.week_start.iloc[-1] + pd.Timedelta(7, "D"), periods=H, freq="7D")
n = w.nps_answers.to_numpy(float); y = w.nps.to_numpy(float)
sd = np.sqrt(np.average(w.std_error**2 * n, weights=n))     # pooled spread of one answer
r = sd**2 / n                                               # stable noise estimate for small weeks
out, scores, info = [], [], {}
for metric, yy, rr, nn in [("NPS", y, r, n), ("Responses", w.responses.to_numpy(float), None, np.ones(len(w)))]:
    if rr is None: rr = np.full(len(yy), np.var(np.diff(yy)) / 2)
    b = backtest(yy, rr, nn); s = summarise(b, metric); scores.append(s)
    best = s.method.iloc[0]; f = methods(yy, rr, nn)[best]
    # 80% range comes from the errors this method actually made at each horizon, pooled over neighbours
    e = b[b.method == best]
    half = np.array([np.quantile(e[(e.horizon - h).abs() <= 1].error.abs(), 0.8) for h in range(1, H + 1)])
    half = np.maximum.accumulate(half)
    lo, hi = f - half, f + half
    if metric == "Responses": lo = np.maximum(lo, 0)
    out.append(pd.DataFrame({"metric": metric, "week_start": future, "forecast": f, "low_80": lo, "high_80": hi}))
    info[metric] = {"method": best, "mean_abs_error": round(float(s.mean_abs_error.iloc[0]), 1)}
lvl, p, q = local_level(y, r)
info["NPS"]["underlying_level_now"] = round(float(lvl), 1); info["NPS"]["level_80"] = [round(float(lvl + z * 1.2816 * np.sqrt(p)), 1) for z in (-1, 1)]
fc = pd.concat(out).round({"forecast": 1, "low_80": 1, "high_80": 1}); sc = pd.concat(scores).round(2)
fc.to_csv(ROOT / "data/forecast.csv", index=False); sc.to_csv(ROOT / "data/forecast_backtest.csv", index=False)
(ROOT / "data/forecast_summary.json").write_text(json.dumps(info, indent=2))
print(sc.to_string(index=False)); print(fc.to_string(index=False)); print(json.dumps(info, indent=1))
