# Lab 2 — Results and Data Quality Verification

**Project Topic:** Malaria in Sub-Saharan Africa: Incidence Trends, Intervention Coverage, and Socio-Economic Determinants  
**Database:** PostgreSQL 18.6 (`global_health`), 48 World Bank Sub-Saharan Africa (`SSF`) economies, study window `2000–2024`  
**Verification date:** 2026-12-02

---

## 1. Task 2.2 — IQR Outlier Flagging (`is_outlier`)

An `is_outlier` boolean column (`NOT NULL DEFAULT FALSE`) was added to the `observation` table via Alembic migration `67a712c33a8f_add_is_outlier_to_observation.py` (following baseline revision `7a722780dd77_baseline_lab_1_schema.py`).

Inside `etl/clean.py`, after filtering to the 48 SSF countries, converting types, enforcing indicator bounds, and deduplicating, `_flag_iqr_outliers()` computes per-indicator `Q1`, `Q3`, and `IQR = Q3 - Q1` and flags rows outside `[Q1 - 1.5 × IQR, Q3 + 1.5 × IQR]` **without dropping them**.

| Indicator Code | Source | Rows Stored | Q1 | Q3 | IQR | Upper Fence (`Q3 + 1.5·IQR`) | Flagged Outliers | Countries Flagged |
|---|---|---:|---:|---:|---:|---:|---:|---|
| `MALARIA_EST_INCIDENCE` | WHO GHO | 1,126 | 65.49 | 348.75 | 283.26 | 773.64 | **0** | — |
| `MALARIA_EST_DEATHS` | WHO GHO | 1,126 | 754.75 | 14,173.25 | 13,418.50 | 34,301.00 | **77** | `BFA, CIV, COD, MOZ, NER, NGA, TZA, UGA` |
| `MALARIA_EST_CASES` | WHO GHO | 1,126 | 367,211.75 | 6,098,150.75 | 5,730,939.00 | 14,694,559.25 | **50** | `COD, NGA` |
| `SH.MLR.NETS.ZS` | World Bank | 234 | 10.73 | 54.40 | 43.68 | 119.91 | **0** | — |
| `SH.MLR.TRET.ZS` | World Bank | 215 | 19.40 | 51.15 | 31.75 | 98.78 | **0** | — |
| `SH.XPD.CHEX.GD.ZS` | World Bank | 1,112 | 3.61 | 6.10 | 2.49 | 9.83 | **52** | `BDI, CAF, GMB, GNB, LBR, LSO, NAM, SLE, SSD, STP, ZWE` |
| `NY.GDP.PCAP.CD` | World Bank | 1,170 | 533.30 | 2,060.93 | 1,527.63 | 4,352.37 | **153** | `AGO, BWA, CPV, GAB, GNQ, MUS, NAM, SYC, ZAF` |
| `SP.DYN.IMRT.IN` | World Bank | 1,200 | 39.63 | 70.60 | 30.98 | 117.06 | **15** | `CAF, LBR, MWI, SLE, SOM, SSD` |
| `SH.MLR.INCD.P3` | World Bank | 1,125 | 65.50 | 348.76 | 283.26 | 773.65 | **0** | — |
| `children-sleeping-under-treated-bednet` | OWID | 234 | 10.73 | 54.40 | 43.68 | 119.91 | **0** | — |
| **Total** | **3 sources** | **8,668** | | | | | **347** | |

### Epidemiological Interpretation of Flagged Outliers
Flagging rather than dropping these rows is essential in global health analytics because every flagged group represents a **real structural phenomenon**, not measurement error:
* **`MALARIA_EST_CASES` (50 rows) & `MALARIA_EST_DEATHS` (77 rows):** Driven by the highest-population, high-burden endemic nations — chiefly **Nigeria (`NGA`)** and the **Democratic Republic of the Congo (`COD`)**, which together account for over 40% of global malaria burden.
* **`NY.GDP.PCAP.CD` (153 rows):** Right-skewed income distribution in SSA; small island and resource-rich upper-middle/high-income economies (**Seychelles, Mauritius, Botswana, Gabon, Equatorial Guinea, South Africa**) sit well above the regional IQR upper fence ($4,352).
* **`SH.XPD.CHEX.GD.ZS` (52 rows):** Includes crisis-driven spikes in health expenditure as % of GDP (e.g., **Sierra Leone** and **Liberia** during the 2014–2016 West African Ebola outbreak, plus high donor/public health spenders such as **Lesotho** and **Namibia**).
* **`SP.DYN.IMRT.IN` (15 rows):** Early-2000s conflict/post-conflict infant mortality peaks (>117 per 1,000 live births) in **Sierra Leone, Liberia, Somalia, South Sudan, Central African Republic**, and **Malawi**.

---

