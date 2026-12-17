# NaijaStat

Nigerian official statistics as a clean JSON API.

The National Bureau of Statistics publishes its price data as monthly Excel and PDF tables.
NaijaStat turns those files into a tidy store (one row = period, geography, item, measure, price)
and serves them over a small JSON API.

First source: **Selected Food Price Watch** (NBS, May 2026).

## What's in the May 2026 table

- 42 food items, national average for three months (May 2025, April 2026, May 2026)
- highest and lowest state for each item in May 2026
- zone averages for the six geopolitical zones

Loaded: 462 observations (126 national, 84 state extremes, 252 zone).

## Quick start

```bash
pip install -r requirements.txt
python scripts/load_food_prices.py path/to/selected_food_table.xlsx
uvicorn naijastat.api:app --reload
# open http://127.0.0.1:8000/docs
```

The workbook comes from the NBS microdata catalogue, study 'Selected Food Price Watch' (microdata.nigerianstat.gov.ng, catalogue 162): download the newest month's ZIP and use the .xlsx inside.

## Endpoints

| Route | What it does |
|---|---|
| `GET /health` | liveness |
| `GET /items` | item names in the store |
| `GET /prices?item=Tomatoes, fresh&geography=Lagos&level=state_extreme` | filtered rows |
| `GET /series/{item}?geography=NIGERIA` | one time series |
| `GET /movers?limit=10` | biggest month-on-month risers and fallers |

Example:

```
GET /movers?limit=3
{"period":"2026-05","risers":[
  {"item":"Tomatoes, fresh","price":1560.56,"prev":1177.92,"change_pct":32.48},
  {"item":"Titus, frozen","price":7739.31,"prev":6416.58,"change_pct":20.61},
  ...]}
```

## Layout

- `naijastat/parse.py` - reads the NBS workbook (three-month averages, state extremes, zones)
- `naijastat/db.py` - SQLite schema and upsert
- `naijastat/api.py` - FastAPI app
- `scripts/load_food_prices.py` - loader
- `tests/` - tests on a small fixture workbook (run with pytest)

## Roadmap

- [x] Selected Food Price Watch (May 2026) parsed and served
- [ ] older months, back-filled (Dec 2025 onward from the same NBS page)
- [ ] Premium Motor Spirit (petrol) price watch
- [ ] CPI
- [ ] public deployment + docs page
