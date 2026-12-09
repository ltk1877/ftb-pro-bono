"""SQL for the FTB Demand vs. Supply app.

Copied verbatim from powerbi/ftb_demand_supply.dash datasources. Each
{{ filter('TRANS_DATE') }} placeholder is replaced by a bound
`BETWEEN ? AND ?` predicate; DATE_PARAMS gives how many (start, end) pairs
each query needs.
"""

QUERIES = {}
DATE_PARAMS = {}

QUERIES["COUNTY"] = r"""
WITH demand AS (
    SELECT
        INITCAP(TRIM(REGEXP_REPLACE(county, '\\s+County$', '', 1, 1, 'i'))) AS COUNTY,
        MAX(year) AS DEMAND_YEAR,
        SUM(total_population) AS POPULATION,
        SUM(food_insecure_persons) AS FI_PERSONS,
        SUM(food_insecure_persons) / NULLIF(SUM(total_population), 0) AS FI_RATE,
        SUM(poverty_rate * total_population) / NULLIF(SUM(IFF(poverty_rate IS NULL, 0, total_population)), 0) AS POVERTY,
        SUM(unemployment_rate * total_population) / NULLIF(SUM(IFF(unemployment_rate IS NULL, 0, total_population)), 0) AS UNEMPLOYMENT,
        SUM(disability_rate * total_population) / NULLIF(SUM(IFF(disability_rate IS NULL, 0, total_population)), 0) AS DISABILITY,
        SUM(homeownership_rate * total_population) / NULLIF(SUM(IFF(homeownership_rate IS NULL, 0, total_population)), 0) AS HOMEOWNERSHIP,
        SUM(black_rate * total_population) / NULLIF(SUM(IFF(black_rate IS NULL, 0, total_population)), 0) AS BLACK,
        SUM(hispanic_rate * total_population) / NULLIF(SUM(IFF(hispanic_rate IS NULL, 0, total_population)), 0) AS HISPANIC,
        SUM(median_income * total_population) / NULLIF(SUM(IFF(median_income IS NULL, 0, total_population)), 0) AS MED_INCOME
    FROM FTB.SILVER.CENSUS_TRACT
    WHERE
        food_bank = 'Feeding Tampa Bay'
        AND county IS NOT NULL
        AND year = (SELECT MAX(year) FROM FTB.SILVER.CENSUS_TRACT WHERE food_bank = 'Feeding Tampa Bay')
    GROUP BY
        1
),
bounds AS (
    SELECT
        MAX(custrecord_fds_trans_date)::DATE AS MAX_DT
    FROM STITCH.SNOWFLAKE_NS_INT.CUSTOMRECORD_FOOD_DISTRIBUTION_SUMMARY
),
supply AS (
    SELECT
        COALESCE(INITCAP(TRIM(REGEXP_REPLACE(cn.name, '\\s+County$', '', 1, 1, 'i'))), 'Unassigned') AS COUNTY,
        SUM(f.custrecord_fds_total_weight) AS LBS,
        COUNT(*) AS DIST_ROWS,
        COUNT(DISTINCT f.custrecord_fds_agency) AS AGENCIES
    FROM STITCH.SNOWFLAKE_NS_INT.CUSTOMRECORD_FOOD_DISTRIBUTION_SUMMARY f
    LEFT JOIN STITCH.SNOWFLAKE_NS_INT.CUSTOMER c
        ON c.id = f.custrecord_fds_agency
    LEFT JOIN STITCH.SNOWFLAKE_NS_INT.CUSTOMLIST_FB_MHI_UNC_COUNTY cn
        ON cn.id = c.custentity_fb_mhi_unc_county
    WHERE
        f.custrecord_fds_trans_date::DATE BETWEEN ? AND ?
    GROUP BY
        1
),
county AS (
    SELECT
        COALESCE(d.COUNTY, s.COUNTY) AS COUNTY,
        d.DEMAND_YEAR, d.POPULATION, d.FI_PERSONS, d.FI_RATE,
        d.POVERTY, d.UNEMPLOYMENT, d.DISABILITY, d.HOMEOWNERSHIP, d.BLACK, d.HISPANIC, d.MED_INCOME,
        s.LBS, s.DIST_ROWS, s.AGENCIES,
        s.LBS / NULLIF(d.FI_PERSONS, 0) AS LBS_PER_FI
    FROM demand d
    FULL OUTER JOIN supply s
        ON s.COUNTY = d.COUNTY
)
SELECT
    COUNTY,
    FI_RATE,
    FI_PERSONS,
    POPULATION,
    ROUND(LBS) AS LBS,
    AGENCIES,
    DIST_ROWS,
    LBS_PER_FI,
    POVERTY,
    UNEMPLOYMENT,
    DISABILITY,
    HOMEOWNERSHIP,
    BLACK,
    HISPANIC,
    ROUND(MED_INCOME) AS MED_INCOME
FROM county
ORDER BY
    FI_PERSONS DESC NULLS LAST
"""
DATE_PARAMS["COUNTY"] = 1