## 2. Task 2.3 — Idempotent Double-Import Verification

All three import scripts were executed twice in sequence:
```bash
python -m etl.import_worldbank
python -m etl.import_who
python -m etl.import_owid
```

### Overview Query — Row Counts After Run 1 vs Run 2 (Unchanged)
```sql
SELECT i.code, i.name, COUNT(*) AS rows,
       COUNT(*) FILTER (WHERE o.is_outlier) AS outliers,
       MIN(o.year) AS first_year, MAX(o.year) AS last_year
FROM observation o JOIN indicator i USING (indicator_id)
GROUP BY i.code, i.name ORDER BY i.code;
```

| Indicator Code | Rows (Run 1) | Rows (Run 2) | Outliers | First Year | Last Year |
|---|---:|---:|---:|---:|---:|
| `children-sleeping-under-treated-bednet` | 234 | 234 | 0 | 2000 | 2021 |
| `MALARIA_EST_CASES` | 1,126 | 1,126 | 50 | 2000 | 2024 |
| `MALARIA_EST_DEATHS` | 1,126 | 1,126 | 77 | 2000 | 2024 |
| `MALARIA_EST_INCIDENCE` | 1,126 | 1,126 | 0 | 2000 | 2024 |
| `NY.GDP.PCAP.CD` | 1,170 | 1,170 | 153 | 2000 | 2024 |
| `SH.MLR.INCD.P3` | 1,125 | 1,125 | 0 | 2000 | 2024 |
| `SH.MLR.NETS.ZS` | 234 | 234 | 0 | 2000 | 2021 |
| `SH.MLR.TRET.ZS` | 215 | 215 | 0 | 2000 | 2021 |
| `SH.XPD.CHEX.GD.ZS` | 1,112 | 1,112 | 52 | 2000 | 2023 |
| `SP.DYN.IMRT.IN` | 1,200 | 1,200 | 15 | 2000 | 2024 |
| **Total** | **8,668** | **8,668** | **347** | | |

### Duplicate Check (Query 2)
```sql
SELECT country_iso3, indicator_id, year, sex, COUNT(*)
FROM observation
GROUP BY country_iso3, indicator_id, year, sex
HAVING COUNT(*) > 1;
```
**Result:** `(0 rows)` — zero duplicates created on re-import.

### Audit Trail (`import_log`) After Both Runs (20 Rows)
```sql
SELECT import_id, source_name, indicator_code, rows_loaded, imported_at
FROM import_log ORDER BY import_id DESC;
```

| `import_id` | `source_name` | `indicator_code` | `rows_loaded` | `imported_at` | Run |
|---:|---|---|---:|---|---|
| 20 | Our World in Data | `children-sleeping-under-treated-bednet` | 234 | `2026-12-02 19:46:51+02` | Run 2 |
| 19 | WHO GHO | `MALARIA_EST_CASES` | 1,126 | `2026-12-02 19:46:50+02` | Run 2 |
| 18 | WHO GHO | `MALARIA_EST_DEATHS` | 1,126 | `2026-12-02 19:46:50+02` | Run 2 |
| 17 | WHO GHO | `MALARIA_EST_INCIDENCE` | 1,126 | `2026-12-02 19:46:50+02` | Run 2 |
| 16 | World Bank | `SH.MLR.INCD.P3` | 1,125 | `2026-12-02 19:46:49+02` | Run 2 |
| 15 | World Bank | `SP.DYN.IMRT.IN` | 1,200 | `2026-12-02 19:46:49+02` | Run 2 |
| 14 | World Bank | `NY.GDP.PCAP.CD` | 1,170 | `2026-12-02 19:46:49+02` | Run 2 |
| 13 | World Bank | `SH.XPD.CHEX.GD.ZS` | 1,112 | `2026-12-02 19:46:49+02` | Run 2 |
| 12 | World Bank | `SH.MLR.TRET.ZS` | 215 | `2026-12-02 19:46:49+02` | Run 2 |
| 11 | World Bank | `SH.MLR.NETS.ZS` | 234 | `2026-12-02 19:46:49+02` | Run 2 |
| 10 | Our World in Data | `children-sleeping-under-treated-bednet` | 234 | `2026-12-02 19:44:59+02` | Run 1 |
| 9 | WHO GHO | `MALARIA_EST_CASES` | 1,126 | `2026-12-02 19:44:58+02` | Run 1 |
| 8 | WHO GHO | `MALARIA_EST_DEATHS` | 1,126 | `2026-12-02 19:44:58+02` | Run 1 |
| 7 | WHO GHO | `MALARIA_EST_INCIDENCE` | 1,126 | `2026-12-02 19:44:58+02` | Run 1 |
| 6 | World Bank | `SH.MLR.INCD.P3` | 1,125 | `2026-12-02 19:44:57+02` | Run 1 |
| 5 | World Bank | `SP.DYN.IMRT.IN` | 1,200 | `2026-12-02 19:44:57+02` | Run 1 |
| 4 | World Bank | `NY.GDP.PCAP.CD` | 1,170 | `2026-12-02 19:44:57+02` | Run 1 |
| 3 | World Bank | `SH.XPD.CHEX.GD.ZS` | 1,112 | `2026-12-02 19:44:57+02` | Run 1 |
| 2 | World Bank | `SH.MLR.TRET.ZS` | 215 | `2026-12-02 19:44:57+02` | Run 1 |
| 1 | World Bank | `SH.MLR.NETS.ZS` | 234 | `2026-12-02 19:44:57+02` | Run 1 |

