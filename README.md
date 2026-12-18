# NaijaStat

Nigerian official statistics as a clean JSON API.

The National Bureau of Statistics publishes its price data as monthly Excel and PDF tables.
NaijaStat turns those files into a tidy store (one row = period, geography, item, measure, price)
and serves them over a small JSON API.

Sources loaded:

- **Selected Food Price Watch** (NBS microdata study 162, NGA-NBS-FOODPW): monthly food prices.
- **Premium Motor Spirit (Petrol) Price Watch** (NBS microdata study 157, NGA-NBS-PMS): monthly petrol price per litre.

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

Store total: **5,055 observations** (4,935 food + 120 petrol).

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
uvicorn naijastat.api:app --reload
# open http://127.0.0.1:8000/docs
```

`data/*.db` is gitignored, so rebuild the store from the NBS workbooks with the two loader scripts.

## Endpoints

| Route | What it does |
|---|---|
| `GET /health` | liveness |
| `GET /sources` | sources, levels and coverage in the store |
| `GET /items` | item names in the store |
| `GET /prices?item=Tomatoes, fresh&geography=Lagos&level=state_extreme` | filtered rows (`source` and `measure` filters also supported) |
| `GET /series/{item}?geography=NIGERIA` | one time series |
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

## Layout

- `naijastat/parse.py` - parses the NBS food workbook and the NBS petrol workbook
- `naijastat/db.py` - SQLite schema and upsert
- `naijastat/api.py` - FastAPI app
- `scripts/load_food_prices.py` - food loader (accepts several monthly workbooks, prints counts per period/level)
- `scripts/load_petrol_prices.py` - petrol loader
- `tests/` - tests on small synthetic workbooks matching both NBS layouts

## Roadmap

- [x] Selected Food Price Watch (May 2026) parsed and served
- [x] older months, back-filled (Dec 2025 to May 2026 from the same NBS page)
- [x] back-fill June–October 2025 food months (plus the November 2025 report-month zone and state tables)
- [x] Premium Motor Spirit (petrol) price watch (May 2026, state/zone/national)
- [ ] CPI
- [ ] public deployment + docs page
