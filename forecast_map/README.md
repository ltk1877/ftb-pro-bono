# Forecast map

A staff page showing published and forecast food insecurity by census tract and county for the ten-county
Feeding Tampa Bay area, with accuracy feedback and an accuracy report. Self-contained: it does not depend on the
rest of this repo.

## Run it

Needs Python 3 only, nothing to install. From this folder:

```bash
python3 app/serve.py
```

Open the address it prints (port 8000, or the next free one). Feedback saves to `feedback/feedback.csv`; the accuracy
report is at `/report`. The server listens on this computer only and has no login.

| Command | Result |
|---|---|
| `python3 app/build.py` | `output/forecast_map.html`, a single file that opens without a server (feedback is then downloaded by hand) |
| `python3 app/report.py` | `output/accuracy_report.html` and `output/accuracy_detail.csv` |

## Folders

| Folder | What | In git |
|---|---|---|
| `app/` | Page template, build, local server, report, map boundaries (`geo.json`, public Census data) | yes |
| `docs/` | Model file structure, feedback design, data source audit | yes |
| `model_runs/<YYYY-MM-DD>/` | `county.csv` and `tract.csv` from one model run | yes |
| `actuals/` | Newer published figures, same columns as the model files with `record_type` = `actual` | yes |
| `feedback/` | Staff feedback (names and notes). **Back it up; git does not** | no |
| `output/` | Built pages and reports | no |

## Connecting a model

Write `county.csv` and `tract.csv` into a **new** dated folder under `model_runs/`. Never overwrite an old one: it is
the record the forecast is scored against. The page always shows the newest run. Columns are in
[docs/model-output.md](docs/model-output.md).

The model code that produced the first run is not in this repo.

## Next year

When the 2025 published figures arrive, add them (a new model run, or files in `actuals/`) and run
`python3 app/report.py`.
