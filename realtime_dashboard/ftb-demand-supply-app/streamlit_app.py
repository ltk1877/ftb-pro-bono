"""FTB Demand vs. Supply by County — Streamlit version of powerbi/ftb_demand_supply.dash,
with a county map view."""
import os
from datetime import date, timedelta

import altair as alt
import pandas as pd
import pydeck as pdk
import streamlit as st

from queries import DATE_PARAMS, QUERIES

st.set_page_config(page_title="FTB Demand vs. Supply", page_icon=":material/map:", layout="wide")

UNASSIGNED = "Unassigned"

# Approximate geographic centers of the Feeding Tampa Bay service counties.
COUNTY_CENTERS = {
    "Hillsborough": (27.90, -82.35),
    "Pinellas": (27.90, -82.74),
    "Polk": (27.95, -81.70),
    "Pasco": (28.30, -82.44),
    "Manatee": (27.48, -82.35),
    "Hernando": (28.55, -82.42),
    "Citrus": (28.85, -82.52),
    "Sumter": (28.70, -82.08),
    "Highlands": (27.34, -81.34),
    "Hardee": (27.49, -81.81),
}

# Map metric label -> (column, display format)
MAP_METRICS = {
    "Food-insecure persons": ("FI_PERSONS", "{:,.0f}"),
    "Food insecurity rate": ("FI_RATE", "{:.1%}"),
    "Lbs distributed (period)": ("LBS", "{:,.0f} lbs"),
    "Lbs per food-insecure person": ("LBS_PER_FI", "{:.1f} lbs"),
    "Agencies (period)": ("AGENCIES", "{:,.0f}"),
    "Poverty rate": ("POVERTY", "{:.1%}"),
    "Median income": ("MED_INCOME", "${:,.0f}"),
}

conn = st.connection("snowflake", ttl=os.getenv("SNOWFLAKE_CONNECTION_TTL"))


@st.cache_data(ttl=20 * 3600, show_spinner=False)  # 20 hours; NetSuite syncs about once a day
def load(name: str, start: date, end: date) -> pd.DataFrame:
    params = [start, end] * DATE_PARAMS[name]
    df = conn.query(QUERIES[name], params=params or None, ttl=0)
    for c in df.columns:
        if df[c].dtype == object and c not in ("COUNTY", "LABEL", "DAY_LABEL", "DOW", "SERIES", "WEEK",
                                               "SUPPLY_END_LABEL", "DEMAND_YEAR_LABEL"):
            try:
                df[c] = pd.to_numeric(df[c])
            except (ValueError, TypeError):
                pass
    return df


def clear_cache():
    load.clear()


def abbr(v, dec=1):
    if v is None or pd.isna(v):
        return "—"
    a = abs(v)
    if a >= 1e6:
        return f"{v / 1e6:.{dec}f}M"
    if a >= 1e3:
        return f"{v / 1e3:.0f}K"
    return f"{v:,.0f}"


def fmt(value, pattern):
    return "—" if value is None or pd.isna(value) else pattern.format(value)


def bar(df, field, title, fmt_axis, color_scheme):
    d = df[df[field].notna()]
    return (
        alt.Chart(d, title=title)
        .mark_bar()
        .encode(
            y=alt.Y("COUNTY:N", sort="-x", title=None),
            x=alt.X(f"{field}:Q", title=None, axis=alt.Axis(format=fmt_axis)),
            color=alt.condition(
                alt.datum.COUNTY == UNASSIGNED,
                alt.value("#9e9e9e"),
                alt.Color(f"{field}:Q", scale=alt.Scale(scheme=color_scheme), legend=None),
            ),
            tooltip=[alt.Tooltip("COUNTY:N"), alt.Tooltip(f"{field}:Q", format=fmt_axis)],
        )
        .properties(height=384)
    )


# ---------- Header + filters ----------
today = date.today()
PRESETS = {
    "Last 7 days": today - timedelta(days=7),
    "Last 2 weeks": today - timedelta(days=14),
    "Last 1 month": today - timedelta(days=30),
    "Last 3 months": today - timedelta(days=90),
    "Last 6 months": today - timedelta(days=182),
    "Last 12 months": today - timedelta(days=365),
    "Year to date": date(today.year, 1, 1),
    "All history": date(2015, 1, 1),
}
CUSTOM = "Custom"
if "date_range" not in st.session_state:
    st.session_state["date_preset"] = "Last 3 months"  # matches the dashboard default (90d)
    st.session_state["date_range"] = (PRESETS["Last 3 months"], today)


