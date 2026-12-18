"""Tests run on small synthetic workbooks that mimic the NBS table layouts."""
from datetime import datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from openpyxl import Workbook

from naijastat import api
from naijastat.db import connect, upsert
from naijastat.parse import (CPI_ITEMS, CPI_LEVEL, CPI_SOURCE, PETROL_ITEM, PETROL_SOURCE,
                             parse_cpi_workbook, parse_petrol_workbook, parse_workbook)


def make_workbook(path):
    wb = Workbook()
    ws = wb.active
    ws.title = "Selected Food May 2026"
    ws.append(["Item Label", "Average of May-25", "Average of April-26", "Average of May-26",
               "MoM", "YoY", "Highest", "Lowest"])
    ws.append(["Tomatoes, fresh ", 100.0, 90.0, 120.0, 33.3, 20.0, "Lagos (150.5)", "Ekiti (80)"])
    ws.append(["Beans Brown", 200.0, 210.0, 205.0, -2.4, 2.5, "Oyo (250)", "Taraba (150)"])
    z = wb.create_sheet("Zone All item")
    z.append(["Item Label", "NORTH CENTRAL", "SOUTH WEST"])
    z.append(["Tomatoes, fresh ", 110.0, 130.0])
    z.append(["Beans Brown", 200.0, 215.0])
    wb.save(path)


def make_alias_workbook(path):
    wb = Workbook()
    ws = wb.active
    ws.append(["Item Label", "Average of May-25", "Average of April-26", "Average of May-26",
               "MoM", "YoY", "Highest", "Lowest"])
    ws.append(["Smoked fish (Mackerel)", 100.0, 110.0, 120.0, 9.1, 20.0, "Lagos (150)", "Ekiti (80)"])
    z = wb.create_sheet("Zone All item")
    z.append(["Item Label", "NORTH CENTRAL"])
    z.append(["Smoked fish", 115.0])
    wb.save(path)


def make_petrol_workbook(path):
    wb = Workbook()
    ws = wb.active
    ws.title = "Fuel MAY 2026"
    ws.append(["PREMIUM MOTOR SPIRIT AVERAGE PRICE PER LITRE MAY 2026 REPORT"])
    ws.append([None])
    ws.append(["State ", datetime(2025, 5, 1), datetime(2026, 4, 1), datetime(2026, 5, 1),
               None, "Zone", "Average Price"])
    ws.append(["Lagos", 1000.0, 1500.0, 1600.0, None, "South West", 1550.0])
    ws.append(["Kano", 900.0, 1450.0, 1500.0, None, "North West", 1500.0])
    ws.append(["Abuja", 1100.0, 1550.0, 1650.0])
    ws.append(["AVERAGE", 1000.0, 1500.0, 1583.33])
    ws.append(["Year on Year", None, None, 58.33])
    ws.append(["Month on Month", None, None, 5.56])
    zcol = 5
    ws.cell(row=12, column=zcol + 1, value="STATES WITH THE HIGHEST AVERAGE PRICES")
    ws.cell(row=13, column=zcol + 1, value="Lagos")
    ws.cell(row=13, column=zcol + 2, value=1600.0)
    wb.save(path)


def make_cpi_workbook(path):
    """CPI Table 1 layout: four 5-column blocks, fourteen months from 2025-01."""
    wb = Workbook()
    ws = wb.active
    ws.title = "Table1"
    ws.append(["Table 1 Composite Consumer Price Index (Base: 2024 = 100)"])
    ws.append([None, None, "All Items Index", None, None, None, None,
               "All Items less Farm Produce", None, None, None, None,
               "Food ", None, None, None, None,
               "All Items less Farm Produce and Energy\n(CORE)", None, None, None, None])
    ws.append([None, None] + ["Monthly", "12-Month Average", "Month-on change (%)",
                              "Year-on change (%)", "12-Month average change (%)"] * 4)
    ws.append([None, "Weights", 100, None, None, None, None, 73.41, None, None, None, None,
               27.98, None, None, None, None, 66.99, None, None, None, None])
    months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    rows = [(2025, m, i) for i, m in enumerate(months)] + [(2026, "Jan", 12), (2026, "Feb", 13)]
    for n, (year, month, i) in enumerate(rows):
        if n == 0:
            month_cell = datetime(2025, 1, 1)
        elif (year, month) == (2026, "Jan"):
            month_cell = datetime(2026, 1, 9)   # workbook leaves the year column blank
        else:
            month_cell = month
        vals = []
        for k, base in enumerate((100.0, 90.0, 80.0, 70.0)):
            vals += [round(base + i, 2), round(base + i - 0.5, 2), 1.1, 2.2, 3.3]
        ws.append([year if (month == "Jan" or n == 0) else None, month_cell] + vals)
    wb.save(path)


@pytest.fixture()
def client(tmp_path):
    xlsx = tmp_path / "fixture.xlsx"
    make_workbook(xlsx)
    cpi = tmp_path / "cpi.xlsx"
    make_cpi_workbook(cpi)
    db = tmp_path / "test.db"
    con = connect(db)
    upsert(con, parse_workbook(str(xlsx)))
    upsert(con, parse_cpi_workbook(str(cpi)), source=CPI_SOURCE)
    con.close()
    api.DB_PATH = db
    return TestClient(api.app)


