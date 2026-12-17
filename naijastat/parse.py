"""Parse the NBS 'Selected Food Price Watch' Excel table into tidy observations.

The workbook has two sheets:
  * first sheet: one row per item, with columns 'Average of <Month-YY>' for
    three months, plus Highest and Lowest state (e.g. 'Abia (285.69)').
  * 'Zone All item' sheet: one row per item, one column per geopolitical zone,
    for the report month.
"""
from __future__ import annotations

import re

import openpyxl

from .models import Observation

MONTHS = {m: i for i, m in enumerate(
    ["january", "february", "march", "april", "may", "june", "july",
     "august", "september", "october", "november", "december"], start=1)}
MONTHS_SHORT = {m[:3]: i for m, i in MONTHS.items()}

AVG_RE = re.compile(r"Average of ([A-Za-z]+)[\s-]*(\d{2})", re.I)
EXTREME_RE = re.compile(r"^\s*(.+?)\s*\(([\d.,]+)\)\s*$")


def _month_num(word: str) -> int:
    w = word.lower()
    if w in MONTHS:
        return MONTHS[w]
    if w[:3] in MONTHS_SHORT:
        return MONTHS_SHORT[w[:3]]
    raise ValueError(f"unknown month: {word}")


def _period(word: str, yy: str) -> str:
    year = 2000 + int(yy)
    return f"{year:04d}-{_month_num(word):02d}"


def _num(v):
    if v is None or isinstance(v, (int, float)):
        return v
    s = str(v).strip().replace(",", "")
    try:
        return float(s)
    except ValueError:
        return None


def parse_workbook(path: str) -> list[Observation]:
    wb = openpyxl.load_workbook(path, data_only=True)
    out: list[Observation] = []

    ws = wb[wb.sheetnames[0]]
    rows = list(ws.iter_rows(values_only=True))
    header = [str(c).strip() if c is not None else "" for c in rows[0]]
    avg_cols = {}
    for i, h in enumerate(header):
        m = AVG_RE.match(h)
        if m:
            avg_cols[i] = _period(m.group(1), m.group(2))
    hi_col = header.index("Highest") if "Highest" in header else None
    lo_col = header.index("Lowest") if "Lowest" in header else None
    latest_period = max(avg_cols.values()) if avg_cols else None

    for row in rows[1:]:
        item = row[0]
        if item is None or not str(item).strip():
            continue
        item = " ".join(str(item).split())
        for col, period in avg_cols.items():
            val = _num(row[col]) if col < len(row) else None
            if val is not None:
                out.append(Observation(period, "national", "NIGERIA", item, "avg", float(val)))
        if latest_period:
            for col, measure in ((hi_col, "max"), (lo_col, "min")):
                if col is None or col >= len(row) or row[col] is None:
                    continue
                m = EXTREME_RE.match(str(row[col]))
                if m:
                    price = _num(m.group(2))
                    if price is not None:
                        out.append(Observation(latest_period, "state_extreme", m.group(1).strip(),
                                               item, measure, float(price)))

    if len(wb.sheetnames) > 1 and latest_period:
        ws2 = wb[wb.sheetnames[1]]
        rows2 = list(ws2.iter_rows(values_only=True))
        zones = [str(c).strip() for c in rows2[0][1:] if c is not None]
        for row in rows2[1:]:
            item = row[0]
            if item is None or not str(item).strip():
                continue
            item = " ".join(str(item).split())
            for i, zone in enumerate(zones, start=1):
                val = _num(row[i]) if i < len(row) else None
                if val is not None:
                    out.append(Observation(latest_period, "zone", zone.upper(), item, "avg", float(val)))

    return out
