"""Build output/forecast_map.html from the latest model run. Run this after the model writes a new run.

    python3 app/build.py
"""
import json
import os

import ftbdata


def page_data(server=False):
    run_id, run = ftbdata.latest_run()
    years = sorted({y for s in run.values() for y in s})
    forecast = sorted({y for s in run.values() for y, r in s.items() if r["type"] == "forecast"})
    areas = {"county": {}, "tract": {}}
    for (level, geo_id), series in run.items():
        get = lambda key, nd: [None if y not in series or series[y][key] is None else round(series[y][key], nd)
                               for y in years]
        areas[level][geo_id] = {"rate": get("rate", 5), "ppl": get("persons", 0)}
    return {"run": run_id, "years": years, "firstForecast": forecast[0], "areas": areas, "server": server,
            "confidence": ftbdata.CONFIDENCE, "basis": ftbdata.BASIS, "columns": ftbdata.FEEDBACK_COLUMNS,
            "feedback": ftbdata.load_feedback()}


def render(server=False):
    here = os.path.dirname(os.path.abspath(__file__))
    with open(os.path.join(here, "template.html"), encoding="utf-8") as f:
        html = f.read()
    with open(os.path.join(here, "geo.json"), encoding="utf-8") as f:
        geo = f.read()
    data = json.dumps(page_data(server), separators=(",", ":")).replace("<", "\\u003c")
    return html.replace("/*__GEO__*/", "const GEO = " + geo + ";").replace("/*__DATA__*/", "const DATA = " + data + ";")


def main():
    os.makedirs(ftbdata.OUTPUT_DIR, exist_ok=True)
    out = os.path.join(ftbdata.OUTPUT_DIR, "forecast_map.html")
    with open(out, "w", encoding="utf-8") as f:
        f.write(render())
    print("Wrote", out)


if __name__ == "__main__":
    main()
