"""FastAPI app over the SQLite observation store."""
import sqlite3
from pathlib import Path
from fastapi import FastAPI, HTTPException, Query

from .parse import CPI_BASE, CPI_ITEMS, CPI_LEVEL, CPI_SOURCE

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "naijastat.db"
app = FastAPI(title="NaijaStat API", version="0.3.0",
              description="Nigerian official statistics as JSON. Sources: NBS Selected Food Price Watch, "
                          "NBS Premium Motor Spirit (Petrol) Price Watch, NBS Consumer Price Index (CPI).")

CPI_SERIES = {"headline": CPI_ITEMS["headline"], "food": CPI_ITEMS["food"],
              "core": CPI_ITEMS["core"], "less_farm": CPI_ITEMS["less_farm"]}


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
    level: str | None = Query(None, description="national | zone | state_extreme | national_petrol | state_petrol | zone_petrol | national_cpi"),
    measure: str | None = Query(None, description="avg | max | min | index | index_12m_avg | mom | yoy | yoy_12m_avg"),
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
def series(item: str, geography: str = Query("NIGERIA"),
           measure: str = Query("avg", description="avg for prices; for CPI items also index | index_12m_avg | mom | yoy | yoy_12m_avg")):
    con = _con()
    rows = [dict(r) for r in con.execute(
        """SELECT period, price FROM observations
           WHERE item = ? AND UPPER(geography) = UPPER(?) AND measure = ? ORDER BY period""",
        (item, geography, measure),
    )]
    con.close()
    if not rows:
        raise HTTPException(status_code=404, detail="no series for that item and geography")
    return {"item": item, "geography": geography, "measure": measure, "series": rows}


@app.get("/cpi")
def cpi(series: str | None = Query(None, description="headline | food | core | less_farm; omit for all four"),
        since: str | None = Query(None, description="Start period YYYY-MM"),
        until: str | None = Query(None, description="End period YYYY-MM")):
    """National CPI from the NBS Consumer Price Index release (base 2024 = 100).

    Each point carries the measures NBS publishes for that month: index, index_12m_avg,
    mom (%), yoy (%) and yoy_12m_avg (%). `latest` repeats index, yoy and mom for the
    last period in the response.
    """
    keys = [series] if series else list(CPI_SERIES)
    unknown = [k for k in keys if k not in CPI_SERIES]
    if unknown:
        raise HTTPException(status_code=404, detail=f"unknown CPI series: {', '.join(unknown)}")
    con = _con()
    out = {}
    for key in keys:
        item = CPI_SERIES[key]
        q = ("SELECT period, measure, price FROM observations WHERE level = ? AND item = ?")
        args = [CPI_LEVEL, item]
        if since:
            q += " AND period >= ?"; args.append(since)
        if until:
            q += " AND period <= ?"; args.append(until)
        q += " ORDER BY period"
        by_period: dict[str, dict] = {}
        for r in con.execute(q, args):
            point = by_period.setdefault(r["period"], {"period": r["period"]})
            point[r["measure"]] = r["price"]
        out[key] = list(by_period.values())
    con.close()
    latest_period = max((p["period"] for pts in out.values() for p in pts), default=None)
    latest = {}
    for key, pts in out.items():
        for p in pts:
            if p["period"] == latest_period:
                latest[key] = {m: p[m] for m in ("index", "yoy", "mom") if m in p}
                break
    return {"source": CPI_SOURCE, "base": CPI_BASE, "latest_period": latest_period,
            "latest": latest, "series": out}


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
