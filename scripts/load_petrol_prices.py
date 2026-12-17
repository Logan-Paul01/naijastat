"""Load an NBS 'Premium Motor Spirit (Petrol) Price Watch' workbook into the store.

Usage:
    python scripts/load_petrol_prices.py path/to/Fuel_MAY_2026.xlsx [data/naijastat.db]
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from naijastat.db import connect, upsert
from naijastat.parse import PETROL_SOURCE, parse_petrol_workbook

DEFAULT_DB = Path(__file__).resolve().parent.parent / "data" / "naijastat.db"


def main(*args):
    files = [a for a in args if not a.endswith(".db")]
    dbs = [a for a in args if a.endswith(".db")]
    if not files:
        raise SystemExit("usage: load_petrol_prices.py xlsx [xlsx ...] [db]")
    db = dbs[0] if dbs else DEFAULT_DB
    con = connect(db)
    for xlsx in files:
        obs = parse_petrol_workbook(xlsx)
        n = upsert(con, obs, source=PETROL_SOURCE)
        print(f"loaded {n} observations from {xlsx}")
    rows = con.execute(
        """SELECT level, COUNT(*) AS n, COUNT(DISTINCT period) AS periods
           FROM observations WHERE source = ?
           GROUP BY level ORDER BY level""",
        (PETROL_SOURCE,),
    ).fetchall()
    for r in rows:
        print(f"  TOTAL {r['level']}: {r['n']} rows over {r['periods']} periods")
    con.close()


if __name__ == "__main__":
    main(*sys.argv[1:])
