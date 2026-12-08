"""Shared loading of model runs, actuals and staff feedback. Standard library only.

model_runs/<run id>/county.csv, tract.csv   one frozen folder per model run (never overwrite an old one)
actuals/*.csv                               optional newer published figures, same columns as the model files
feedback/*.csv                              staff feedback (feedback.csv is written by serve.py)
"""
import csv
import glob
import os
import re
import threading
import uuid
from datetime import datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RUNS_DIR = os.path.join(ROOT, "model_runs")
ACTUALS_DIR = os.path.join(ROOT, "actuals")
FEEDBACK_DIR = os.path.join(ROOT, "feedback")
OUTPUT_DIR = os.path.join(ROOT, "output")

LEVELS = ("county", "tract")
REGION = "ALL"  # county.csv row for the whole service area
CONFIDENCE = ("High", "Medium", "Low")
BASIS = ("Our distribution records", "Reports from partner agencies", "211 call volume", "Staff judgment", "Other")
FEEDBACK_COLUMNS = ["feedback_id", "submitted_at", "submitted_by", "model_run", "geo_level", "geo_id", "area_name",
                    "forecast_year", "forecast_rate", "pct_diff", "implied_rate", "confidence", "basis", "note", "status"]
_lock = threading.Lock()


def _num(text):
    return float(text) if text not in (None, "") else None


def read_model_csv(path):
    """Rows of a county or tract model file, normalised. Level is detected from the id column."""
    with open(path, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        cols = set(reader.fieldnames or [])
        level = "tract" if "tract_id" in cols else "county"
        need = {"tract_id" if level == "tract" else "county_fips", "county_name", "year", "record_type",
                "population", "food_insecurity_rate", "food_insecure_persons"}
        if need - cols:
            raise ValueError("%s is missing columns: %s" % (path, ", ".join(sorted(need - cols))))
        rows = []
        for r in reader:
            if r["record_type"] not in ("actual", "forecast"):
                raise ValueError("%s has an unknown record_type: %r" % (path, r["record_type"]))
            rows.append({"level": level, "id": r["tract_id" if level == "tract" else "county_fips"],
                         "county_fips": r["county_fips"], "county": r["county_name"].split(" County")[0],
                         "year": int(r["year"]), "type": r["record_type"], "method": r.get("method", ""),
                         "pop": _num(r["population"]), "rate": _num(r["food_insecurity_rate"]),
                         "persons": _num(r["food_insecure_persons"])})
    return rows


def run_ids():
    return sorted(d for d in os.listdir(RUNS_DIR)
                  if os.path.isfile(os.path.join(RUNS_DIR, d, "county.csv"))
                  and os.path.isfile(os.path.join(RUNS_DIR, d, "tract.csv")))


def load_run(run_id):
    """{(level, id): {year: row}}"""
    out = {}
    for level in LEVELS:
        for r in read_model_csv(os.path.join(RUNS_DIR, run_id, level + ".csv")):
            out.setdefault((r["level"], r["id"]), {})[r["year"]] = r
    return out


def latest_run():
    ids = run_ids()
    if not ids:
        raise SystemExit("No model run found. Add model_runs/<YYYY-MM-DD>/county.csv and tract.csv")
    return ids[-1], load_run(ids[-1])


def load_actuals():
    """{(level, id, year): rate} from every run and the actuals folder. Later sources win."""
    paths = [os.path.join(RUNS_DIR, r, lv + ".csv") for r in run_ids() for lv in LEVELS]
    paths += sorted(glob.glob(os.path.join(ACTUALS_DIR, "*.csv")))
    out = {}
    for p in paths:
        for r in read_model_csv(p):
            if r["type"] == "actual" and r["rate"] is not None:
                out[(r["level"], r["id"], r["year"])] = r["rate"]
    return out


def area_name(level, geo_id, row):
    if level == "county":
        return "FTB service area" if geo_id == REGION else row["county"] + " County"
    n = int(geo_id[5:])
    label = str(n // 100) if n % 100 == 0 else "%d.%02d" % divmod(n, 100)
    return "Tract %s (%s)" % (label, row["county"])


# ---------- feedback ----------
def load_feedback():
    """All feedback rows from feedback/*.csv, de-duplicated by id (a withdrawn copy wins)."""
    rows = {}
    for p in sorted(glob.glob(os.path.join(FEEDBACK_DIR, "*.csv"))):
        with open(p, newline="", encoding="utf-8-sig") as f:
            for r in csv.DictReader(f):
                fid = r.get("feedback_id")
                if not fid or (fid in rows and rows[fid]["status"] == "Withdrawn"):
                    continue
                rows[fid] = {c: r.get(c) or "" for c in FEEDBACK_COLUMNS}
    return sorted(rows.values(), key=lambda r: r["submitted_at"])


def _cell(text, limit):
    """Trim free text and stop spreadsheet programs from reading it as a formula."""
    text = str(text or "").strip()[:limit]
    return "'" + text if re.match(r"[=+\-@\t\r]", text) else text


def make_feedback(payload):
    """Validate a form submission. The forecast value comes from the stored run, not from the browser."""
    run_id = str(payload.get("model_run", ""))
    if run_id not in run_ids():
        raise ValueError("Unknown model run. Reload the page.")
    level, geo_id = payload.get("geo_level"), str(payload.get("geo_id", ""))
    series = load_run(run_id).get((level, geo_id))
    if not series:
        raise ValueError("Unknown area.")
    try:
        year, pct = int(payload["forecast_year"]), float(payload["pct_diff"])
    except (KeyError, TypeError, ValueError):
        raise ValueError("Year and difference must be numbers.")
    row = series.get(year)
    if not row or row["type"] != "forecast" or row["rate"] is None:
        raise ValueError("There is no forecast for that area and year.")
    if not -100 <= pct <= 100:  # also rejects NaN
        raise ValueError("The difference must be between -100% and 100%.")
    if payload.get("confidence") not in CONFIDENCE or payload.get("basis") not in BASIS:
        raise ValueError("Pick how sure you are and what this is based on.")
    return {"feedback_id": uuid.uuid4().hex, "submitted_at": datetime.now().isoformat(timespec="seconds"),
            "submitted_by": _cell(payload.get("submitted_by"), 80), "model_run": run_id, "geo_level": level,
            "geo_id": geo_id, "area_name": area_name(level, geo_id, row), "forecast_year": str(year),
            "forecast_rate": "%.5f" % row["rate"], "pct_diff": "%g" % round(pct, 2),
            "implied_rate": "%.5f" % (row["rate"] * (1 + pct / 100)), "confidence": payload["confidence"],
            "basis": payload["basis"], "note": _cell(payload.get("note"), 1000), "status": "Submitted"}


def _write(path, rows):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, FEEDBACK_COLUMNS, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    os.replace(tmp, path)  # never leaves a half-written file


def _read(path):
    if not os.path.exists(path):
        return []
    with open(path, newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def add_feedback(row):
    path = os.path.join(FEEDBACK_DIR, "feedback.csv")
    with _lock:
        _write(path, _read(path) + [row])


def withdraw_feedback(feedback_id):
    """Rows are kept for the record, only marked Withdrawn."""
    found = False
    with _lock:
        for p in glob.glob(os.path.join(FEEDBACK_DIR, "*.csv")):
            rows = _read(p)
            hits = [r for r in rows if r.get("feedback_id") == feedback_id]
            for r in hits:
                r["status"] = "Withdrawn"
            if hits:
                _write(p, rows)
                found = True
    return found
