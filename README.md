# NaijaStat

Nigerian official statistics as a clean JSON API.

The National Bureau of Statistics publishes its price data as monthly Excel and PDF tables.
NaijaStat turns those files into a tidy store (one row = period, geography, item, measure, price)
and serves them over a small JSON API.

Sources loaded:

- **Selected Food Price Watch** (NBS microdata study 162, NGA-NBS-FOODPW): monthly food prices.
- **Premium Motor Spirit (Petrol) Price Watch** (NBS microdata study 157, NGA-NBS-PMS): monthly petrol price per litre.
- **Consumer Price Index** (NBS microdata study NGA-NBS-CPI): monthly national CPI, base 2024 = 100 - headline, food, core and all items less farm produce, with index, month-on-month, year-on-year and 12-month average figures.

The NBS workbooks come from the microdata catalogue at microdata.nigerianstat.gov.ng: download
the monthly ZIP and use the `.xlsx` inside.

## What's loaded

### Selected Food Price Watch

Monthly workbooks: **June 2025 to May 2026**, twelve consecutive report months (May 2026 was the first
table loaded; December 2025 to April 2026 were back-filled next, then June to November 2025).

- 42 food items in every month
- national average: three months per workbook (year-ago month, previous month, report month), so the
  national series runs **2024-06 to 2026-05** (24 months)
- highest and lowest state per item for the report month: **2025-06 to 2026-05**
- zone averages (six geopolitical zones) for the report month: **2025-06 to 2026-05**

Loaded: **4,935 observations** from the twelve workbooks:

| level | rows | periods |
|---|---:|---|
| `national` | 903 | 24 periods: 2024-06..2026-05 |
| `state_extreme` | 1,008 | 2025-06..2026-05 (42 items x 2 extremes x 12 months) |
| `zone` | 3,024 | 2025-06..2026-05 (42 items x 6 zones x 12 months) |

Every workbook also carries the year-ago month on its national sheet, which is where 2024-06 to 2024-12
come from (27 of the 42 items each; see quirks). `2025-11` is covered by both the November 2025 workbook
and the December 2025 workbook's previous-month column.