def apply_preset():
    preset = st.session_state["date_preset"]
    if preset in PRESETS:
        st.session_state["date_range"] = (PRESETS[preset], today)


def mark_custom():
    st.session_state["date_preset"] = CUSTOM


st.title("FTB Demand vs. Supply by County")
with st.container(horizontal=True, vertical_alignment="bottom"):
    st.selectbox("Quick range", [*PRESETS, CUSTOM], key="date_preset", on_change=apply_preset, width=180)
    picked = st.date_input("Distribution date (supply)", key="date_range", on_change=mark_custom,
                           max_value=today, format="YYYY-MM-DD", width=280)
    st.button("Refresh data", icon=":material/refresh:", on_click=clear_cache)
if isinstance(picked, (tuple, list)) and len(picked) == 2:
    start, end = picked
else:
    st.info("Pick an end date to apply the range.")
    st.stop()
st.caption(f"Supply period: {start:%b %d, %Y} – {end:%b %d, %Y} · "
           "Demand (Map the Meal Gap) is an annual snapshot and ignores this filter.")

with st.spinner("Loading data from Snowflake..."):
    county = load("COUNTY", start, end)
    kfi = load("KPI_FI", start, end)
    klbs = load("KPI_LBS_12MO", start, end)
    ktot = load("KPI_COUNTY_TOTALS", start, end)
    fresh = load("FRESHNESS", start, end).iloc[0]

demand = county[county["FI_PERSONS"].notna()].copy()
lbs_total = float(klbs["CURRENT_VALUE"].iloc[0]) if len(klbs) else 0.0
unassigned_lbs = county.loc[county["COUNTY"] == UNASSIGNED, "LBS"].sum()
days_since = int(fresh["DAYS_SINCE_LAST"])

# ---------- KPI groups (same labels and descriptions as the .dash header/KPI tiles) ----------
demand_year = fresh["DEMAND_YEAR_LABEL"]
lbs_per_fi = ktot["LBS_PER_FI"].iloc[0]
days_color = "green" if days_since <= 3 else "orange" if days_since <= 7 else "red"

with st.container(border=True):
    st.markdown("**Demand** · Map the Meal Gap (annual snapshot, not affected by the date filter)")
    d1, d2, _ = st.columns(3)
    with d1.container(border=True):
        st.metric("Food-Insecure Persons", abbr(kfi["CURRENT_VALUE"].iloc[0], 0),
                  help=f"Total food-insecure persons across the 10-county service area in the latest Map the "
                       f"Meal Gap year (currently {demand_year}). Subtitle is food-insecure persons divided by "
                       "total population. Annual snapshot; does not change day to day.")
        st.caption(kfi["LABEL"].iloc[0])
    with d2.container(border=True):
        st.metric("Demand Year (Map the Meal Gap)", demand_year,
                  help="Latest Map the Meal Gap year loaded in FTB.SILVER.CENSUS_TRACT. All food insecurity "
                       "figures use this year.")
        st.caption("Annual snapshot")

with st.container(border=True):
    st.markdown("**Supply** · NetSuite · Lbs, Agencies and Lbs per FI Person use the selected Distribution "
                "Date period")
    s1, s2, s3, s4, s5 = st.columns(5)
    with s1.container(border=True):
        st.metric("Lbs Distributed", abbr(lbs_total) + " lbs",
                  help="NetSuite distribution weight within the Distribution Date filter (default: last 90 days). "
                       "Includes all distributions, including those whose agency has no county match (shown as "
                       "\"Unassigned\" in the by-county charts), so it reconciles to the county breakdown total.")
        st.caption("Selected period, incl. Unassigned")
    with s2.container(border=True):
        st.metric("Agencies", fmt(ktot["AGENCIES"].iloc[0], "{:,.0f}"),
                  help="Distinct partner agencies with at least one distribution in the selected date range, "
                       "summed across counties.")
        st.caption("Selected period")
    with s3.container(border=True):
        st.metric("Lbs per FI Person", fmt(lbs_per_fi, "{:.1f} lbs"),
                  help=f"Lbs distributed in the selected date range divided by {demand_year} food-insecure "
                       "persons. Scales with the length of the range (90 days gives roughly a quarter of a "
                       "yearly ratio). A ratio, not unmet need.")
        st.caption(f"Period lbs ÷ {demand_year} FI persons")
    with s4.container(border=True):
        st.metric("Last Updated", fresh["SUPPLY_END_LABEL"],
                  help="Latest NetSuite transaction date synced to Snowflake.")
        st.caption("Latest NetSuite transaction")
    with s5.container(border=True):
        st.metric("Days Since Update", f"{days_since} days",
                  help="Days between today and the latest synced NetSuite transaction date. Green up to 3 days, "
                       "yellow 4-7, red over 7.")
        st.badge({"green": "Current", "orange": "Getting stale", "red": "Stale"}[days_color], color=days_color)
    if days_since > 7:
        st.warning(f"Supply data is {days_since} days old (last distribution {fresh['SUPPLY_END_LABEL']}). "
                   "Check the Stitch NetSuite sync.", icon=":material/schedule:")

