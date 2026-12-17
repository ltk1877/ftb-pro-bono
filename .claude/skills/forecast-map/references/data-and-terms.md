# Data facts, wording and known issues

## Service area

Ten counties: Citrus, Hardee, Hernando, Highlands, Hillsborough, Manatee, Pasco, Pinellas, Polk, Sumter. **Sumter, not
Sarasota** (an early draft got this wrong). FIPS: 12017, 12049, 12053, 12055, 12057, 12081, 12101, 12103, 12105, 12119.

## What the numbers are

- **Published (`actual`):** Feeding America Map the Meal Gap estimates, 2020 to 2024 in the first run. These are
  themselves model-based estimates from Feeding America, not a count of people.
- **Forecast:** estimates from the project's model, 2025 to 2027 in the first run. Methods named in the file: lag-1 ridge,
  lag-2 ridge, lag-2 ridge on the year+1 forecast. No uncertainty range is provided. Population is held at its 2024 value
  for forecast years, so changes in head counts come only from changes in the rate.
- **Rates** are fractions in the files (0.15) and percentages on the page (15.0%). Changes in rates are shown in
  percentage points ("+0.3 pts"); changes in head counts in percent.
- **Region totals** on the page come from the county file's `ALL` row and the county rows, not from adding up the map.
- Tract figures add up to the county figures in the first run.
- Map the Meal Gap publishes about a year and a half after the data year (2024 data came out July 28, 2026). 2025 is
  expected in spring or summer 2027, 2026 around mid-2028, 2027 around mid-2029. The 2026 edition is reported as the
  last built on USDA survey data, so later figures may use a different method.

## Wording

Use: "food insecurity rate", "people experiencing food insecurity", "published", "forecast", "census tract", "county".
Avoid: "households in need", "meals needed", "need score". The data measures food insecurity, not demand for any one
program, and the numbers describe people, not households. "ALICE households" is the correct term only where ALICE
(United Way) data is used, which it is not on this page.

## Known issues in the first model run (2026-12-07), open with the modeller

1. Strong pull toward the average: every tract in the highest tenth (2024) is forecast to fall by 2027, and none in the
   lowest tenth fall. Staff may read this as "the worst areas are improving".
2. 18 populated tracts (about 74,000 people) have no 2024 rate and so no forecast; county totals appear to leave them out.
3. 36 tracts have no forecast at all (18 of them have zero population).
4. No uncertainty range, and only 3 forecast years (FTB asked for 5).
5. The map draws 1,161 tracts; the data has 1,169. The 8 extra are zero-population tracts with no land boundary.
6. The code that produced these files is not in this repository.

See `docs/model-output.md` for the full list; keep it current if the model changes.

## Other data in the wider project (not used by this page)

Snowflake database `FTB`: `GOLD` holds small county and tract snapshots, `BRONZE` holds a full export from Ceres (FTB's
retired Business Central system), `SILVER` holds dynamic tables. Agency and meals data exist there but have no dates and
mix hub agencies with pantries; they are not wired into this page. See `docs/data-sources.md`. The rest of this repo
(`models/`, `notebooks/`, `scripts/`, `src/`) is the previous team's ZIP-level modeling and ingestion work.

## Privacy

The model CSVs are aggregate estimates and are tracked in git. Staff feedback (`feedback/`) holds names and free-text
notes and must not be committed. Notes should not contain client names or personal details, and the form says so.