Where the back-filled months came from (NBS microdata catalogue, study 162,
https://microdata.nigerianstat.gov.ng/index.php/catalog/162):

| publication | ZIP | workbook inside |
|---|---|---|
| Selected Food Price Watch June 2025 | `Selected_Food_Report_June_2025.zip` | `selected_food_table_June-25.xlsx` |
| Selected Food Price Watch July 2025 | `Selected_Food_Report_July_2025.zip` | `selected_food_table_July-25.xlsx` |
| Selected Food Price Watch August-September 2025 | `SELECTED_FOOD_PRICES_AUG_SEPT_2025.zip` | `selected food table August-25.xlsx` and `selected food table september-25.xlsx` |
| Selected Food Price Watch October 2025 | `Selected_Food_Report_Oct25.zip` | `selected food table October25.xlsx` |
| Selected Food Price Watch November 2025 | `Selected_Food_Report_Nov_25.zip` | `selected food table Nov25.xlsx` |
| December 2025 to May 2026 | each month's own ZIP | `selected food table Dec25.xlsx` ... `selected food table May 26.xlsx` |

August and September 2025 ship in one ZIP as two separate workbooks; load August before September.

### Premium Motor Spirit (Petrol) Price Watch

Latest workbook: **May 2026** (`Fuel_MAY_2026.xlsx`, 37 state-level rows: 36 states plus Abuja; May 2025,
April 2026 and May 2026 columns). Loaded under source `NBS Premium Motor Spirit (Petrol) Price Watch`
with item label `Premium Motor Spirit (petrol), per litre`:

| level | rows | periods |
|---|---:|---|
| `national_petrol` | 3 | 2025-05, 2026-04, 2026-05 |
| `state_petrol` | 111 | 37 states × 3 periods |
| `zone_petrol` | 6 | 2026-05 |

### Consumer Price Index (CPI)

Monthly national composite CPI (base **2024 = 100**) from the NBS Consumer Price Index release on
the microdata catalogue (reference NGA-NBS-CPI, https://microdata.nigerianstat.gov.ng). Each monthly
publication is a ZIP holding the PDF report and a tables workbook; the first sheet, `Table1`, is the
national composite table with four side-by-side series:

| item | NBS table column |
|---|---|
| `CPI headline (all items, 2024=100)` | All Items Index |
| `CPI food (2024=100)` | Food Index |
| `CPI core (all items less farm produce and energy, 2024=100)` | All Items less Farm Produce and Energy (CORE) |
| `CPI all items less farm produce (2024=100)` | All Items less Farm Produce |

Each series carries the five measures NBS publishes, at level `national_cpi`, geography `NIGERIA`:

| measure | meaning |
|---|---|
| `index` | monthly index, 2024 = 100 |
| `index_12m_avg` | 12-month average of the monthly index |
| `mom` | month-on-month change, % |
| `yoy` | year-on-year change, % |
| `yoy_12m_avg` | 12-month average change, % |

Loaded: **7,462 observations** from 17 monthly workbooks, July 2025 to November 2026:

| measure | rows | periods | span |
|---|---:|---:|---|
| `index` | 1,532 | 383 | 1995-01..2026-11 |
| `index_12m_avg` | 1,488 | 372 | 1995-12..2026-11 |
| `mom` | 1,518 | 382 | 1995-02..2026-11 |
| `yoy` | 1,484 | 371 | 1996-01..2026-11 |
| `yoy_12m_avg` | 1,440 | 360 | 1996-12..2026-11 |

Every workbook's `Table1` repeats the history it carries, so older months come only from the
vintages that printed them:

| workbooks | `Table1` starts |
|---|---|
| July-November 2025 (5) | 2025-01 |
| December 2025-April 2026 (5, including the March 2026 `.xls`) | 2024-01 |
| May-August 2026 and October-November 2026 (6) | 2023-01 |
| September 2026 (1) | 1995-01, the full re-referenced history |

So 2024-06 to 2026-11 is covered by every vintage from December 2025 on, 2023-01 to 2026-11 by the
2023-starting vintages, and 1995-01 to 2022-12 by the September 2026 workbook alone. There are no
gaps: 383 consecutive months.

Store total: **12,517 observations** (4,935 food + 120 petrol + 7,462 CPI).

## Quick start

```bash
pip install -r requirements.txt
# load monthly workbooks oldest first so later publications win on revisions
python scripts/load_food_prices.py \
  path/to/selected_food_table_June-25.xlsx \
  path/to/selected_food_table_July-25.xlsx \
  path/to/selected_food_table_August-25.xlsx \
  path/to/selected_food_table_september-25.xlsx \
  path/to/selected_food_table_October25.xlsx \
  path/to/selected_food_table_Nov25.xlsx \
  path/to/selected_food_table_Dec25.xlsx \
  path/to/selected_food_table_Jan26.xlsx \
  path/to/selected_food_table_Feb26.xlsx \
  path/to/selected_food_table_Mar26.xlsx \
  path/to/selected_food_table_Apr26.xlsx \
  path/to/selected_food_table_May26.xlsx
python scripts/load_petrol_prices.py path/to/Fuel_MAY_2026.xlsx
# CPI workbooks from the microdata catalogue, oldest first as well
python scripts/load_cpi.py \
  path/to/cpi_1New_JuLY25.xlsx \
  path/to/CPI_August25.xlsx \
  path/to/cpi_1New_September25.xlsx \
  path/to/cpi_1New_October25.xlsx \
  path/to/cpi_1New_November25.xlsx \
  path/to/cpi_1New_December2025.xlsx \
  path/to/cpi_January2026.xlsx \
  path/to/cpi_1New_February2026.xlsx \
  path/to/cpi_1New_March2026.xls \
  path/to/cpi_1New_April2026.xlsx \
  path/to/cpi_1New_May2026.xlsx \
  path/to/cpi_1New_June2026.xlsx \
  path/to/cpi_1New_July2026.xlsx \
  path/to/cpi_1New_August2026_.xlsx \
  path/to/cpi_1New_September2026.xlsx \
  path/to/cpi_1New_October2026.xlsx \
  path/to/cpi_1New_November2026.xlsx
uvicorn naijastat.api:app --reload
# open http://127.0.0.1:8000/docs
```

`data/*.db` is gitignored, so rebuild the store from the NBS workbooks with the loader scripts.

## Endpoints

| Route | What it does |
|---|---|
| `GET /health` | liveness |
| `GET /sources` | sources, levels and coverage in the store |
| `GET /items` | item names in the store |
| `GET /prices?item=Tomatoes, fresh&geography=Lagos&level=state_extreme` | filtered rows (`source` and `measure` filters also supported; CPI rows are `level=national_cpi` with measures `index`, `index_12m_avg`, `mom`, `yoy`, `yoy_12m_avg`) |
| `GET /series/{item}?geography=NIGERIA` | one time series (`measure=avg` by default; pass `measure=yoy` or another CPI measure for CPI items) |
| `GET /cpi?series=headline&since=2024-06` | national CPI: headline, food, core and less-farm series (`series` optional, any of `headline`, `food`, `core`, `less_farm`), plus the latest period's index, yoy and mom |
| `GET /movers?limit=10` | biggest month-on-month risers and fallers (food, national) |

Example:

```
GET /movers?limit=3
{"period":"2026-05","risers":[
  {"item":"Tomatoes, fresh","price":1560.56,"prev":1177.92,"change_pct":32.48},
  {"item":"Titus, frozen","price":7739.31,"prev":6416.58,"change_pct":20.61},
  ...]}
```

Petrol example: `GET /prices?item=Premium Motor Spirit (petrol), per litre&geography=Lagos&level=state_petrol`.

```
GET /series/Premium Motor Spirit (petrol), per litre?geography=NIGERIA
{"series":[
  {"period":"2025-05","price":1027.76},
  {"period":"2026-04","price":1532.93},
  {"period":"2026-05","price":1596.25}]}
```

CPI example: `GET /cpi?series=headline&since=2026-08`:

```
{"source":"NBS Consumer Price Index (CPI)","base":"2024=100","latest_period":"2026-11",
 "latest":{"headline":{"index":148.628321,"yoy":13.920978096419105,"mom":1.0972443292515095}},
 "series":{"headline":[
   {"period":"2026-08","index":146.3,"index_12m_avg":135.3741335,"mom":0.7100603072217098,"yoy":15.390843298840437,"yoy_12m_avg":16.296011186937136},
   {"period":"2026-09","index":146.382021,"index_12m_avg":136.93096858333334,"mom":0.056063568010927156,"yoy":14.629617071260782,"yoy_12m_avg":15.797563404198755},
   {"period":"2026-10","index":147.015205,"index_12m_avg":138.44140233333331,"mom":0.43255585329021073,"yoy":14.062537822949821,"yoy_12m_avg":15.403619044273967},
   {"period":"2026-11","index":148.628321,"index_12m_avg":139.9549160833333,"mom":1.0972443292515095,"yoy":13.920978096419105,"yoy_12m_avg":15.12437369574431}]}}
```

November 2026 headline inflation is 13.92% year on year (17.94% food, 11.49% core), 1.10% on the
month, on an all-items index of 148.6; these match the NBS release and press reports of 15 December 2026.

## Data notes and quirks

- **Workbook layout is the same for all twelve food months**: first sheet named "Selected Food
  <Month> <Year>" (September is abbreviated "Sept") with `Item Label`, three `Average of <Month-YY>`
  columns, `MoM`, `YoY`, `Highest`, `Lowest`; second sheet "Zone All item".
- **Zone label alias**: in every workbook the zone sheet calls one item `Smoked fish` while the main
  sheet calls it `Smoked fish (Mackerel)`. The parser aligns the zone row to the main-sheet label so
  the item has one canonical series (42 items per level).
- **Missing year-ago values**: each workbook from June 2025 to December 2025 has no year-ago value for
  the same 15 of 42 items, so 2024-06 through 2024-12 have 27 national rows each rather than 42. The
  January 2026 to May 2026 workbooks carry all 42 year-ago values. No values are invented.
- **Revisions**: neighbouring publications overlap on one month (a workbook's previous-month column
  repeats the last workbook's report month), and three national values differ between publications:
  - `Agric hen eggs,`: 240.96 in the December 2025 workbook, 240.69 in the January 2026 workbook
    (period 2025-12)
  - `Agric hen eggs, (a Crate of 30 pieces)`: 5927.11 in the December 2025 workbook, 5926.84 in the
    January 2026 workbook (period 2025-12)
  - `Agric hen eggs, (a Crate of 30 pieces)`: 6294.29 in the July 2025 workbook, 6267.53 in the
    August 2025 workbook (period 2025-07)
  All other overlapping national, zone and state-extreme figures match across the twelve workbooks.
  Loading oldest first stores the later (revised) publication: 6,267.53 for 2025-07 and 240.69 /
  5,926.84 for 2025-12.
- **Petrol workbook structure**: one sheet (`Fuel_MAY_2026.xlsx`), header row starting with `State`
  and three date-formatted month columns, 37 state rows (36 states + Abuja), an `AVERAGE` national
  row, then `Year on Year` / `Month on Month`; the zone table sits in columns F–G for the report
  month, followed by highest/lowest state lists. Checks on May 2026: the `AVERAGE` row equals the
  mean of the 37 state rows exactly (0.00 naira difference) for all three months, each zone average
  equals the mean of its member states, and recomputed MoM (+4.13%) and YoY (+55.31%) match the sheet.

- **CPI workbook layout**: sheet `Table1` is the base-2024 national table; the other sheets are legacy
  or sub-national tables (urban, rural, state-level by COICOP division) and are not loaded. `Table1`
  is four 5-column blocks (All Items, All Items less Farm Produce, Food, All Items less Farm Produce
  and Energy) under a header row of `Monthly`, `12-Month Average`, `Month-on change (%)`,
  `Year-on change (%)`, `12-Month average change (%)`. Each workbook starts its block at the earliest
  month it printed (see the table above); the September 2026 workbook carries the re-referenced series
  back to 1995-01.
- **CPI month cells**: across vintages they are month names (`Jan`, `June`), date cells
  (`2026-01-09`) or `.xls` serial numbers. The January and February 2026 workbooks leave the year
  column blank on their 2026 rows, so the year comes from the date cell when there is one. The March
  2026 workbook is a legacy `.xls` (read with `xlrd`).
- **CPI revisions**: the July-November 2025 workbooks carry different 2025 figures that the December
  2025 workbook and every later vintage replace:
  - January 2025 headline month-on-month: +10.68% in July-November 2025 workbooks, -2.83% from
    December 2025; year-on-year 24.48% -> 27.61%.
  - Every 2025 year-on-year rate for headline, food, core and less-farm was revised upward from the
    December 2025 workbook on (e.g. November 2025 headline 14.45% -> 17.33%, food 11.08% -> 14.21%).
  - January 2025 core index 110.87 -> 110.90; February 2025 core month-on-month 2.52% -> 2.49%.
  Every workbook from December 2025 to November 2026 agrees on each 2024 and 2025 `index`, `mom` and
  `yoy` figure. Loading oldest first keeps the revised values.
- **CPI 12-month average windows**: some vintages start mid-series and publish partial-window figures
  in the 12-month average columns for their first months (November 2026 shows 2023-01's
  `12-Month Average` equal to its monthly index, 66.77, and 2024-01's 12-month average change as
  14.89%). The parser skips those: `index_12m_avg` is written only once a workbook holds 12 months
  up to the period, `yoy_12m_avg` only once it holds 24. The September 2026 workbook, with the full
  history, supplies the full-window cells: 2023-01 12-month average index 61.20 and 2024-01 12-month
  average change 25.35%. The 2023 year-on-year rates also come only from that workbook (the
  2023-starting vintages have no 2022 to compare with).
- **CPI checks**: every loaded `mom` and `yoy` reproduces from the stored `index` series
  (month-on-month vs the previous month's index, year-on-year vs the index 12 months earlier) to
  within 0.05 points across all 383 months; every `index_12m_avg` equals the mean of the 12 monthly
  indices to the month, and every `yoy_12m_avg` equals the change between the 12-month averages to
  the month.

## Layout

- `naijastat/parse.py` - parses the NBS food workbook, the NBS petrol workbook and the NBS CPI workbook
- `naijastat/db.py` - SQLite schema and upsert
- `naijastat/api.py` - FastAPI app
- `scripts/load_food_prices.py` - food loader (accepts several monthly workbooks, prints counts per period/level)
- `scripts/load_petrol_prices.py` - petrol loader
- `scripts/load_cpi.py` - CPI loader (several monthly workbooks or .xls, oldest first)
- `tests/` - tests on small synthetic workbooks matching the NBS layouts

## Roadmap

- [x] Selected Food Price Watch (May 2026) parsed and served
- [x] older months, back-filled (Dec 2025 to May 2026 from the same NBS page)
- [x] back-fill June–October 2025 food months (plus the November 2025 report-month zone and state tables)
- [x] Premium Motor Spirit (petrol) price watch (May 2026, state/zone/national)
- [x] Consumer Price Index (July 2025-November 2026 workbooks; national headline, food, core, less farm; 1995-01 to 2026-11)
- [ ] CPI sub-national tables (urban, rural, state-level) already present in the same workbooks
- [ ] public deployment + docs page