tab_map, tab_daily, tab_bars, tab_tables = st.tabs(
    [":material/map: Map", ":material/calendar_month: Supply Stats", ":material/bar_chart: Demand vs. Supply",
     ":material/table: Tables"])

# ---------- Map ----------
with tab_map:
    left, right = st.columns([3, 1])
    # Defaults follow powerbi/powerbi_build_plan.md Phase 4: size = supply lbs, color = demand FI rate.
    with right:
        size_metric = st.selectbox("Bubble size", list(MAP_METRICS), index=2)
        color_metric = st.selectbox("Bubble color", list(MAP_METRICS), index=1)
    size_col, size_pattern = MAP_METRICS[size_metric]
    color_col, color_pattern = MAP_METRICS[color_metric]
    col, pattern, metric = color_col, color_pattern, color_metric  # county-detail ranking follows color

    m = county[county["COUNTY"].isin(COUNTY_CENTERS)].copy()
    m["LAT"] = m["COUNTY"].map(lambda c: COUNTY_CENTERS[c][0])
    m["LON"] = m["COUNTY"].map(lambda c: COUNTY_CENTERS[c][1])
    # Pixel nudges for labels that would overlap (Pinellas and Hillsborough are side by side).
    label_offsets = {"Pinellas": (-40, -38), "Hillsborough": (40, 38)}
    m["OFF_X"] = m["COUNTY"].map(lambda c: label_offsets.get(c, (0, 0))[0])
    m["OFF_Y"] = m["COUNTY"].map(lambda c: label_offsets.get(c, (0, 0))[1])

    svals = m[size_col].astype(float)
    smax = svals.max() if svals.notna().any() and svals.max() > 0 else 1
    m["RADIUS"] = 5000 + 17000 * (svals.fillna(0) / smax).clip(lower=0) ** 0.5

    cvals = m[color_col].astype(float)
    cmin, cmax = cvals.min(), cvals.max()
    share = ((cvals - cmin) / (cmax - cmin)).fillna(0) if cmax > cmin else cvals * 0 + 0.5
    # Always a light, label-free basemap (independent of the app theme): only our county names are drawn.
    stops = [(255, 237, 160), (253, 141, 60), (189, 0, 38)]  # light yellow -> orange -> dark red
    outline, alpha = [70, 70, 70], 210
    lo, hi = stops[0], stops[-1]

    def ramp(t):
        a, b, f = (stops[0], stops[1], t * 2) if t <= 0.5 else (stops[1], stops[2], (t - 0.5) * 2)
        return [round(a[i] + (b[i] - a[i]) * f) for i in range(3)]

    rgb = share.map(ramp)
    for i, ch in enumerate("RGB"):
        m[ch] = rgb.map(lambda c, i=i: c[i])

    m["SIZE_TXT"] = svals.map(lambda v: fmt(v, size_pattern))
    m["COLOR_TXT"] = cvals.map(lambda v: fmt(v, color_pattern))
    m["POP_TXT"] = m["POPULATION"].map(lambda v: fmt(v, "{:,.0f}"))
    m["FI_TXT"] = m["FI_PERSONS"].map(lambda v: fmt(v, "{:,.0f}"))
    m["RATE_TXT"] = m["FI_RATE"].map(lambda v: fmt(v, "{:.1%}"))
    m["LBS_TXT"] = m["LBS"].map(lambda v: fmt(v, "{:,.0f}"))
    m["LPF_TXT"] = m["LBS_PER_FI"].map(lambda v: fmt(v, "{:.1f}"))
    m["AG_TXT"] = m["AGENCIES"].map(lambda v: fmt(v, "{:,.0f}"))

    layers = [
        pdk.Layer("ScatterplotLayer", id="counties", data=m, get_position="[LON, LAT]",
                  get_radius="RADIUS", get_fill_color=f"[R, G, B, {alpha}]", get_line_color=outline,
                  line_width_min_pixels=1.5, stroked=True, pickable=True, auto_highlight=True),
        pdk.Layer("TextLayer", id="labels", data=m, get_position="[LON, LAT]", get_text="COUNTY",
                  get_size=18, size_scale=1.4, get_color=[15, 30, 70], font_weight=800,
                  get_text_anchor='"middle"', get_alignment_baseline='"center"',
                  get_pixel_offset="[OFF_X, OFF_Y]", font_settings={"sdf": True, "fontSize": 64, "buffer": 8},
                  outline_width=6, outline_color=[255, 255, 255, 255]),
    ]
    window = f"{start:%Y-%m-%d} – {end:%Y-%m-%d}"
    tooltip = {
        "html": "<b style='font-size:13px'>{COUNTY}</b><br/>"
                f"<b>Size</b> ({size_metric}): {{SIZE_TXT}}<br/>"
                f"<b>Color</b> ({color_metric}): {{COLOR_TXT}}<br/>"
                "Pop {POP_TXT} · FI {FI_TXT} ({RATE_TXT})<br/>"
                "Lbs {LBS_TXT} · Lbs/FI {LPF_TXT} · Agencies {AG_TXT}<br/>"
                f"<span style='opacity:0.75'>MMG {fresh['DEMAND_YEAR_LABEL']} · Supply {window}</span>",
        "style": {"fontSize": "11px", "lineHeight": "1.35", "padding": "6px 8px", "maxWidth": "340px",
                  "whiteSpace": "normal"},
    }
    deck = pdk.Deck(layers=layers, tooltip=tooltip,
                    map_style="https://basemaps.cartocdn.com/gl/positron-nolabels-gl-style/style.json",
                    # Fixed view framing the 10 service counties; pan and zoom are disabled.
                    views=[pdk.View(type="MapView", controller=False)],
                    initial_view_state=pdk.ViewState(latitude=27.95, longitude=-82.05, zoom=7.2,
                                                     min_zoom=7.2, max_zoom=7.2, pitch=0, bearing=0))
    with left:
        event = st.pydeck_chart(deck, on_select="rerun", selection_mode="single-object", key="county_map",
                                height=640)
        st.html(
            "<div style='display:flex;align-items:center;gap:8px;font-size:0.85rem'>"
            f"<span><b>Color:</b> {color_metric}</span>"
            f"<span>{fmt(cmin, color_pattern)}</span>"
            f"<span style='width:160px;height:12px;border-radius:3px;background:linear-gradient(90deg,"
            f"rgb{stops[0]},rgb{stops[1]},rgb{stops[2]})'></span>"
            f"<span>{fmt(cmax, color_pattern)}</span>"
            f"<span style='margin-left:16px'><b>Size:</b> {size_metric} "
            f"(largest = {fmt(svals.max(), size_pattern)})</span></div>")
        st.caption(f"Demand: MMG {fresh['DEMAND_YEAR_LABEL']} (annual snapshot) · Supply: NetSuite distribution, "
                   f"{window}. Positions are approximate county centers. Unassigned distributions "
                   f"({unassigned_lbs:,.0f} lbs) have no county and are not mapped.")

    selected = None
    try:
        objs = event.selection.objects.get("counties", [])
        if objs:
            selected = objs[0]["COUNTY"]
    except AttributeError:
        pass
    with right:
        options = list(m.sort_values(col, ascending=False)["COUNTY"])
        pick = st.selectbox("County detail", options, index=options.index(selected) if selected in options else 0,
                            help="Click a circle on the map or choose here.")
        row = m[m["COUNTY"] == pick].iloc[0]
        rank = int(m[col].rank(ascending=False, method="min")[m["COUNTY"] == pick].iloc[0]) \
            if pd.notna(row[col]) else None
        with st.container(border=True):
            st.subheader(pick)
            st.metric(f"Color · {metric}", fmt(row[col], pattern), help=f"Rank {rank} of {len(m)}" if rank else None)
            if size_col != col:
                st.metric(f"Size · {size_metric}", fmt(row[size_col], size_pattern))
            st.metric("Food-insecure persons", fmt(row["FI_PERSONS"], "{:,.0f}"),
                      delta=fmt(row["FI_RATE"], "{:.1%}") + " rate", delta_color="off")
            st.metric("Lbs distributed (period)", fmt(row["LBS"], "{:,.0f}"))
            st.metric("Lbs per FI person", fmt(row["LBS_PER_FI"], "{:.1f}"))
            st.metric("Agencies / records", f"{fmt(row['AGENCIES'], '{:,.0f}')} / {fmt(row['DIST_ROWS'], '{:,.0f}')}")

