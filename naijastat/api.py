"""FastAPI app over the SQLite observation store."""
import sqlite3
from pathlib import Path
from fastapi import FastAPI, HTTPException, Query

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "naijastat.db"
app = FastAPI(title="NaijaStat API", version="0.2.0",
              description="Nigerian official statistics as JSON. Sources: NBS Selected Food Price Watch, NBS Premium Motor Spirit (Petrol) Price Watch.")


def _con():
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    return con


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/items")
def items():
    con = _con()
    rows = [r[0] for r in con.execute("SELECT DISTINCT item FROM observations ORDER BY item")]
    con.close()
    return {"items": rows}


@app.get("/sources")
def sources():
    con = _con()
    rows = [dict(r) for r in con.execute(
        """SELECT source, level, COUNT(*) AS rows, COUNT(DISTINCT period) AS periods,
                  MIN(period) AS first_period, MAX(period) AS last_period
           FROM observations GROUP BY source, level
           ORDER BY source, level"""
    )]
    con.close()
    return {"sources": rows}


@app.get("/prices")
def prices(
    item: str | None = Query(None, description="Exact item label, e.g. 'Tomatoes, fresh'"),
    geography: str | None = Query(None, description="NIGERIA, a zone, or a state name"),
    level: str | None = Query(None, description="national | zone | state_extreme | national_petrol | state_petrol | zone_petrol"),
    measure: str | None = Query(None, description="avg | max | min"),
    source: str | None = Query(None, description="Source name, e.g. 'NBS Selected Food Price Watch'"),
    since: str | None = Query(None, description="Start period YYYY-MM"),
    until: str | None = Query(None, description="End period YYYY-MM"),
    limit: int = Query(500, le=5000),
):
    q = "SELECT period, level, geography, item, measure, price FROM observations WHERE 1=1"
    args = []
    for col, val in (("item", item), ("geography", geography), ("level", level),
                     ("measure", measure), ("source", source)):
        if val:
            q += f" AND UPPER({col}) = UPPER(?)"
            args.append(val)
    if since:
        q += " AND period >= ?"; args.append(since)
    if until:
        q += " AND period <= ?"; args.append(until)
    q += " ORDER BY period, geography, item LIMIT ?"; args.append(limit)
    con = _con()
    rows = [dict(r) for r in con.execute(q, args)]
    con.close()
    return {"count": len(rows), "data": rows}


@app.get("/series/{item}")
def series(item: str, geography: str = Query("NIGERIA")):
    con = _con()
    rows = [dict(r) for r in con.execute(
        """SELECT period, price FROM observations
           WHERE item = ? AND UPPER(geography) = UPPER(?) AND measure = 'avg' ORDER BY period""",
        (item, geography),
    )]
    con.close()
    if not rows:
        raise HTTPException(status_code=404, detail="no series for that item and geography")
    return {"item": item, "geography": geography, "series": rows}


@app.get("/movers")
def movers(period: str | None = Query(None, description="Latest period if omitted"),
           limit: int = Query(10, le=50)):
    con = _con()
    if period is None:
        r = con.execute("SELECT MAX(period) FROM observations WHERE level='national'").fetchone()
        period = r[0] if r else None
    prev = con.execute(
        "SELECT MAX(period) FROM observations WHERE level='national' AND period < ?", (period,)).fetchone()[0]
    cur = {r["item"]: r["price"] for r in con.execute(
        "SELECT item, price FROM observations WHERE level='national' AND period=?", (period,))}
    old = {r["item"]: r["price"] for r in con.execute(
        "SELECT item, price FROM observations WHERE level='national' AND period=?", (prev,))}
    con.close()
    out = []
    for item, price in cur.items():
        if item in old and old[item]:
            out.append({"item": item, "period": period, "price": price, "prev": old[item],
                        "change_pct": round((price - old[item]) / old[item] * 100, 2)})
    out.sort(key=lambda x: x["change_pct"])
    return {"period": period, "risers": out[-limit:][::-1], "fallers": out[:limit]}
