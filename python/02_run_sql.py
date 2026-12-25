"""Run every query in sql/ in order and save each result to sql/results/."""
import os
from pathlib import Path
import duckdb
ROOT = Path(__file__).resolve().parents[1]
os.chdir(ROOT)
(ROOT / "sql/results").mkdir(exist_ok=True)
con = duckdb.connect()
for f in sorted(Path("sql").glob("*.sql")):
    if f.name.startswith("00"):
        con.execute(f.read_text()); continue
    df = con.execute(f.read_text()).df()
    df.to_csv(f"sql/results/{f.stem}.csv", index=False)
    print(f"\n== {f.stem}\n{df.to_string(index=False)}")
