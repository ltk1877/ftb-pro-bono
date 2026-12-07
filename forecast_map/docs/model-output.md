# Model output files

First received 2026-12-07. Stored as `model_runs/<run date>/county.csv` and `tract.csv`.

## Columns

| Column | county.csv | tract.csv | Notes |
|---|---|---|---|
| `county_fips` | yes | yes | 5 digits; county.csv also has `ALL` = FTB service area |
| `county_name` | yes | yes | "Citrus County, Florida" |
| `tract_id` | | yes | 11-digit GEOID |
| `source_year` | | yes | Always 2024 |
| `year` | yes | yes | 2020 to 2027 |
| `record_type` | yes | yes | `actual` (2020 to 2024) or `forecast` (2025 to 2027) |
| `method` | yes | yes | `MMG published`; lag-1 ridge; lag-2 ridge; lag-2 ridge on year+1 forecast |
| `population` | yes | yes | Forecast years repeat 2024 |
| `food_insecurity_rate` | yes | yes | Fraction (0.15 = 15%) |
| `food_insecure_persons` | yes | yes | Population x rate, rounded |

## Shape (this run)

- County: 88 rows = (10 counties + `ALL`) x 8 years, no blanks.
- Tract: 9,244 rows, 1,169 tracts. 1,133 have a forecast; 36 do not (18 have zero population, 18 are populated).
  174 rows have a blank rate.
- The map draws 1,161 tracts. The other 8 are zero-population tracts with no land boundary.
- Tract figures add up to the county figures.

## Questions for the modeller

1. **Strong pull toward the average.** All 113 tracts in the highest tenth (2024) are forecast to fall by 2027
   (mean 27.7% to 25.5%), and none of the 113 in the lowest tenth fall (7.6% to 9.4%). Some of this is expected from
   ridge regression, but staff will read it as "the worst areas are improving". Example: tract 12057012211 goes
   52.0% (2024), 54.6% (2025), 42.8% (2027).
2. **18 populated tracts (about 74,000 people) have no 2024 rate.** County population equals the sum of the tracts
   that do have one, so these people appear to be missing from county and service-area totals. Intended?
3. **No uncertainty range.** Can the model emit lower and upper bounds?
4. **Three forecast years.** FTB asked for five by default. Is 2028 to 2029 possible, and meaningful?
5. Does a backtest exist (for example forecast 2023 and 2024 from earlier years)? It would give FTB an accuracy
   figure now instead of waiting for 2025 to be published.