QUERIES["KPI_FI"] = r"""
WITH latest AS (
    SELECT
        SUM(food_insecure_persons) AS FI,
        SUM(total_population) AS POP
    FROM FTB.SILVER.CENSUS_TRACT
    WHERE
        food_bank = 'Feeding Tampa Bay'
        AND year = (SELECT MAX(year) FROM FTB.SILVER.CENSUS_TRACT WHERE food_bank = 'Feeding Tampa Bay')
)
SELECT
    FI AS CURRENT_VALUE,
    TO_CHAR(ROUND(100 * FI / NULLIF(POP, 0), 1), 'FM990.0') || '% insecurity rate' AS LABEL
FROM latest
"""
DATE_PARAMS["KPI_FI"] = 0

QUERIES["KPI_LBS_12MO"] = r"""
WITH bounds AS (
    SELECT
        MAX(custrecord_fds_trans_date)::DATE AS MAX_DT
    FROM STITCH.SNOWFLAKE_NS_INT.CUSTOMRECORD_FOOD_DISTRIBUTION_SUMMARY
),
weekly AS (
    SELECT
        DATE_TRUNC('week', f.custrecord_fds_trans_date)::DATE AS WEEK,
        SUM(f.custrecord_fds_total_weight) AS WEEKLY_LBS
    FROM STITCH.SNOWFLAKE_NS_INT.CUSTOMRECORD_FOOD_DISTRIBUTION_SUMMARY f
    WHERE
        f.custrecord_fds_trans_date::DATE BETWEEN ? AND ?
    GROUP BY
        1
)
SELECT
    WEEK,
    WEEKLY_LBS,
    SUM(WEEKLY_LBS) OVER () AS CURRENT_VALUE
FROM weekly
ORDER BY
    WEEK
"""
DATE_PARAMS["KPI_LBS_12MO"] = 1

QUERIES["KPI_COUNTY_TOTALS"] = r"""
WITH demand AS (
    SELECT
        INITCAP(TRIM(REGEXP_REPLACE(county, '\\s+County$', '', 1, 1, 'i'))) AS COUNTY,
        MAX(year) AS DEMAND_YEAR,
        SUM(total_population) AS POPULATION,
        SUM(food_insecure_persons) AS FI_PERSONS,
        SUM(food_insecure_persons) / NULLIF(SUM(total_population), 0) AS FI_RATE,
        SUM(poverty_rate * total_population) / NULLIF(SUM(IFF(poverty_rate IS NULL, 0, total_population)), 0) AS POVERTY,
        SUM(unemployment_rate * total_population) / NULLIF(SUM(IFF(unemployment_rate IS NULL, 0, total_population)), 0) AS UNEMPLOYMENT,
        SUM(disability_rate * total_population) / NULLIF(SUM(IFF(disability_rate IS NULL, 0, total_population)), 0) AS DISABILITY,
        SUM(homeownership_rate * total_population) / NULLIF(SUM(IFF(homeownership_rate IS NULL, 0, total_population)), 0) AS HOMEOWNERSHIP,
        SUM(black_rate * total_population) / NULLIF(SUM(IFF(black_rate IS NULL, 0, total_population)), 0) AS BLACK,
        SUM(hispanic_rate * total_population) / NULLIF(SUM(IFF(hispanic_rate IS NULL, 0, total_population)), 0) AS HISPANIC,
        SUM(median_income * total_population) / NULLIF(SUM(IFF(median_income IS NULL, 0, total_population)), 0) AS MED_INCOME
    FROM FTB.SILVER.CENSUS_TRACT
    WHERE
        food_bank = 'Feeding Tampa Bay'
        AND county IS NOT NULL
        AND year = (SELECT MAX(year) FROM FTB.SILVER.CENSUS_TRACT WHERE food_bank = 'Feeding Tampa Bay')
    GROUP BY
        1
),
bounds AS (
    SELECT
        MAX(custrecord_fds_trans_date)::DATE AS MAX_DT
    FROM STITCH.SNOWFLAKE_NS_INT.CUSTOMRECORD_FOOD_DISTRIBUTION_SUMMARY
),
supply AS (
    SELECT
        INITCAP(TRIM(REGEXP_REPLACE(cn.name, '\\s+County$', '', 1, 1, 'i'))) AS COUNTY,
        SUM(f.custrecord_fds_total_weight) AS LBS,
        COUNT(*) AS DIST_ROWS,
        COUNT(DISTINCT c.id) AS AGENCIES
    FROM STITCH.SNOWFLAKE_NS_INT.CUSTOMRECORD_FOOD_DISTRIBUTION_SUMMARY f
    JOIN STITCH.SNOWFLAKE_NS_INT.CUSTOMER c
        ON c.id = f.custrecord_fds_agency
    JOIN STITCH.SNOWFLAKE_NS_INT.CUSTOMLIST_FB_MHI_UNC_COUNTY cn
        ON cn.id = c.custentity_fb_mhi_unc_county
    WHERE
        f.custrecord_fds_trans_date::DATE BETWEEN ? AND ?
    GROUP BY
        1
),
county AS (
    SELECT
        COALESCE(d.COUNTY, s.COUNTY) AS COUNTY,
        d.DEMAND_YEAR, d.POPULATION, d.FI_PERSONS, d.FI_RATE,
        d.POVERTY, d.UNEMPLOYMENT, d.DISABILITY, d.HOMEOWNERSHIP, d.BLACK, d.HISPANIC, d.MED_INCOME,
        s.LBS, s.DIST_ROWS, s.AGENCIES,
        s.LBS / NULLIF(d.FI_PERSONS, 0) AS LBS_PER_FI
    FROM demand d
    FULL OUTER JOIN supply s
        ON s.COUNTY = d.COUNTY
)
SELECT
    SUM(AGENCIES) AS AGENCIES,
    SUM(LBS) / NULLIF(SUM(FI_PERSONS), 0) AS LBS_PER_FI
FROM county
"""
DATE_PARAMS["KPI_COUNTY_TOTALS"] = 1

