"""Parse NBS price-watch Excel tables into tidy observations.

Two workbook families are handled:

1. 'Selected Food Price Watch' (NBS microdata study 162)
   The workbook has two sheets:
     * first sheet: one row per item, with columns 'Average of <Month-YY>' for
       three months, plus Highest and Lowest state (e.g. 'Abia (285.69)').
     * 'Zone All item' sheet: one row per item, one column per geopolitical zone,
       for the report month.

2. 'Premium Motor Spirit (Petrol) Price Watch' (NBS microdata study 157)
   One sheet: a state table with three month columns (e.g. May-25, Apr-26,
   May-26), a zone-average table on the right, and an 'AVERAGE' (national) row
   below the states.
"""
from __future__ import annotations

import re
from datetime import date, datetime

import openpyxl

from .models import Observation

FOOD_SOURCE = "NBS Selected Food Price Watch"
PETROL_SOURCE = "NBS Premium Motor Spirit (Petrol) Price Watch"
PETROL_ITEM = "Premium Motor Spirit (petrol), per litre"

MONTHS = {m: i for i, m in enumerate(
    ["january", "february", "march", "april", "may", "june", "july",
     "august", "september", "october", "november", "december"], start=1)}
MONTHS_SHORT = {m[:3]: i for m, i in MONTHS.items()}

AVG_RE = re.compile(r"Average of ([A-Za-z]+)[\s-]*(\d{2})", re.I)
MONTH_YEAR_RE = re.compile(r"^([A-Za-z]+)[\s-]*(\d{2}|\d{4})$")
EXTREME_RE = re.compile(r"^\s*(.+?)\s*\(([\d.,]+)\)\s*$")


def _month_num(word: str) -> int:
    w = word.lower()
    if w in MONTHS:
        return MONTHS[w]
    if w[:3] in MONTHS_SHORT:
        return MONTHS_SHORT[w[:3]]
    raise ValueError(f"unknown month: {word}")


def _period(word: str, yy: str) -> str:
    year = int(yy) if len(yy) == 4 else 2000 + int(yy)
    return f"{year:04d}-{_month_num(word):02d}"


def _num(v):
    if v is None or isinstance(v, (int, float)):
        return v
    s = str(v).strip().replace(",", "")
    try:
        return float(s)
    except ValueError:
        return None


def _clean_label(v) -> str:
    return " ".join(str(v).split())


def _align_item(label: str, canonical: set[str]) -> str:
    """Map a sheet-local item label onto the canonical main-sheet label.

    The zone sheet abbreviates one item ('Smoked fish' for 'Smoked fish
    (Mackerel)'). Align only when a single canonical label starts with
    '<label> (' so unrelated items are never merged.
    """
    if label in canonical:
        return label
    prefix = label.lower() + " ("
    matches = [c for c in canonical if c.lower().startswith(prefix)]
    return matches[0] if len(matches) == 1 else label


def parse_workbook(path: str) -> list[Observation]:
    wb = openpyxl.load_workbook(path, data_only=True)
    out: list[Observation] = []

    # --- national sheet + state extremes ---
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
    # the extremes belong to the latest month in the header
    latest_period = max(avg_cols.values()) if avg_cols else None
    main_items: set[str] = set()

    for row in rows[1:]:
        item = row[0]
        if item is None or not str(item).strip():
            continue
        item = _clean_label(item)
        main_items.add(item)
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

    # --- zone sheet ---
    if len(wb.sheetnames) > 1 and latest_period:
        ws2 = wb[wb.sheetnames[1]]
        rows2 = list(ws2.iter_rows(values_only=True))
        zones = [str(c).strip() for c in rows2[0][1:] if c is not None]
        for row in rows2[1:]:
            item = row[0]
            if item is None or not str(item).strip():
                continue
            item = _align_item(_clean_label(item), main_items)
            for i, zone in enumerate(zones, start=1):
                val = _num(row[i]) if i < len(row) else None
                if val is not None:
                    out.append(Observation(latest_period, "zone", zone.upper(), item, "avg", float(val)))

    return out


def _period_from_header(cell) -> str | None:
    if isinstance(cell, (datetime, date)):
        return f"{cell.year:04d}-{cell.month:02d}"
    if cell is None:
        return None
    s = str(cell).strip()
    m = AVG_RE.match(s)
    if m:
        return _period(m.group(1), m.group(2))
    m = MONTH_YEAR_RE.match(s)
    if m:
        return _period(m.group(1), m.group(2))
    return None


def parse_petrol_workbook(path: str) -> list[Observation]:
    """Parse an NBS 'Premium Motor Spirit (Petrol) Price Watch' workbook.

    Levels written:
      * state_petrol   - one row per state (and Abuja) for each month column
      * national_petrol - the 'AVERAGE' row, geography NIGERIA
      * zone_petrol    - the zone table, for the report (latest) month
    """
    wb = openpyxl.load_workbook(path, data_only=True)
    ws = wb[wb.sheetnames[0]]
    rows = list(ws.iter_rows(values_only=True))
    out: list[Observation] = []

    header_idx = None
    for i, row in enumerate(rows):
        if row and row[0] is not None and str(row[0]).strip().lower() == "state":
            header_idx = i
            break
    if header_idx is None:
        raise ValueError(f"no 'State' header row found in {path}")

    header = rows[header_idx]
    labels = [str(c).strip() if c is not None else "" for c in header]
    month_cols = {}
    for i, cell in enumerate(header):
        if i == 0:
            continue
        p = _period_from_header(cell)
        if p:
            month_cols[i] = p
    if not month_cols:
        raise ValueError(f"no month columns found in {path}")

    zone_col = next((i for i, h in enumerate(labels) if h.lower() == "zone"), None)
    price_col = next((i for i, h in enumerate(labels) if h.lower() == "average price"), None)
    latest_period = max(month_cols.values())

    # --- state rows, ending at the AVERAGE (national) row ---
    for row in rows[header_idx + 1:]:
        name_raw = row[0] if row else None
        if name_raw is None or not str(name_raw).strip():
            continue
        name = _clean_label(name_raw)
        upper = name.upper()
        if upper.startswith("YEAR ON YEAR") or upper.startswith("MONTH ON MONTH"):
            break
        if upper == "AVERAGE":
            for col, period in month_cols.items():
                val = _num(row[col]) if col < len(row) else None
                if val is not None:
                    out.append(Observation(period, "national_petrol", "NIGERIA",
                                           PETROL_ITEM, "avg", float(val)))
            break
        for col, period in month_cols.items():
            val = _num(row[col]) if col < len(row) else None
            if val is not None:
                out.append(Observation(period, "state_petrol", name,
                                       PETROL_ITEM, "avg", float(val)))

    # --- zone table on the right, report month only ---
    if zone_col is not None and price_col is not None:
        for row in rows[header_idx + 1:]:
            z = row[zone_col] if zone_col < len(row) else None
            if z is None or not str(z).strip():
                break
            zname = _clean_label(z)
            if "HIGHEST" in zname.upper() or "LOWEST" in zname.upper():
                break
            price = _num(row[price_col]) if price_col < len(row) else None
            if price is None:
                break
            out.append(Observation(latest_period, "zone_petrol", zname.upper(),
                                   PETROL_ITEM, "avg", float(price)))

    return out
