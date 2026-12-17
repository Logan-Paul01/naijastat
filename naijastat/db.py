import sqlite3
from pathlib import Path
from .models import Observation

SCHEMA = """
CREATE TABLE IF NOT EXISTS observations (
  period TEXT NOT NULL,
  level TEXT NOT NULL,
  geography TEXT NOT NULL,
  item TEXT NOT NULL,
  measure TEXT NOT NULL,
  price REAL NOT NULL,
  source TEXT NOT NULL DEFAULT 'NBS Selected Food Price Watch',
  PRIMARY KEY (period, level, geography, item, measure)
);
CREATE INDEX IF NOT EXISTS idx_obs_item ON observations (item, geography, period);
"""


def connect(path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(path)
    con.row_factory = sqlite3.Row
    con.executescript(SCHEMA)
    return con


def upsert(con, observations, source="NBS Selected Food Price Watch"):
    rows = [(o.period, o.level, o.geography, o.item, o.measure, o.price, source) for o in observations]
    con.executemany(
        """INSERT INTO observations (period, level, geography, item, measure, price, source)
           VALUES (?, ?, ?, ?, ?, ?, ?)
           ON CONFLICT(period, level, geography, item, measure)
           DO UPDATE SET price=excluded.price, source=excluded.source""",
        rows,
    )
    con.commit()
    return len(rows)
