"""Load an NBS 'Selected Food Price Watch' Excel table into the store.

Usage: python scripts/load_food_prices.py path/to/selected-food-table.xlsx [data/naijastat.db]
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from naijastat.db import connect, upsert
from naijastat.parse import parse_workbook


def main(*args):
    xlsx = args[0]
    db = args[1] if len(args) > 1 else Path(__file__).resolve().parent.parent / "data" / "naijastat.db"
    obs = parse_workbook(xlsx)
    con = connect(db)
    n = upsert(con, obs)
    con.close()
    print(f"loaded {n} observations from {xlsx} into {db}")


if __name__ == "__main__":
    main(*sys.argv[1:])
