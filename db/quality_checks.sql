-- =============================================================================
-- Lab 2 — Section 2.5 Overview & Data Quality Verification Queries
-- Topic: Malaria in Sub-Saharan Africa (48 World Bank SSF economies, 2000-2024)
-- =============================================================================

\echo '=== OVERVIEW 1: Rows, outliers and year range per indicator ==='
SELECT i.code,
       i.name,
       COUNT(*) AS rows,
       COUNT(*) FILTER (WHERE o.is_outlier) AS outliers,
       MIN(o.year) AS first_year,
       MAX(o.year) AS last_year
FROM observation o
JOIN indicator i USING (indicator_id)
GROUP BY i.code, i.name
ORDER BY i.code;

\echo '=== OVERVIEW 2: Malaria incidence vs ITN use & health spending for Nigeria (NGA) ==='
SELECT o.year,
       MAX(o.value) FILTER (WHERE i.code = 'MALARIA_EST_INCIDENCE') AS malaria_incidence,
       MAX(o.value) FILTER (WHERE i.code = 'SH.MLR.NETS.ZS') AS itn_use_wb_pct,
       MAX(o.value) FILTER (WHERE i.code = 'children-sleeping-under-treated-bednet') AS itn_use_owid_pct,
       MAX(o.value) FILTER (WHERE i.code = 'SH.XPD.CHEX.GD.ZS') AS health_spending_pct_gdp
FROM observation o
JOIN indicator i USING (indicator_id)
WHERE o.country_iso3 = 'NGA' AND o.sex = 'BTSX'
GROUP BY o.year
ORDER BY o.year;

\echo '=== OVERVIEW 3: Import history (import_log) ==='
SELECT import_id, source_name, indicator_code, rows_loaded, imported_at
FROM import_log
ORDER BY import_id DESC;

\echo '=== CHECK 1: Countries (SSF economies only, no aggregates) ==='
SELECT COUNT(*) AS countries,
       COUNT(DISTINCT region) AS regions,
       COUNT(DISTINCT subregion) AS subregions
FROM country;

\echo '=== CHECK 2: No duplicates on the natural key (expected: 0 rows) ==='
SELECT country_iso3, indicator_id, year, sex, COUNT(*)
FROM observation
GROUP BY country_iso3, indicator_id, year, sex
HAVING COUNT(*) > 1;

\echo '=== CHECK 3: Values inside plausible bounds per indicator ==='
SELECT i.code,
       i.unit,
       MIN(o.value) AS min_val,
       MAX(o.value) AS max_val,
       ROUND(AVG(o.value), 2) AS avg_val,
       COUNT(*) FILTER (WHERE o.is_outlier) AS flagged_outliers
FROM observation o
JOIN indicator i USING (indicator_id)
GROUP BY i.code, i.unit
ORDER BY i.code;

\echo '=== CHECK 4: Only known sex codes (expected subset of BTSX, MLE, FMLE) ==='
SELECT sex, COUNT(*)
FROM observation
GROUP BY sex
ORDER BY sex;

\echo '=== CHECK 5: No missing values and only years inside [2000, 2024] (expected: 0, 0) ==='
SELECT COUNT(*) FILTER (WHERE value IS NULL) AS null_values,
       COUNT(*) FILTER (WHERE year NOT BETWEEN 2000 AND 2024) AS out_of_window
FROM observation;

\echo '=== CHECK 6: Rows stored match rows reported by the last import ==='
SELECT l.indicator_code,
       l.rows_loaded,
       (SELECT COUNT(*)
        FROM observation o
        JOIN indicator i USING (indicator_id)
        WHERE i.code = l.indicator_code) AS rows_stored
FROM import_log l
WHERE l.imported_at = (
    SELECT MAX(x.imported_at)
    FROM import_log x
    WHERE x.indicator_code = l.indicator_code
)
ORDER BY l.indicator_code;

\echo '=== CHECK 7: Coverage gaps — SSF countries without any MALARIA_EST_INCIDENCE value ==='
SELECT c.iso3, c.name, c.subregion
FROM country c
WHERE NOT EXISTS (
    SELECT 1
    FROM observation o
    JOIN indicator i USING (indicator_id)
    WHERE o.country_iso3 = c.iso3
      AND i.code = 'MALARIA_EST_INCIDENCE'
)
ORDER BY c.name;

\echo '=== BONUS: Compare MALARIA_EST_INCIDENCE (WHO) vs SH.MLR.INCD.P3 (World Bank) missing row ==='
SELECT o.country_iso3, o.year, o.value AS who_value
FROM observation o
JOIN indicator i USING (indicator_id)
WHERE i.code = 'MALARIA_EST_INCIDENCE'
  AND NOT EXISTS (
      SELECT 1
      FROM observation o2
      JOIN indicator i2 USING (indicator_id)
      WHERE i2.code = 'SH.MLR.INCD.P3'
        AND o2.country_iso3 = o.country_iso3
        AND o2.year = o.year
  )
ORDER BY o.country_iso3, o.year;

\echo '=== BONUS: Top outlier examples per flagged indicator ==='
SELECT i.code,
       COUNT(DISTINCT o.country_iso3) AS countries_flagged,
       STRING_AGG(DISTINCT o.country_iso3, ', ' ORDER BY o.country_iso3) AS sample_iso3
FROM observation o
JOIN indicator i USING (indicator_id)
WHERE o.is_outlier = TRUE
GROUP BY i.code
ORDER BY i.code;

\echo '=== TASK 2.4 CROSS-CHECK: Nigeria (NGA) 2018 across all 3 sources ==='
SELECT s.name AS source,
       i.code,
       o.year,
       o.value,
       o.value_low,
       o.value_high,
       i.unit
FROM observation o
JOIN indicator i USING (indicator_id)
JOIN source s USING (source_id)
WHERE o.country_iso3 = 'NGA'
  AND o.year = 2018
  AND i.code IN (
      'MALARIA_EST_INCIDENCE',
      'SH.MLR.NETS.ZS',
      'SH.XPD.CHEX.GD.ZS',
      'children-sleeping-under-treated-bednet'
  )
ORDER BY s.name, i.code;
