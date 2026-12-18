"""Parse NBS price-watch Excel tables into tidy observations.

Three workbook families are handled:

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

3. 'Consumer Price Index' (NBS microdata study NGA-NBS-CPI, base 2024 = 100)
   The workbook's first sheet ('Table1') is the national composite table: four
   side-by-side blocks (All Items, All Items less Farm Produce, Food, Core) of
   five columns each (monthly index, 12-month average index, month-on change %,
   year-on change %, 12-month average change %), one row per month.
"""
from __future__ import annotations

import re
from datetime import date, datetime, timedelta

import openpyxl

from .models import Observation

FOOD_SOURCE = "NBS Selected Food Price Watch"
PETROL_SOURCE = "NBS Premium Motor Spirit (Petrol) Price Watch"
PETROL_ITEM = "Premium Motor Spirit (petrol), per litre"

CPI_SOURCE = "NBS Consumer Price Index (CPI)"
CPI_LEVEL = "national_cpi"
CPI_BASE = "2024=100"
CPI_ITEMS = {
    "headline": "CPI headline (all items, 2024=100)",
    "less_farm": "CPI all items less farm produce (2024=100)",
    "food": "CPI food (2024=100)",
    "core": "CPI core (all items less farm produce and energy, 2024=100)",
}
# columns of each 5-column block of the Table 1 sheet, in sheet order
CPI_MEASURES = ("index", "index_12m_avg", "mom", "yoy", "yoy_12m_avg")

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


# --- Consumer Price Index -------------------------------------------------

EXCEL_EPOCH = date(1899, 12, 30)


def _month_index(period: str) -> int:
    """Months since year 0, so two YYYY-MM periods can be subtracted."""
    y, m = period.split("-")
    return int(y) * 12 + int(m)


def _cpi_month(cell):
    """Return (month, year) for a month cell of the CPI Table 1 sheet.

    Month cells come in three shapes across the NBS workbooks: a month name
    ('Jan', 'June'), a date (Excel date cell in .xlsx, serial number in .xls),
    or a date string ('2025-02-02'). The year may be None when only a month
    name is given; the caller then uses the year column.
    """
    if isinstance(cell, datetime):
        return cell.month, cell.year
    if isinstance(cell, date):
        return cell.month, cell.year
    if isinstance(cell, bool):
        return None, None
    if isinstance(cell, (int, float)) and 30000 < float(cell) < 80000:
        d = EXCEL_EPOCH + timedelta(days=int(float(cell)))
        return d.month, d.year
    if isinstance(cell, str):
        s = cell.strip()
        m = re.match(r"^(\d{4})-(\d{2})", s)
        if m:
            return int(m.group(2)), int(m.group(1))
        w = s.lower()
        if w in MONTHS or w[:3] in MONTHS_SHORT:
            return _month_num(w), None
    return None, None


def _cpi_table1_rows(path: str) -> list[list]:
    """Rows of the base-2024 'Table1' sheet of an NBS CPI workbook.

    .xlsx files are read with openpyxl. The March 2026 workbook NBS published
    is a legacy .xls; xlrd reads it and is imported only when needed.
    """
    p = str(path)
    if p.lower().endswith(".xls"):
        import xlrd

        book = xlrd.open_workbook(p)
        sheets = book.sheet_names()
        name = next((n for n in sheets if n.strip().lower() == "table1"), sheets[0])
        ws = book.sheet_by_name(name)
        return [[ws.cell_value(i, j) for j in range(ws.ncols)] for i in range(ws.nrows)]

    wb = openpyxl.load_workbook(p, data_only=True, read_only=True)
    try:
        name = next((n for n in wb.sheetnames if n.strip().lower() == "table1"),
                    wb.sheetnames[0])
        ws = wb[name]
        return [list(r) for r in ws.iter_rows(values_only=True)]
    finally:
        wb.close()


def parse_cpi_workbook(path: str) -> list[Observation]:
    """Parse the national composite CPI table (Table 1) of an NBS CPI workbook.

    Table 1 holds four side-by-side blocks of five columns: All Items
    (headline), All Items less Farm Produce, Food, and All Items less Farm
    Produce and Energy (core). Each block carries the monthly index
    (2024 = 100), the 12-month average index, month-on-month change (%),
    year-on-year change (%) and the 12-month average change (%).

    Observations written: level 'national_cpi', geography 'NIGERIA', item per
    block (CPI_ITEMS), measure per column (CPI_MEASURES).

    Some vintages begin mid-series (2023-01, 2024-01 or 2025-01) and publish
    partial-window figures in their 12-month average columns for the first
    months (the November 2026 workbook shows 2023-01's '12-Month Average' equal
    to its monthly index). Those partial values are skipped: the 12-month
    average index is kept only once the sheet holds 12 months up to that
    period, and the 12-month average change only once it holds 24. Vintages
    that carry the full history (September 2026 starts 1995-01) supply the
    full-window cells for those months.
    """
    rows = _cpi_table1_rows(path)
    out: list[Observation] = []

    def text(v) -> str:
        return " ".join(str(v).split()).lower() if v is not None else ""

    sub = None
    for i, row in enumerate(rows):
        cells = [text(c) for c in row]
        if "monthly" in cells and any(c.startswith("year-on change") for c in cells):
            sub = i
            break
    if sub is None:
        raise ValueError(f"no CPI Table 1 header row found in {path}")

    starts = [c for c, v in enumerate(rows[sub]) if text(v) == "monthly"]
    title_row = None
    for j in range(sub - 1, -1, -1):
        if any("all items" in text(c) for c in rows[j]):
            title_row = j
            break
    if title_row is None:
        raise ValueError(f"no CPI series titles found in {path}")

    blocks: list[tuple[int, str]] = []
    for s in starts:
        title = text(rows[title_row][s]) if s < len(rows[title_row]) else ""
        if "all items index" in title:
            key = "headline"
        elif "energy" in title or "core" in title:
            key = "core"
        elif title.startswith("food"):
            key = "food"
        elif "farm produce" in title:
            key = "less_farm"
        else:
            continue
        blocks.append((s, key))
    if not blocks:
        raise ValueError(f"no CPI series blocks recognised in {path}")

    records: dict[str, dict[str, list]] = {}
    year = None
    for row in rows[sub + 1:]:
        first = row[0] if row else None
        if first is not None and str(first).strip():
            try:
                year = int(float(first))
            except (TypeError, ValueError):
                pass
        month, dated_year = _cpi_month(row[1] if len(row) > 1 else None)
        if month is None:
            continue
        if dated_year:
            year = dated_year
        if not year:
            continue
        period = f"{year:04d}-{month:02d}"
        records[period] = {
            key: [_num(row[s + k]) if s + k < len(row) else None for k in range(5)]
            for s, key in blocks
        }

    if not records:
        return out
    periods = sorted(records)
    first_mi = _month_index(periods[0])

    for period in periods:
        span = _month_index(period) - first_mi + 1
        for key, vals in records[period].items():
            item = CPI_ITEMS[key]
            for k, measure in enumerate(CPI_MEASURES):
                if k == 1 and span < 12:
                    continue
                if k == 4 and span < 24:
                    continue
                val = vals[k] if k < len(vals) else None
                if val is None or isinstance(val, bool):
                    continue
                out.append(Observation(period, CPI_LEVEL, "NIGERIA", item, measure, float(val)))
    return out