QUERIES["FRESHNESS"] = r"""
WITH bounds AS (
    SELECT
        MAX(custrecord_fds_trans_date)::DATE AS MAX_DT
    FROM STITCH.SNOWFLAKE_NS_INT.CUSTOMRECORD_FOOD_DISTRIBUTION_SUMMARY
)
SELECT
    (SELECT MAX(year) FROM FTB.SILVER.CENSUS_TRACT WHERE food_bank = 'Feeding Tampa Bay') AS DEMAND_YEAR,
    DATEADD(month, -12, MAX_DT) AS SUPPLY_START,
    MAX_DT AS SUPPLY_END,
    DATEDIFF('day', MAX_DT, CURRENT_DATE) AS DAYS_SINCE_LAST,
    (SELECT MAX(year) FROM FTB.SILVER.CENSUS_TRACT WHERE food_bank = 'Feeding Tampa Bay')::VARCHAR AS DEMAND_YEAR_LABEL,
    TO_CHAR(MAX_DT, 'YYYY-MM-DD') AS SUPPLY_END_LABEL
FROM bounds
"""
DATE_PARAMS["FRESHNESS"] = 0

QUERIES["LATEST_DAY"] = r"""
WITH daily AS (
    SELECT
        custrecord_fds_trans_date::DATE AS TRANS_DATE,
        SUM(custrecord_fds_total_weight) AS LBS,
        COUNT(*) AS DIST_ROWS,
        COUNT(DISTINCT custrecord_fds_agency) AS AGENCIES
    FROM STITCH.SNOWFLAKE_NS_INT.CUSTOMRECORD_FOOD_DISTRIBUTION_SUMMARY
    GROUP BY
        1
),
latest AS (
    SELECT MAX(TRANS_DATE) AS D FROM daily
)
SELECT
    cur.LBS AS LBS,
    prv.LBS AS LBS_PREV,
    cur.DIST_ROWS AS DIST_ROWS,
    prv.DIST_ROWS AS ROWS_PREV,
    cur.AGENCIES AS AGENCIES,
    prv.AGENCIES AS AGENCIES_PREV,
    DAYNAME(l.D) || ' ' || TO_CHAR(l.D, 'YYYY-MM-DD') AS DAY_LABEL
FROM latest l
LEFT JOIN daily cur
    ON cur.TRANS_DATE = l.D
LEFT JOIN daily prv
    ON prv.TRANS_DATE = DATEADD(day, -7, l.D)
"""
DATE_PARAMS["LATEST_DAY"] = 0

