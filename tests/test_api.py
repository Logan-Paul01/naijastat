"""Tests run on small synthetic workbooks that mimic the NBS table layouts."""
from datetime import datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from openpyxl import Workbook

from naijastat import api
from naijastat.db import connect, upsert
from naijastat.parse import PETROL_ITEM, PETROL_SOURCE, parse_petrol_workbook, parse_workbook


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


@pytest.fixture()
def client(tmp_path):
    xlsx = tmp_path / "fixture.xlsx"
    make_workbook(xlsx)
    db = tmp_path / "test.db"
    con = connect(db)
    upsert(con, parse_workbook(str(xlsx)))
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
