# Architecture reference

All paths are relative to `forecast_map/`.

## Files

| File | Role |
|---|---|
| `app/ftbdata.py` | Shared logic: reads model CSVs, finds runs, loads actuals, validates and stores feedback. Constants: `LEVELS`, `REGION` (`"ALL"`), `CONFIDENCE`, `BASIS`, `FEEDBACK_COLUMNS` |
| `app/build.py` | `page_data()` shapes the latest run into JSON; `render()` fills the template; `main()` writes `output/forecast_map.html` |
| `app/template.html` | The whole page: CSS, HTML, and one IIFE of vanilla JS. No frameworks |
| `app/serve.py` | Local server. `GET /` page, `GET /report`, `POST /api/feedback`, `POST /api/withdraw` |
| `app/report.py` | Scores saved forecasts against actuals, lists staff feedback, writes the report and the detail CSV |
| `app/make_geo.py` | Regenerates `app/geo.json` from Census files. Only needed if boundaries change |
| `app/geo.json` | Simplified boundaries: 10 counties and 1,161 tracts, already projected to SVG coordinates |
| `model_runs/<date>/` | `county.csv`, `tract.csv` from one model run |
| `actuals/*.csv` | Optional newer published figures, same columns as the model files |
| `feedback/feedback.csv` | Written by the server (plus any downloaded files dropped in `feedback/`) |
| `docs/` | `model-output.md` (columns, shape, questions for the modeller), `feedback-design.md`, `data-sources.md` |

## Model CSV contract

Columns read by `read_model_csv`: `county_fips` (or `tract_id` for tract files), `county_name`, `year`, `record_type`
(`actual` or `forecast`), `population`, `food_insecurity_rate` (a fraction: 0.15 = 15%), `food_insecure_persons`;
`method` is optional. The level is detected from the id column. A missing required column or an unknown `record_type`
raises an error naming the file. Blank rates are allowed and become `null` (shown as "no estimate"). `county.csv` also
has an `ALL` row for the whole service area; the page uses it for the region totals rather than adding up tracts.

IDs are text. Tract IDs are 11-digit GEOIDs, county IDs are 5-digit FIPS. Never let them become numbers: spreadsheets
and Snowflake FLOAT columns have mangled these before.

## `build.py` and the data the page receives

`page_data()` returns the `DATA` object:

```
run            latest run folder name, e.g. "2026-12-07"
years          every year found, sorted, e.g. [2020 ... 2027]
firstForecast  first year with record_type forecast
areas          { county: { "12101": {rate: [...], ppl: [...]}, "ALL": {...} }, tract: { "12101030100": {...} } }
               arrays line up with `years`; null where the model gave no value
server         true when served by serve.py (feedback saves to disk), false for the standalone file
confidence, basis, columns   option lists and the feedback column order
feedback       current rows from feedback/*.csv
```

`geo.json` is injected as `GEO`: `{w, h, counties: [{f, n, d, bb}], tracts: [{g, t, c, d, x, y}]}`. `d` is an SVG path,
`bb` a bounding box, `c` an index into `counties` (which is in FIPS order: Citrus, Hardee, Hernando, Highlands,
Hillsborough, Manatee, Pasco, Pinellas, Polk, Sumter), `x`/`y` a label point. Both objects are embedded with `<`
escaped as `<` so nothing in the data can close the script tag.

## Template internals (`app/template.html`)

One IIFE in a `<script>` at the bottom. Sections, in order:

- **Setup:** `years`, `N`, `FF` (index of the first forecast year), `LASTA` (index of the last published year), `state`
  = `{level, metric, y, county, sel}`; `?view=county` opens the county view.
- **`UNITS`:** per level, the list of drawable areas joined to their data. Tracts in `GEO` with no data row are dropped.
- **Helpers:** `val`, `fmt` (rates as `15.1%`, counts with commas, null as "no estimate"), `change` (rates change in
  percentage points, counts in percent), `breaks` and `colour` (quintile cut points over all areas and all years, cached
  per level and measure).
- **Map:** `buildMap`, `setView` (zoom to a county by changing the SVG `viewBox`), `select`, hover tooltip.
- **`render()`:** title, year pill, fills, legend, region KPIs (from the county file's own rows), chart, top-N table.
- **`drawChart(u)`:** solid line for published years, dashed for forecast, dots on published points, diamonds for staff
  feedback on that area.
- **Feedback:** `formValues`, `preview` (shows the implied rate before saving), `syncForm`, submit and withdraw handlers,
  `post()` to the server, `renderLog`.
- **Wiring:** fills the selects and attaches events; `setLevel()` rebuilds the map for tract or county.

Conventions in the template: ES5 style (`var`, `function`, no modules), all dynamic text through `esc()`, colors only
through CSS variables (`--r1`..`--r5` for the ramp; light and dark themes follow the browser), `[hidden]` is forced to
`display:none !important` (otherwise `display:flex` rules override it), and `svg` has a global `width:100%` so any small
inline SVG icon needs an explicit width and height.

## Feedback

Columns (`FEEDBACK_COLUMNS`): `feedback_id, submitted_at, submitted_by, model_run, geo_level, geo_id, area_name,
forecast_year, forecast_rate, pct_diff, implied_rate, confidence, basis, note, status`.

- `pct_diff` is relative to the forecast: +4 means reality was 4% higher than the forecast rate, so 15.0% becomes 15.6%.
  `implied_rate = forecast_rate * (1 + pct_diff/100)`.
- `make_feedback()` validates everything and **takes the forecast value from the stored run, not from the browser**.
  It rejects an unknown run, area or year, a year that is not a forecast, a difference outside -100 to 100 (NaN too), and
  confidence or basis values outside the lists. Notes are capped at 1,000 characters and names at 80.
- Saved with `add_feedback()` (write to a temp file, then `os.replace`, under a lock). "Withdraw" keeps the row and sets
  `status` to `Withdrawn`. `load_feedback()` merges all `feedback/*.csv` by `feedback_id`.
- Opened as a plain file (no server), the page keeps entries in the browser (`localStorage`) and offers a download whose
  columns match the server's. Dropping that file into `feedback/` merges it in.

## Report (`app/report.py`)

For every run and every forecast value, look up the published actual for that area and year (`load_actuals`: actual rows
from all runs plus `actuals/*.csv`, later sources win). Error = actual minus forecast, in percentage points. A "no-change
guess" (the run's last published value carried forward) is scored alongside, so the report shows whether the model beats
doing nothing. Output: summary by run, year and level (average miss, bias, share within 1 and 2 points); counties and the
service area; the 25 largest tract misses; staff feedback with the published actual next to it; forecasts still waiting
for actuals. With no actuals yet it prints a "no forecast can be scored yet" box. `accuracy_detail.csv` has one row per
scored value.

## Server (`app/serve.py`)

`ThreadingHTTPServer` on `127.0.0.1`. Picks the first free port from 8000 unless `--port` is given. `GET /` rebuilds the
page each time, so a new model run or new feedback shows up on reload. POSTs must have `Content-Type: application/json`
and a `Host` of `127.0.0.1:<port>` or `localhost:<port>`, and bodies are capped at 20,000 bytes. Errors from validation
return 400 with a plain message that the page shows next to the button.
