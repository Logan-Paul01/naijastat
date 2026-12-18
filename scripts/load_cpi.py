"""Load NBS 'Consumer Price Index' workbooks into the store.

Usage:
    python scripts/load_cpi.py path/to/cpi_1New_JuLY25.xlsx [more workbooks ...] [data/naijastat.db]

Accepts the monthly NBS CPI workbooks (.xlsx, and the March 2026 .xls) from the
microdata catalogue (study NGA-NBS-CPI). Each workbook's 'Table1' sheet is the
national composite table: headline (all items), all items less farm produce,
food and core. Pass them oldest first so later publications win on any revised
figures. Prints counts per measure and level after loading.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from naijastat.db import connect, upsert
from naijastat.parse import CPI_SOURCE, parse_cpi_workbook

DEFAULT_DB = Path(__file__).resolve().parent.parent / "data" / "naijastat.db"


def main(*args):
    files = [a for a in args if not a.endswith(".db")]
    dbs = [a for a in args if a.endswith(".db")]
    if not files:
        raise SystemExit("usage: load_cpi.py workbook.xlsx|xls [...] [db]")
    db = dbs[0] if dbs else DEFAULT_DB
    con = connect(db)
    for path in files:
        obs = parse_cpi_workbook(path)
        n = upsert(con, obs, source=CPI_SOURCE)
        periods = sorted({o.period for o in obs})
        span = f"{periods[0]}..{periods[-1]}" if periods else "none"
        print(f"loaded {n} observations from {path} ({span})")
    print_counts(con)
    con.close()


def print_counts(con):
    print("CPI counts by level/measure:")
    rows = con.execute(
        """SELECT level, measure, COUNT(*) AS n, COUNT(DISTINCT period) AS periods,
                  MIN(period) AS first_period, MAX(period) AS last_period
           FROM observations WHERE source = ?
           GROUP BY level, measure ORDER BY level, measure""",
        (CPI_SOURCE,),
    ).fetchall()
    for r in rows:
        print(f"  {r['level']:<13} | {r['measure']:<13} | {r['n']:>5} rows | "
              f"{r['periods']:>3} periods | {r['first_period']}..{r['last_period']}")
    total = con.execute(
        "SELECT COUNT(*) FROM observations WHERE source = ?", (CPI_SOURCE,)
    ).fetchone()[0]
    print(f"  TOTAL {CPI_SOURCE}: {total} rows")


if __name__ == "__main__":
    main(*sys.argv[1:])
