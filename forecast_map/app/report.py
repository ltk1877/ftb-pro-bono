"""Accuracy report: every saved forecast compared with published actuals, plus staff feedback.

    python3 app/report.py      writes output/accuracy_report.html and output/accuracy_detail.csv

Errors are in percentage points of the food insecurity rate: actual minus forecast (positive = reality was higher).
"No-change guess" repeats the last actual the run knew about; a useful model should beat it.
"""
import csv
import os
from datetime import date
from html import escape

import ftbdata

DETAIL_COLUMNS = ["model_run", "geo_level", "geo_id", "area_name", "year", "forecast_rate", "actual_rate",
                  "error_points", "no_change_rate", "no_change_error_points"]


def scores():
    actuals = ftbdata.load_actuals()
    scored, pending = [], {}
    for run_id in ftbdata.run_ids():
        for (level, geo_id), series in ftbdata.load_run(run_id).items():
            known = [r for _, r in sorted(series.items()) if r["type"] == "actual" and r["rate"] is not None]
            for year, r in sorted(series.items()):
                if r["type"] != "forecast" or r["rate"] is None:
                    continue
                actual = actuals.get((level, geo_id, year))
                if actual is None:
                    pending.setdefault((run_id, year), {})[(level, geo_id)] = r
                    continue
                naive = known[-1]["rate"] if known else None
                scored.append({"model_run": run_id, "geo_level": level, "geo_id": geo_id,
                               "area_name": ftbdata.area_name(level, geo_id, r), "year": year,
                               "forecast_rate": r["rate"], "actual_rate": actual,
                               "error_points": round((actual - r["rate"]) * 100, 3), "no_change_rate": naive,
                               "no_change_error_points": None if naive is None else round((actual - naive) * 100, 3)})
    return scored, pending


def pct(v):
    return "%.1f%%" % (v * 100)


def pts(v):
    return "n/a" if v is None else "%+.1f" % v


def table(head, rows):
    if not rows:
        return "<p class=mut>Nothing yet.</p>"
    body = "".join("<tr>%s</tr>" % "".join("<td>%s</td>" % escape(str(c)) for c in r) for r in rows)
    return "<div class=w><table><tr>%s</tr>%s</table></div>" % ("".join("<th>%s</th>" % escape(h) for h in head), body)


def summary(rows):
    n = len(rows)
    errs = [abs(r["error_points"]) for r in rows]
    naive = [abs(r["no_change_error_points"]) for r in rows if r["no_change_error_points"] is not None]
    return [n, "%.2f" % (sum(errs) / n), pts(sum(r["error_points"] for r in rows) / n),
            "%d%%" % round(100 * sum(e <= 1 for e in errs) / n), "%d%%" % round(100 * sum(e <= 2 for e in errs) / n),
            "%.2f" % (sum(naive) / len(naive)) if naive else "n/a"]


def feedback_section():
    actuals = ftbdata.load_actuals()
    rows = []
    for f in ftbdata.load_feedback():
        if f["status"] == "Withdrawn":
            continue
        try:
            year, fc, implied = int(f["forecast_year"]), float(f["forecast_rate"]), float(f["implied_rate"])
        except ValueError:
            continue
        a = actuals.get((f["geo_level"], f["geo_id"], year))
        rows.append([f["area_name"], year, pct(fc), pct(implied), pct(a) if a is not None else "not published",
                     f["confidence"], f["basis"], f["note"], f["submitted_by"], f["submitted_at"][:10], f["model_run"]])
    return table(["Area", "Year", "Forecast", "Staff estimate", "Published actual", "Sure", "Based on", "Note", "By",
                  "Submitted", "Model run"], rows)


def render():
    scored, pending = scores()
    parts = []
    if not scored:
        years = sorted({y for _, y in pending})
        parts.append("<p class=box>No forecast can be scored yet. The first one waits on published %s figures. "
                     "Add them (a newer model run, or a file in <code>actuals/</code>) and run this report again.</p>"
                     % (years[0] if years else "actual"))
    else:
        groups = {}
        for r in scored:
            groups.setdefault((r["model_run"], r["year"], r["geo_level"]), []).append(r)
        parts.append("<h2>How close was the model?</h2>")
        parts.append(table(["Model run", "Year", "Level", "Areas", "Average miss (points)", "Bias (points)",
                            "Within 1 point", "Within 2 points", "No-change guess, average miss"],
                           [[k[0], k[1], k[2]] + summary([r for r in v if r["geo_id"] != ftbdata.REGION])
                            for k, v in sorted(groups.items()) if any(r["geo_id"] != ftbdata.REGION for r in v)]))
        cols = ["Model run", "Year", "Area", "Forecast", "Actual", "Miss (points)"]
        as_row = lambda r: [r["model_run"], r["year"], r["area_name"], pct(r["forecast_rate"]), pct(r["actual_rate"]),
                            pts(r["error_points"])]
        parts.append("<h2>Counties and service area</h2>")
        parts.append(table(cols, [as_row(r) for r in scored if r["geo_level"] == "county"]))
        worst = sorted((r for r in scored if r["geo_level"] == "tract"), key=lambda r: -abs(r["error_points"]))[:25]
        parts.append("<h2>25 largest tract misses</h2>" + table(cols, [as_row(r) for r in worst]))

    parts.append("<h2>What staff reported</h2>" + feedback_section())

    rows = []
    for (run_id, year), areas in sorted(pending.items()):
        for (level, geo_id), r in sorted(areas.items()):
            if level == "county":
                rows.append([run_id, year, ftbdata.area_name(level, geo_id, r), pct(r["rate"])])
    parts.append("<h2>Forecasts still waiting for actuals (county; tracts are in the saved run)</h2>")
    parts.append(table(["Model run", "Year", "Area", "Forecast"], rows))

    page = """<!doctype html><html lang=en><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<title>Forecast accuracy report</title><style>
body{font:14px/1.45 system-ui,sans-serif;max-width:1100px;margin:24px auto;padding:0 16px;color:#16212b;background:#fff}
h1{font-size:1.4rem;margin:0}h2{font-size:1rem;margin:28px 0 8px}.mut{color:#5c6b79}.w{overflow-x:auto}
.box{background:#fff4d6;color:#6b4a00;padding:10px 12px;border-radius:4px}
table{border-collapse:collapse;width:100%%}th,td{border-bottom:1px solid #d5dde4;padding:6px 8px;text-align:left;vertical-align:top}
th{font-size:.75rem;color:#5c6b79}</style>
<h1>Food insecurity forecast accuracy</h1><p class=mut>Generated %s. Miss = actual minus forecast, in percentage points
of the food insecurity rate; positive means reality was higher.</p>%s</html>""" % (date.today().isoformat(), "".join(parts))
    return page, scored


def write():
    os.makedirs(ftbdata.OUTPUT_DIR, exist_ok=True)
    page, scored = render()
    with open(os.path.join(ftbdata.OUTPUT_DIR, "accuracy_report.html"), "w", encoding="utf-8") as f:
        f.write(page)
    with open(os.path.join(ftbdata.OUTPUT_DIR, "accuracy_detail.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, DETAIL_COLUMNS)
        w.writeheader()
        w.writerows(scored)
    return page, len(scored)


if __name__ == "__main__":
    _, count = write()
    print("Scored %d forecast values. Wrote %s" % (count, os.path.join(ftbdata.OUTPUT_DIR, "accuracy_report.html")))