QUERIES["DAILY_TREND"] = r"""
WITH daily AS (
    SELECT
        custrecord_fds_trans_date::DATE AS TRANS_DATE,
        SUM(custrecord_fds_total_weight) AS LBS,
        COUNT(*) AS DIST_ROWS,
        COUNT(DISTINCT custrecord_fds_agency) AS AGENCIES
    FROM STITCH.SNOWFLAKE_NS_INT.CUSTOMRECORD_FOOD_DISTRIBUTION_SUMMARY
    GROUP BY
        1
),
cal AS (
    SELECT
        d.TRANS_DATE,
        d.LBS,
        AVG(d.LBS) OVER (ORDER BY d.TRANS_DATE ROWS BETWEEN 6 PRECEDING AND CURRENT ROW) AS LBS_7D
    FROM daily d
),
filtered AS (
    SELECT
        *
    FROM cal
    WHERE
        TRANS_DATE BETWEEN ? AND ?
)
SELECT TRANS_DATE, 'Daily lbs' AS SERIES, LBS::FLOAT AS LBS FROM filtered
UNION ALL
SELECT TRANS_DATE, '7-day average', LBS_7D::FLOAT FROM filtered
ORDER BY
    TRANS_DATE
"""
DATE_PARAMS["DAILY_TREND"] = 1

QUERIES["WEEKDAY"] = r"""
WITH daily AS (
    SELECT
        custrecord_fds_trans_date::DATE AS TRANS_DATE,
        SUM(custrecord_fds_total_weight) AS LBS,
        COUNT(*) AS DIST_ROWS,
        COUNT(DISTINCT custrecord_fds_agency) AS AGENCIES
    FROM STITCH.SNOWFLAKE_NS_INT.CUSTOMRECORD_FOOD_DISTRIBUTION_SUMMARY
    GROUP BY
        1
)
SELECT
    DAYNAME(TRANS_DATE) AS DOW,
    DAYOFWEEKISO(TRANS_DATE) AS DOW_NUM,
    AVG(LBS) AS AVG_LBS,
    AVG(DIST_ROWS) AS AVG_ROWS
FROM daily
WHERE
    TRANS_DATE BETWEEN ? AND ?
GROUP BY
    1,
    2
ORDER BY
    DOW_NUM
"""
DATE_PARAMS["WEEKDAY"] = 1

QUERIES["COUNTY_WEEK"] = r"""
WITH base AS (
    SELECT
        f.custrecord_fds_trans_date::DATE AS TRANS_DATE,
        f.custrecord_fds_total_weight AS LBS,
        COALESCE(INITCAP(TRIM(REGEXP_REPLACE(cn.name, '\\s+County$', '', 1, 1, 'i'))), 'Unassigned') AS COUNTY
    FROM STITCH.SNOWFLAKE_NS_INT.CUSTOMRECORD_FOOD_DISTRIBUTION_SUMMARY f
    LEFT JOIN STITCH.SNOWFLAKE_NS_INT.CUSTOMER c
        ON c.id = f.custrecord_fds_agency
    LEFT JOIN STITCH.SNOWFLAKE_NS_INT.CUSTOMLIST_FB_MHI_UNC_COUNTY cn
        ON cn.id = c.custentity_fb_mhi_unc_county
)
SELECT
    TO_CHAR(DATE_TRUNC('week', TRANS_DATE), 'YYYY-MM-DD') AS WEEK,
    COUNTY,
    SUM(LBS) AS LBS
FROM base
WHERE
    TRANS_DATE BETWEEN ? AND ?
GROUP BY
    1,
    2
"""
DATE_PARAMS["COUNTY_WEEK"] = 1

QUERIES["MONTHLY_COVERAGE"] = r"""
SELECT
    DATE_TRUNC('month', custrecord_fds_trans_date)::DATE AS MONTH,
    COUNT(DISTINCT custrecord_fds_trans_date::DATE) AS DAYS,
    COUNT(*) AS DIST_ROWS,
    ROUND(SUM(custrecord_fds_total_weight)) AS LBS
FROM STITCH.SNOWFLAKE_NS_INT.CUSTOMRECORD_FOOD_DISTRIBUTION_SUMMARY
WHERE
    custrecord_fds_trans_date >= DATEADD(month, -11, (SELECT DATE_TRUNC('month', MAX(custrecord_fds_trans_date)) FROM STITCH.SNOWFLAKE_NS_INT.CUSTOMRECORD_FOOD_DISTRIBUTION_SUMMARY))
GROUP BY
    1
ORDER BY
    1
"""
DATE_PARAMS["MONTHLY_COVERAGE"] = 0