def test_parse(tmp_path):
    xlsx = tmp_path / "fixture.xlsx"
    make_workbook(xlsx)
    obs = parse_workbook(str(xlsx))
    levels = {}
    for o in obs:
        levels[o.level] = levels.get(o.level, 0) + 1
    assert levels == {"national": 6, "state_extreme": 4, "zone": 4}


def test_zone_item_alias(tmp_path):
    xlsx = tmp_path / "alias.xlsx"
    make_alias_workbook(xlsx)
    obs = parse_workbook(str(xlsx))
    zone_items = {o.item for o in obs if o.level == "zone"}
    assert zone_items == {"Smoked fish (Mackerel)"}


def test_petrol_parse(tmp_path):
    xlsx = tmp_path / "fuel.xlsx"
    make_petrol_workbook(xlsx)
    obs = parse_petrol_workbook(str(xlsx))
    by_level = {}
    for o in obs:
        by_level[o.level] = by_level.get(o.level, 0) + 1
    assert by_level == {"state_petrol": 9, "national_petrol": 3, "zone_petrol": 2}
    assert {o.period for o in obs if o.level == "state_petrol"} == {"2025-05", "2026-04", "2026-05"}
    assert all(o.item == PETROL_ITEM for o in obs)
    nat = {(o.period, o.price) for o in obs if o.level == "national_petrol"}
    assert ("2026-05", 1583.33) in nat


def test_cpi_parse(tmp_path):
    xlsx = tmp_path / "cpi.xlsx"
    make_cpi_workbook(xlsx)
    obs = parse_cpi_workbook(str(xlsx))
    assert {o.level for o in obs} == {CPI_LEVEL}
    assert {o.item for o in obs} == set(CPI_ITEMS.values())
    periods = sorted({o.period for o in obs})
    assert periods[0] == "2025-01" and periods[-1] == "2026-02" and len(periods) == 14
    # every month: 4 series x (index, mom, yoy)
    assert sum(1 for o in obs if o.measure == "index") == 14 * 4
    assert sum(1 for o in obs if o.measure == "mom") == 14 * 4
    assert sum(1 for o in obs if o.measure == "yoy") == 14 * 4
    # partial 12-month windows (the workbook holds only 14 months) are skipped
    avg12 = {(o.period, o.measure) for o in obs if o.measure == "index_12m_avg"}
    assert avg12 == {(p, "index_12m_avg") for p in ("2025-12", "2026-01", "2026-02")}
    assert not any(o.measure == "yoy_12m_avg" for o in obs)
    head = {(o.period, o.measure): o.price for o in obs
            if o.item == CPI_ITEMS["headline"]}
    assert head[("2025-01", "index")] == 100.0
    assert head[("2026-02", "index")] == 113.0      # year taken from the month cell
    assert head[("2026-02", "yoy")] == 2.2


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_series(client):
    body = client.get("/series/Tomatoes, fresh").json()
    assert [p["period"] for p in body["series"]] == ["2025-05", "2026-04", "2026-05"]
    assert body["series"][-1]["price"] == 120.0


def test_state_extreme(client):
    r = client.get("/prices", params={"geography": "lagos", "level": "state_extreme"})
    assert r.json()["count"] == 1


def test_movers(client):
    body = client.get("/movers", params={"limit": 1}).json()
    assert body["period"] == "2026-05"
    assert body["risers"][0]["item"] == "Tomatoes, fresh"
    assert body["risers"][0]["change_pct"] == 33.33


def test_unknown_series(client):
    assert client.get("/series/nothing").status_code == 404


def test_cpi_endpoint(client):
    body = client.get("/cpi").json()
    assert body["base"] == "2024=100"
    assert body["latest_period"] == "2026-02"
    assert body["latest"]["headline"]["index"] == 113.0
    assert body["latest"]["food"]["yoy"] == 2.2
    assert len(body["series"]["headline"]) == 14
    last = body["series"]["core"][-1]
    assert last["period"] == "2026-02" and last["index_12m_avg"] == round(70 + 13 - 0.5, 2)
    assert "yoy_12m_avg" not in last

    only = client.get("/cpi", params={"series": "food", "since": "2026-01"}).json()
    assert list(only["series"]) == ["food"]
    assert [p["period"] for p in only["series"]["food"]] == ["2026-01", "2026-02"]
    assert client.get("/cpi", params={"series": "nope"}).status_code == 404


def test_cpi_series_and_prices(client):
    r = client.get("/series/" + CPI_ITEMS["headline"], params={"measure": "yoy"}).json()
    assert r["measure"] == "yoy"
    assert r["series"][0] == {"period": "2025-01", "price": 2.2}
    p = client.get("/prices", params={"level": CPI_LEVEL, "measure": "index",
                                      "item": CPI_ITEMS["food"], "since": "2026-02"}).json()
    assert p["count"] == 1
    assert p["data"][0]["price"] == 93.0
    src = client.get("/sources").json()["sources"]
    assert any(s["source"] == CPI_SOURCE and s["rows"] > 0 for s in src)
