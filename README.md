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

Monthly workbooks: **December 2025, January 2026, February 2026, March 2026, April 2026 and May 2026**
(May 2026 was the first table loaded; the five older months were back-filled).

- 42 food items in every month
- national average: three months per workbook (year-ago month, previous month, report month)
- highest and lowest state per item for the report month
- zone averages (six geopolitical zones) for the report month

Loaded: **2,547 observations** from the six workbooks:

| level | rows | periods |
|---|---:|---|
| `national` | 531 | 13 periods: 2024-12, 2025-01..05, 2025-11..2026-05 |
| `state_extreme` | 504 | 2025-12..2026-05 (42 items × 2 extremes × 6 months) |
| `zone` | 1,512 | 2025-12..2026-05 (42 items × 6 zones × 6 months) |

The year-ago columns cover Dec 2024 and Jan–May 2025; June–October 2025 are not covered by these
workbooks (the monthly files for those months exist on the NBS page and are the next back-fill step).

### Premium Motor Spirit (Petrol) Price Watch

Latest workbook: **May 2026** (`Fuel_MAY_2026.xlsx`, 37 state-level rows: 36 states plus Abuja; May 2025,
April 2026 and May 2026 columns). Loaded under source `NBS Premium Motor Spirit (Petrol) Price Watch`
with item label `Premium Motor Spirit (petrol), per litre`:

| level | rows | periods |
|---|---:|---|
| `national_petrol` | 3 | 2025-05, 2026-04, 2026-05 |
| `state_petrol` | 111 | 37 states × 3 periods |
| `zone_petrol` | 6 | 2026-05 |

Store total: **2,667 observations**.

## Quick start

```bash
pip install -r requirements.txt
# load monthly workbooks oldest first so later publications win on revisions
python scripts/load_food_prices.py \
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

- **Workbook layout is the same for all six food months**: first sheet named "Selected Food
  <Month> <Year>" with `Item Label`, three `Average of <Month-YY>` columns, `MoM`, `YoY`,
  `Highest`, `Lowest`; second sheet "Zone All item".
- **Zone label alias**: the zone sheet calls one item `Smoked fish` while the main sheet calls it
  `Smoked fish (Mackerel)`. The parser aligns the zone row to the main-sheet label so the item has
  one canonical series (42 items per level).
- **Missing year-ago values**: the December 2025 workbook has no December-2024 value for 15 of 42
  items (27 national values for 2024-12), so 2024-12 has 27 rows rather than 42. No values are invented.
- **Revisions**: the December 2025 workbook and January 2026 workbook overlap on December 2025.
  Two egg averages differ slightly between the two publications: `Agric hen eggs,` (240.96 in the
  Dec workbook, 240.69 in the Jan workbook) and `Agric hen eggs, (a Crate of 30 pieces)` (5927.11
  vs 5926.84). All other overlapping national, zone and state-extreme figures match. Loading oldest
  first stores the later (revised) publication.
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
- [ ] back-fill June–October 2025 food months
- [x] Premium Motor Spirit (petrol) price watch (May 2026, state/zone/national)
- [ ] CPI
- [ ] public deployment + docs page
