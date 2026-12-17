---
name: forecast-map
description: Explain, run, edit or extend the Feeding Tampa Bay food insecurity forecast map in forecast_map/ (tract and county map page, staff accuracy feedback, accuracy report, model run CSVs). Use when the user asks how the map works, wants to change its look, measures, geographies or feedback form, adds a new model run or newly published actuals, or debugs the page, server or report.
---

# FTB forecast map

A staff-only web page showing published and forecast food insecurity for the ten-county Feeding Tampa Bay area, by
census tract or county. Staff can record how far a forecast was off, and a report scores the saved forecasts against
published figures once those exist. Everything lives in `forecast_map/` and uses **Python 3 standard library only**
(no installs, no Node, no build tools).

Read the reference files when you need depth:
- `references/architecture.md`: files, data flow, page internals, feedback and report logic, server rules.
- `references/recipes.md`: step-by-step changes (new model run, new measure, colors, feedback fields, and so on).
- `references/data-and-terms.md`: data facts, wording to use, known issues with the current model output.

## Run and check it

From `forecast_map/`:

```bash
python3 app/serve.py        # prints the address (port 8000, or the next free one); /report is the accuracy report
python3 app/build.py        # writes output/forecast_map.html, a single file that opens with no server
python3 app/report.py       # writes output/accuracy_report.html and output/accuracy_detail.csv
```

No test suite exists. After any change, run `build.py` and `report.py` (they validate the CSVs), then load the page
and look at it (recipe in `references/recipes.md`, "Check your change"). Do not report a page change as working until
you have loaded it.

## How it fits together

```
model_runs/<date>/county.csv + tract.csv --\
actuals/*.csv (optional newer figures) ----+--> app/ftbdata.py (load, validate) --> app/build.py --> template.html
feedback/*.csv (staff feedback) -----------/                                  \--> app/report.py --> accuracy report
app/geo.json (Census boundaries) -----------------------------------------------/
app/serve.py = local server: serves the page, saves feedback, serves the report
```

- The page is one HTML file. `build.py` fills two placeholders in `app/template.html`: `/*__GEO__*/` (map shapes) and
  `/*__DATA__*/` (the latest model run, current feedback, option lists).
- The newest folder in `model_runs/` is the one shown. Older runs are kept so they can be scored.
- Staff feedback is a **signal**. It is shown as markers on the trend chart and listed in the report. It never changes
  the model or any number on the map.

## Rules for any change

1. **Never edit or overwrite an existing `model_runs/<date>/` folder.** It is the record forecasts are scored against.
   A new model run means a new dated folder.
2. **Never invent numbers.** Everything on the page comes from the model CSVs. If a field is missing, show "no estimate"
   or leave it out; do not fill it with a guess. (An earlier mockup used fake data; it was removed on purpose.)
3. **Keep feedback files compatible.** Existing `feedback/*.csv` files must still load. Adding a column is fine
   (missing values read as empty). Renaming or removing one is not, unless you also migrate the files.
4. **Never commit `feedback/` or `output/`.** Feedback holds staff names and free-text notes. `forecast_map/.gitignore`
   already excludes them; do not weaken it. Do not paste feedback contents into issues, PRs or chat.
5. **Escape text from users or files** before putting it in HTML (`esc()` in the template, `html.escape` in
   `report.py`), and keep the spreadsheet-formula guard (`_cell` in `ftbdata.py`, `safe` in the template) on any new free
   text field.
6. **The server is for one computer.** It listens on 127.0.0.1, has no login, and checks the `Host` header and a JSON
   content type on POSTs. Do not bind it to `0.0.0.0` or put it on a network as is. Hosting is a separate, undecided
   project.
7. **Keep it dependency-free.** Staff should run it with just Python 3. If you think a library is needed, say why and ask.
8. **Wording:** use "food insecurity rate", "people experiencing food insecurity". Do not write "households in need" or
   "meals needed". Details in `references/data-and-terms.md`.
9. **Add a comment or doc line when you change behavior**, and update `forecast_map/docs/` or the README if the change
   affects how staff use it. Do not commit, push or open a PR unless the user asks.

## If the user is non-technical

Explain in plain words first (what the page shows, where the numbers come from, what "forecast" and "published" mean),
then offer to make the change. Useful plain-language facts:

- "Published" values are Feeding America's Map the Meal Gap figures. "Forecast" values are the model's estimates for
  years that are not published yet.
- Colors split areas into five equal-sized groups. The same cut points are used for every year, so the colors are
  comparable between years.
- A forecast can first be checked against reality when the next published figures arrive (2025 expected spring or summer
  2027), so staff feedback is the interim signal.
- Changes to the page do not change the model, and the model does not read the page.
