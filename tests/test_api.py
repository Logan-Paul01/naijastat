"""Tests run on a small synthetic workbook that mimics the NBS table layout."""
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from openpyxl import Workbook

from naijastat import api
from naijastat.db import connect, upsert
from naijastat.parse import parse_workbook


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
