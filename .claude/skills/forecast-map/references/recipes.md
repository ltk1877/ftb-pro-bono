# Recipes

All paths relative to `forecast_map/`. Set `PYTHONDONTWRITEBYTECODE=1` if you do not want `__pycache__` folders (they are
git-ignored anyway).

## Add a new model run

1. Create `model_runs/<YYYY-MM-DD>/` and put `county.csv` and `tract.csv` in it. Do not touch older folders.
2. `python3 app/build.py`. If the columns are wrong, the error names the file and the missing columns.
3. Reload the page. The newest folder name is the one shown (names sort as text, so use ISO dates).
4. If the new run covers different years, nothing needs editing: the year slider, forecast-year picker, chart axis and
   "published / forecast" split are all derived from the file. The chart labels every year, so past about 12 years
   thin them out in `drawChart` (the `years.forEach` that writes the labels).
5. Run `python3 app/report.py`: the new run's forecasts show up under "waiting for actuals".

## Add newly published figures (so the report can score old forecasts)

Option A: they arrive inside a new model run (rows with `record_type` = `actual`): add the run as above.
Option B: put a CSV with the same columns in `actuals/`. Only rows with `record_type` = `actual` and a rate are used.
Then `python3 app/report.py`. Check the "Scored N forecast values" line is not 0. A year can only be scored for areas that
the earlier run actually forecast.
If the published figures come from a different method than before (Feeding America has said its data source is changing),
say so in the report notes before comparing.

## Change colors or the number of color groups

Ramp colors are CSS variables `--r1`..`--r5` (light and dark values near the top of the `<style>`). To change the number of
groups, edit `breaks()` (the quantile list) and `colour()`, the legend loop in `render()`, and add or remove variables. Keep
a color for missing data (`--nodata`) and keep the legend text in step with the cut points.

## Change the default view, year or measure

`state` near the top of the script: `level` (`tract` or `county`), `metric` (`rate` or `ppl`), `y` (index into `years`,
default the last year). The control defaults in the HTML (`<select id="metric">`, the radio buttons) must agree.

## Add a measure (for example meals, or a new column from the model)

1. Add the column to the CSV reader in `ftbdata.read_model_csv` (a new key in the row dict) and to the check on required
   columns if it must exist.
2. In `build.page_data`, add it to the per-area object next to `rate` and `ppl` (one array per year).
3. In the template: add an `<option>` to `#metric`; make sure `fmt()` formats it; check `breaks()`, `change()`,
   the KPI block, the table header text in `render()`, and the chart axis in `drawChart()`, because each assumes
   `rate` or `ppl`.
4. Do not compute a measure in the page from invented factors (an old mockup multiplied people by a made-up meals
   figure). It should come from the model or a documented source.

## Show an uncertainty range

The model files have no lower or upper bound today. If the modeller adds columns (for example `rate_lower`, `rate_upper`):
read them in `read_model_csv`, pass them in `page_data`, and draw a shaded polygon in `drawChart` between the two lines
for forecast years (a `.band` class existed in an earlier version: a `fill` of the accent color at low opacity). Add the
bounds to the "in interval" idea in `report.py` if you want the report to say how often actuals fall inside.

## Change the feedback form

A new field touches four places, and all must agree:

1. `FEEDBACK_COLUMNS` in `ftbdata.py` (append at the end).
2. `make_feedback()` in `ftbdata.py`: validate it, trim text with `_cell`.
3. The form markup, the submit handler body in `template.html`, and the offline `body` fields for the file-mode branch.
4. `report.feedback_section()` if it should appear in the report, and the log table in `renderLog()` if staff should see it.

For a list option (confidence, basis), edit `CONFIDENCE` or `BASIS` in `ftbdata.py`; the page and validator both read
them. Old rows with other values still display. Tell the user if existing feedback files will no longer match.

## Add or remove a geography level

Tract and county exist because those are the model's files. A new level (for example ZIP) needs: a model file for it,
a reader branch in `read_model_csv` (level detection from the id column), `LEVELS` in `ftbdata.py`, boundaries in
`geo.json` (extend `make_geo.py`), a `UNITS` entry, a radio button, `area_name`, and the feedback `geo_level` handling.
To drop a level, remove the radio, its `UNITS` entry, and the dependent branches; keep reading old feedback rows that
mention it.

## Update boundaries

`geo.json` is public Census data (2020 cartographic boundaries). To rebuild it, follow the docstring at the top of
`app/make_geo.py` (download into an empty folder outside the repo; run with `python3 -I`; treat the downloads as
untrusted). If the model switches to 2020-vintage-incompatible tract IDs (for example a new census vintage), tracts will
silently fail to join: `UNITS` drops tracts with no data, so compare counts before and after.

## Check your change

Python side:
```bash
python3 app/build.py && python3 app/report.py
```
Server side: start `python3 app/serve.py`, then POST a test entry with `urllib.request` or curl using
`Content-Type: application/json` and the right `Host`, and confirm a row appears in `feedback/feedback.csv`. **Delete test
rows afterwards** (use the page's Withdraw, or copy the project to a scratch folder and test there, which is better).
Page side (no Node needed): headless Chrome.
```bash
google-chrome --headless=new --disable-gpu --window-size=1280,1750 --virtual-time-budget=4000 \
  --screenshot=/tmp/check.png http://127.0.0.1:8000/
google-chrome --headless=new --disable-gpu --virtual-time-budget=4000 --dump-dom <url>   # to read the final HTML
```
(The Chrome command is `chrome` or a full app path on some systems.) Look at the screenshot: map colored, legend present,
KPIs filled, chart drawn, table filled, both `?view=county` and the default. To exercise the offline mode, open
`output/forecast_map.html` as a file. Check the browser console for errors when something looks blank.

Test with data that has gaps: tracts with blank rates and zero population exist in the real file.

## Common mistakes

- Reading tract IDs as numbers (leading digits survive but spreadsheets add `.0` or scientific notation).
- Adding a `display:flex` rule to something that also uses the `hidden` attribute (already handled globally).
- Forgetting `esc()` on a new field shown in a table or tooltip.
- Putting a test model run in `model_runs/` and leaving it there: it becomes the "latest" run. Test in a scratch copy.
- Editing `output/` files by hand: they are overwritten on every build.
