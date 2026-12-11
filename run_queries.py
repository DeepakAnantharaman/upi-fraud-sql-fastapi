"""run_queries.py: runs every query in queries/, prints the results and saves them as CSV in results/.
Run: python run_queries.py            (all files)      python run_queries.py 04   (only files starting with 04)"""
import csv
import re
import sqlite3
import sys
from pathlib import Path

import build_db

ROOT = Path(__file__).parent


def blocks(path):
    """A query file holds many queries. Each one starts with a line:  -- name: something"""
    parts = re.split(r"^-- name:\s*(\S+)\s*$", path.read_text(encoding="utf-8"), flags=re.M)
    return [(parts[i], parts[i + 1].strip()) for i in range(1, len(parts), 2)]


def show(cols, rows, limit=12):
    shown = rows[:limit]
    widths = [max(len(str(c)), *(len(str(r[i])) for r in shown)) if shown else len(str(c)) for i, c in enumerate(cols)]
    print("  " + " | ".join(str(c).ljust(w) for c, w in zip(cols, widths)))
    print("  " + "-+-".join("-" * w for w in widths))
    for r in shown:
        print("  " + " | ".join(str(v).ljust(w) for v, w in zip(r, widths)))
    if len(rows) > limit:
        print(f"  ... {len(rows) - limit} more rows (full result saved in results/)")


def main(prefix=""):
    db = ROOT / "fraud.db"
    if not db.exists():
        print("fraud.db not found, building it first...")
        build_db.build()
    con = sqlite3.connect(db)
    (ROOT / "results").mkdir(exist_ok=True)
    for path in sorted((ROOT / "queries").glob(f"{prefix}*.sql")):
        print(f"\n===== {path.name} =====")
        for name, sql in blocks(path):
            cur = con.execute(sql)
            cols, rows = [d[0] for d in cur.description], cur.fetchall()
            print(f"\n-- {name} ({len(rows)} rows)")
            show(cols, rows)
            with open(ROOT / "results" / f"{path.stem}__{name}.csv", "w", newline="", encoding="utf-8") as f:
                csv.writer(f).writerows([cols, *rows])
    con.close()


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "")