Every run is logged in `import_log` while `ON CONFLICT ON CONSTRAINT uq_observation DO UPDATE` updates existing rows in place without altering the total count (`8,668`).

---

## 3. Task 2.4 — Seven Data Quality Checks (SQL + Explanations)

All seven queries are saved in `db/quality_checks.sql` and executed directly against PostgreSQL.

### Check 1 — Country Table (No Aggregates)
```sql
SELECT COUNT(*) AS countries, COUNT(DISTINCT region) AS regions, COUNT(DISTINCT subregion) AS subregions
FROM country;
```
**Output:** `countries = 48 | regions = 1 | subregions = 4`  
**Explanation:** Passed. All World Bank aggregate rows (`region.id = 'NA'`, e.g., `"World"`, `"Sub-Saharan Africa"`) were excluded. Because this platform is explicitly scoped to Sub-Saharan Africa (`region.id = 'SSF'`), there are exactly 48 economies under 1 World Bank region (`Sub-Saharan Africa`) partitioned into 4 UN geoscheme subregions (`East Africa`: 18, `West Africa`: 16, `Central Africa`: 9, `Southern Africa`: 5), with zero missing subregions.

### Check 2 — Zero Duplicates on Natural Key
```sql
SELECT country_iso3, indicator_id, year, sex, COUNT(*)
FROM observation
GROUP BY country_iso3, indicator_id, year, sex
HAVING COUNT(*) > 1;
```
**Output:** `(0 rows)`  
**Explanation:** Passed. Both `etl/clean.py` deduplication and PostgreSQL's `uq_observation` unique constraint prevent duplicate observations.

### Check 3 — Values Inside Plausible Bounds per Indicator
```sql
SELECT i.code, i.unit, MIN(o.value) AS min_val, MAX(o.value) AS max_val,
       ROUND(AVG(o.value), 2) AS avg_val
FROM observation o JOIN indicator i USING (indicator_id)
GROUP BY i.code, i.unit ORDER BY i.code;
```

| Indicator Code | Unit | Min | Max | Mean |
|---|---|---:|---:|---:|
| `children-sleeping-under-treated-bednet` | % of under-5 population | `0.0000` | `95.5000` | `34.76` |
| `MALARIA_EST_CASES` | number of cases per year | `0.0000` | `68,466,353.0000` | `4,996,335.77` |
| `MALARIA_EST_DEATHS` | number of deaths per year | `0.0000` | `238,098.0000` | `14,366.98` |
| `MALARIA_EST_INCIDENCE` | cases per 1,000 population at risk per year | `0.0000` | `711.4383` | `219.72` |
| `NY.GDP.PCAP.CD` | current US$ | `109.5938` | `19,141.5119` | `2,100.04` |
| `SH.MLR.INCD.P3` | cases per 1,000 population at risk per year | `0.0000` | `711.4400` | `219.91` |
| `SH.MLR.NETS.ZS` | % of under-5 population | `0.0000` | `95.5000` | `34.76` |
| `SH.MLR.TRET.ZS` | % of children under 5 with fever | `0.5000` | `76.9000` | `34.17` |
| `SH.XPD.CHEX.GD.ZS` | % of GDP | `1.2226` | `22.1132` | `5.09` |
| `SP.DYN.IMRT.IN` | per 1,000 live births | `9.2000` | `239.9000` | `56.30` |

**Explanation:** Passed. Every indicator sits strictly inside its domain bounds (percentages in `[0, 100]`, strictly positive GDP/health expenditure/infant mortality, and incidence rates within `[0, 711.44]`). Notably, World Bank `SH.MLR.NETS.ZS` and OWID `children-sleeping-under-treated-bednet` have identical min, max, and mean (`0.00 / 95.50 / 34.76`), validating cross-source consistency.