# ---------- Demand vs. Supply bars ----------
with tab_bars:
    yr = fresh["DEMAND_YEAR_LABEL"]
    c1, c2 = st.columns(2)
    c1.altair_chart(bar(demand, "FI_PERSONS", f"Food-insecure persons by county (MMG {yr})", ",.0f", "orangered"),
                    alt=f"Food-insecure persons by county, MMG {yr}")
    c2.altair_chart(bar(demand, "FI_RATE", "Food insecurity (%) by county", ".1%", "orangered"),
                    alt="Food insecurity rate by county")
    c3, c4 = st.columns(2)
    c3.altair_chart(bar(county, "LBS", "Lbs distributed by county (selected period)", "~s", "blues"),
                    alt="Lbs distributed by county including Unassigned")
    c4.altair_chart(bar(county, "LBS_PER_FI", "Lbs per food-insecure person (selected period)", ".1f", "blues"),
                    alt="Lbs per food-insecure person by county")
    st.caption(f"Lbs distributed {lbs_total:,.0f} = sum of county bars {county['LBS'].sum():,.0f} "
               f"(incl. Unassigned {unassigned_lbs:,.0f} lbs, grey: agency has no county match).")

# ---------- Tables ----------
with tab_tables:
    st.subheader("Demand drivers by county")
    st.caption("Population-weighted averages of tract values.")
    drivers = demand.sort_values("FI_RATE", ascending=False)[
        ["COUNTY", "FI_RATE", "POVERTY", "UNEMPLOYMENT", "DISABILITY", "HOMEOWNERSHIP", "BLACK", "HISPANIC",
         "MED_INCOME"]]
    st.dataframe(drivers, hide_index=True, width="stretch", column_config={
        "COUNTY": "County", "FI_RATE": st.column_config.NumberColumn("Food insecurity", format="percent"),
        "POVERTY": st.column_config.NumberColumn("Poverty", format="percent"),
        "UNEMPLOYMENT": st.column_config.NumberColumn("Unemployment", format="percent"),
        "DISABILITY": st.column_config.NumberColumn("Disability", format="percent"),
        "HOMEOWNERSHIP": st.column_config.NumberColumn("Homeownership", format="percent"),
        "BLACK": st.column_config.NumberColumn("Black", format="percent"),
        "HISPANIC": st.column_config.NumberColumn("Hispanic", format="percent"),
        "MED_INCOME": st.column_config.NumberColumn("Median income", format="dollar"),
    })
    st.subheader("County demand vs. supply detail")
    st.dataframe(
        county[["COUNTY", "POPULATION", "FI_PERSONS", "FI_RATE", "LBS", "AGENCIES", "DIST_ROWS", "LBS_PER_FI"]],
        hide_index=True, width="stretch", column_config={
            "COUNTY": "County",
            "POPULATION": st.column_config.NumberColumn("Population", format="localized"),
            "FI_PERSONS": st.column_config.NumberColumn("Food-insecure", format="localized"),
            "FI_RATE": st.column_config.NumberColumn("Rate", format="percent"),
            "LBS": st.column_config.NumberColumn("Lbs (period)", format="localized"),
            "AGENCIES": st.column_config.NumberColumn("Agencies", format="localized"),
            "DIST_ROWS": st.column_config.NumberColumn("Records", format="localized"),
            "LBS_PER_FI": st.column_config.NumberColumn("Lbs per FI person", format="%.1f"),
        })
    st.caption("Unassigned = distributions whose agency is missing from CUSTOMER or has no county; "
               "no demand data applies.")

