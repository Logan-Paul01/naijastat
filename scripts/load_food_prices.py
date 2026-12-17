"""Load NBS 'Selected Food Price Watch' Excel tables into the store.

Usage:
    python scripts/load_food_prices.py path/to/selected-food-table.xlsx [more.xlsx ...] [data/naijastat.db]

Several monthly workbooks can be passed in one run; load them oldest first so
later publications win on any revised figures. Prints counts per period and
level after loading.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from naijastat.db import connect, upsert
from naijastat.parse import FOOD_SOURCE, parse_workbook

DEFAULT_DB = Path(__file__).resolve().parent.parent / "data" / "naijastat.db"


def main(*args):
    files = [a for a in args if not a.endswith(".db")]
    dbs = [a for a in args if a.endswith(".db")]
    if not files:
        raise SystemExit("usage: load_food_prices.py xlsx [xlsx ...] [db]")
    db = dbs[0] if dbs else DEFAULT_DB
    con = connect(db)
    for xlsx in files:
        obs = parse_workbook(xlsx)
        n = upsert(con, obs, source=FOOD_SOURCE)
        print(f"loaded {n} observations from {xlsx}")
    print_counts(con)
    con.close()


def print_counts(con):
    print("counts by source/level/period:")
    rows = con.execute(
        """SELECT source, level, period, COUNT(*) AS n
           FROM observations GROUP BY source, level, period
           ORDER BY source, level, period"""
    ).fetchall()
    for r in rows:
        print(f"  {r['source']} | {r['level']:<15} | {r['period']} | {r['n']}")
    totals = con.execute(
        """SELECT source, level, COUNT(*) AS n, COUNT(DISTINCT period) AS periods
           FROM observations GROUP BY source, level ORDER BY source, level"""
    ).fetchall()
    grand = 0
    for r in totals:
        print(f"  TOTAL {r['source']} | {r['level']}: {r['n']} rows over {r['periods']} periods")
        grand += r["n"]
    print(f"  GRAND TOTAL: {grand} rows")


if __name__ == "__main__":
    main(*sys.argv[1:])