### Check 4 — Only Known Sex Codes
```sql
SELECT sex, COUNT(*) FROM observation GROUP BY sex ORDER BY sex;
```
**Output:** `BTSX | 8668`  
**Explanation:** Passed. Only the standardized `Sex.BOTH` (`BTSX`) code appears; none of the 10 malaria/socioeconomic indicators are disaggregated by sex in the source APIs, and `etl/clean.py` mapped missing sex dimensions to `BTSX` using `app.models.Sex`.

### Check 5 — No Null Values and All Years Inside `[2000, 2024]`
```sql
SELECT COUNT(*) FILTER (WHERE value IS NULL) AS null_values,
       COUNT(*) FILTER (WHERE year NOT BETWEEN 2000 AND 2024) AS out_of_window
FROM observation;
```
**Output:** `null_values = 0 | out_of_window = 0`  
**Explanation:** Passed. All missing API values (e.g., un-surveyed ITN years) and out-of-window rows (3 pre-2000 OWID rows) were filtered out during cleaning; zero missing values were converted to `0`.

### Check 6 — Stored Rows Match Last `import_log` Entry
```sql
SELECT l.indicator_code, l.rows_loaded,
       (SELECT COUNT(*) FROM observation o JOIN indicator i USING (indicator_id)
        WHERE i.code = l.indicator_code) AS rows_stored
FROM import_log l
WHERE l.imported_at = (SELECT MAX(imported_at) FROM import_log x WHERE x.indicator_code = l.indicator_code)
ORDER BY l.indicator_code;
```
**Output:** Exact 1-to-1 match for all 10 indicators (`234/234`, `1126/1126`, `1126/1126`, `1126/1126`, `1170/1170`, `1125/1125`, `234/234`, `215/215`, `1112/1112`, `1200/1200`).  
**Explanation:** Passed. Every indicator's stored row count equals `rows_loaded` from its latest import.  
*(Bonus cross-source observation: WHO `MALARIA_EST_INCIDENCE` has 1,126 rows while World Bank `SH.MLR.INCD.P3` has 1,125 rows — querying the difference shows the single extra row is Mauritius `MUS` in `2021` with `who_value = 0.0000`, reflecting Mauritius's malaria-free status.)*

### Check 7 — Coverage Gaps (`MALARIA_EST_INCIDENCE`)
```sql
SELECT c.iso3, c.name, c.subregion
FROM country c
WHERE NOT EXISTS (
    SELECT 1 FROM observation o JOIN indicator i USING (indicator_id)
    WHERE o.country_iso3 = c.iso3 AND i.code = 'MALARIA_EST_INCIDENCE'
)
ORDER BY c.name;
```
**Output:**
| `iso3` | `name` | `subregion` |
|---|---|---|
| `LSO` | Lesotho | Southern Africa |
| `SYC` | Seychelles | East Africa |

**Explanation:** Passed with meaningful epidemiological context. Only **2 of 48** SSF countries lack WHO malaria incidence estimates — **Lesotho** (high-altitude mountain kingdom with no endemic malaria transmission) and **Seychelles** (malaria-free island nation). Their absence is an expected domain coverage gap rather than an ETL failure.

---

## 4. Task 2.4 — Three-Source Comparison Against Live Source Websites/APIs

**Selected country & year:** **Nigeria (`NGA`), 2018** (chosen because Nigeria is the highest-burden malaria country globally and conducted the 2018 DHS survey, providing simultaneous observations across all three sources).

| Source | Indicator Code | Stored DB Value (`global_health`) | Live Source Value (Website / API) | Match? | Source Reference |
|---|---|---:|---:|---|---|
| **WHO GHO** | `MALARIA_EST_INCIDENCE` | `291.0735` *(95% UI: `228.9834–367.0693`)* | `291.073537` *(95% UI: `228.9833585–367.0693166`)* | **Exact** *(rounded to `NUMERIC(18,4)`)* | `https://ghoapi.azureedge.net/api/MALARIA_EST_INCIDENCE?$filter=SpatialDim eq 'NGA' and TimeDim eq 2018` |
| **World Bank** | `SH.XPD.CHEX.GD.ZS` | `3.0907` % of GDP | `3.09069347` % of GDP | **Exact** *(rounded to `NUMERIC(18,4)`)* | `https://data.worldbank.org/indicator/SH.XPD.CHEX.GD.ZS?locations=NG` |
| **Our World in Data** | `children-sleeping-under-treated-bednet` | `52.2000` % under-5 | `52.2` % under-5 *(also matches World Bank `SH.MLR.NETS.ZS = 52.2`)* | **Exact** | `https://ourworldindata.org/grapher/children-sleeping-under-treated-bednet?country=~NGA` |

**Conclusion:** All three stored values match the live upstream sources to the full 4-decimal precision of `observation.value` (`NUMERIC(18, 4)`), and the OWID ITN estimate (`52.2%`) cross-checks identically against World Bank `SH.MLR.NETS.ZS` (`52.2%`).