# ---------- Supply Stats ----------
with tab_daily:
    with st.spinner("Loading daily data..."):
        ld = load("LATEST_DAY", start, end).iloc[0]
        dt = load("DAILY_TREND", start, end)
        wd = load("WEEKDAY", start, end)
        cw = load("COUNTY_WEEK", start, end)
        mc = load("MONTHLY_COVERAGE", start, end)

    st.markdown(f"**Latest day:** {ld['DAY_LABEL']} · the most recent distribution date synced from NetSuite "
                "(not affected by the date filter)")
    d1, d2, d3 = st.columns(3)
    d1.metric("Lbs distributed (latest day)", abbr(ld["LBS"]) + " lbs", border=True)
    d2.metric("Distribution records (latest day)", fmt(ld["DIST_ROWS"], "{:,.0f}"), border=True)
    d3.metric("Agencies served (latest day)", fmt(ld["AGENCIES"], "{:,.0f}"), border=True)

    dt["TRANS_DATE"] = pd.to_datetime(dt["TRANS_DATE"])
    wide = (dt.pivot_table(index="TRANS_DATE", columns="SERIES", values="LBS", aggfunc="sum")
            .rename(columns={"Daily lbs": "DAILY_LBS", "7-day average": "AVG_7D"}).reset_index())
    both_tip = [alt.Tooltip("TRANS_DATE:T", title="Date", format="%a %b %-d, %Y"),
                alt.Tooltip("DAILY_LBS:Q", title="Daily lbs", format=",.0f"),
                alt.Tooltip("AVG_7D:Q", title="7-day average", format=",.0f")]
    hover = alt.selection_point(name="day_hover", fields=["TRANS_DATE"], nearest=True, on="pointerover",
                                empty=False, clear="pointerout")
    base = alt.Chart(wide).encode(x=alt.X("TRANS_DATE:T", title=None))
    bars_ = base.mark_bar(color="#9ecae1").encode(
        y=alt.Y("DAILY_LBS:Q", title="Lbs", axis=alt.Axis(format="~s")), tooltip=both_tip)
    line_ = base.mark_line(color="#d94801", strokeWidth=2.5).encode(y="AVG_7D:Q", tooltip=both_tip)
    guide = base.mark_rule(color="gray", strokeDash=[4, 3]).encode(
        opacity=alt.condition(hover, alt.value(0.8), alt.value(0)), tooltip=both_tip).add_params(hover)
    line_ = line_ + guide
    st.altair_chart((bars_ + line_).properties(title="Daily lbs distributed with 7-day average", height=450),
                    alt="Daily lbs distributed with a 7-day average line")

    order = list(cw.groupby("COUNTY")["LBS"].sum().sort_values(ascending=False).index)
    if UNASSIGNED in order:
        order = [c for c in order if c != UNASSIGNED] + [UNASSIGNED]
    st.altair_chart(
        alt.Chart(cw, title="Weekly lbs by county").mark_rect().encode(
            x=alt.X("WEEK:O", title="Week starting"), y=alt.Y("COUNTY:N", sort=order, title=None),
            color=alt.Color("LBS:Q", scale=alt.Scale(scheme="redblue", reverse=True), title="Lbs"),
            tooltip=["COUNTY", "WEEK", alt.Tooltip("LBS:Q", format=",.0f")]).properties(height=570),
        alt="Heatmap of weekly lbs distributed by county")

    c1, c2 = st.columns(2)
    c1.altair_chart(
        alt.Chart(wd, title="Average lbs by day of week").mark_bar(color="#4a78a8").encode(
            x=alt.X("DOW:N", sort=alt.SortField("DOW_NUM"), title=None),
            y=alt.Y("AVG_LBS:Q", title="Avg lbs", axis=alt.Axis(format="~s")),
            tooltip=["DOW", alt.Tooltip("AVG_LBS:Q", format=",.0f")]).properties(height=450),
        alt="Average lbs distributed by day of week")
    c2.altair_chart(
        alt.Chart(mc, title="Data coverage: records per month (last 12 months)").mark_bar(color="#4a78a8").encode(
            x=alt.X("MONTH:T", timeUnit="yearmonth", title=None), y=alt.Y("DIST_ROWS:Q", title="Records"),
            tooltip=[alt.Tooltip("MONTH:T", timeUnit="yearmonth", title="Month"), "DIST_ROWS", "DAYS"]
        ).properties(height=450),
        alt="Distribution records per month for the last 12 months")
