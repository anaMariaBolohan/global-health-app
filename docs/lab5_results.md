# Lab 5 Results — Statistical Analysis, Visualization & Classification

**Project:** Malaria in Sub-Saharan Africa (`2000–2024`, 48 World Bank `SSF` economies)  
**Pages added:** `/analysis` (three server-computed statistical analyses with Plotly) and `/classification` (leak-free malaria incidence reduction classification with Dummy, KNN, and SVM)  
**REST APIs added:**
- `GET /api/analysis/group-comparison`
- `GET /api/analysis/trends`
- `GET /api/analysis/relationship`
- `GET /api/ml/algorithms`
- `POST /api/ml/classification/evaluations`

---

## 1. Analysis Plan (Task 5.1)

Because all 48 countries in our database belong to `region = "Sub-Saharan Africa"`, our statistical analyses compare **UN geoscheme subregions** (`West Africa`, `East Africa`, `Central Africa`, `Southern Africa`) and **World Bank income groups** rather than continents.

### 1.1 Comparing country groups (`/api/analysis/group-comparison`)
* **Question:** Does modeled malaria incidence (`MALARIA_EST_INCIDENCE`, cases per 1,000 population at risk, averaged over `2015–2019`) differ systematically across Sub-Saharan African subregions and income groups?
* **Unit of analysis:** One country average over `2015–2019` (sex = `BTSX`), so countries with 5 annual points are not double-counted as independent observations.
* **Statistical test:** Non-parametric rank tests — **Kruskal-Wallis H** across 3+ groups and **Mann-Whitney U** for 2-group comparisons — because country malaria incidence is strongly right-skewed (near zero in Southern Africa, >300 per 1,000 in West/Central Africa).
* **Visualization:** Box-and-whisker plot overlaid with every individual country dot (`boxpoints="all"`) showing country ISO3/name on hover.

### 1.2 Country trends over time (`/api/analysis/trends`)
* **Question:** How rapidly did estimated malaria incidence change per year across major endemic countries (`NGA`, `GHA`, `KEN`, `COD`, `UGA`, `RWA`) from `2000` to `2024`?
* **Method:** Per-country ordinary least squares (`value ~ year`) fit with `statsmodels.api.OLS`, reporting slope (cases per 1,000 per year) and exact 95% confidence interval (`model.conf_int()`). Countries with `< 3` yearly points (e.g., malaria-free Lesotho `LSO`) are skipped explicitly and returned in `skipped`.
* **Visualization:** Observed yearly scatter traces paired with fitted OLS straight lines in matching country colors.

### 1.3 Relationship between two indicators (`/api/analysis/relationship`)
* **Question:** How strongly are national health financing (`SH.XPD.CHEX.GD.ZS`), infant mortality (`SP.DYN.IMRT.IN`), and economic development (`NY.GDP.PCAP.CD`) associated with malaria incidence (`MALARIA_EST_INCIDENCE`) across Sub-Saharan Africa in `2015–2019` — and does adjusting for `log10(GDP per capita)` change the slope?
* **Method:** Pearson *r* + p-value, Spearman *ρ* + p-value, uncontrolled OLS (`y ~ x`), and optional controlled OLS (`y ~ x + control`). Skewed monetary indicator `NY.GDP.PCAP.CD` is automatically `log10`-transformed (`LOG10_INDICATORS`) so a +1 unit change corresponds to a tenfold increase in GDP per capita.
* **Visualization:** Scatter plot colored by subregion with the fitted OLS line overlaid.

### 1.4 Supervised classification task (`/api/ml/classification/evaluations`)
* **Question:** Can baseline (`2000–2004`) socio-economic and health-system indicators predict which Sub-Saharan African countries achieved a substantial reduction in malaria incidence (`>= 50` fewer cases per 1,000 at risk) between `2000–2004` and `2015–2019`?
* **Unit of analysis:** One row per endemic country with valid `MALARIA_EST_INCIDENCE` in both `2000–2004` and `2015–2019` (`n = 45`; `LSO`, `MUS`, and `SYC` have no modeled endemic incidence).
* **Binary target (`y`):** `1` if `mean(2000–2004) - mean(2015–2019) >= 50.0`, else `0` (`28` positives, `17` negatives).
* **Leakage prevention:**
  1. **Temporal isolation:** Features (`SH.XPD.CHEX.GD.ZS`, `SP.DYN.IMRT.IN`, `log10(NY.GDP.PCAP.CD)`) are averaged strictly over the **baseline `2000–2004`** window — zero data from `2005–2024` ever enters `X`.
  2. **Target exclusion:** `MALARIA_EST_INCIDENCE` is explicitly rejected if passed in `feature_codes` (HTTP 422).
  3. **In-fold preprocessing:** `SimpleImputer` and `StandardScaler` live inside a `scikit-learn` `Pipeline` fit strictly inside each training fold (never on the full dataset).
  4. **In-fold hyperparameter tuning:** Nested CV (`LeaveOneOut` outer loop + `StratifiedKFold` inner `GridSearchCV`) keeps model selection separate from out-of-sample evaluation.
* **Baseline:** `DummyClassifier(strategy="most_frequent")` — any real model (`KNN`, `SVM`) must be judged against this majority-class benchmark.

---

## 2. Real-Data Statistical Results (Task 5.5)

All numbers below were produced directly by calling the live FastAPI endpoints against the local PostgreSQL `global_health` database (`8,668` observations).

### 2.1 Group comparison (`MALARIA_EST_INCIDENCE`, `2015–2019`)

#### A. Across all 4 UN subregions (Kruskal-Wallis H = `11.98`, p = `0.007`)

| Subregion | Countries (n) | Mean (cases / 1,000) | Median (cases / 1,000) |
| --- | ---: | ---: | ---: |
| West Africa | 16 | 249.85 | 309.70 |
| Central Africa | 9 | 235.84 | 231.59 |
| East Africa | 16 | 172.22 | 102.03 |
| Southern Africa | 4 | 5.72 | 1.41 |

* **Pairwise check (`West Africa` vs. `Southern Africa`):** Mann-Whitney U = `60.00`, p = `0.005`.
* **By World Bank income group (`2015–2019`):** Low income (`n = 21`, median `274.91`), Lower middle income (`n = 19`, median `211.02`), Upper middle income (`n = 5`, median `1.63`) — Kruskal-Wallis H = `7.07`, p = `0.029`.
* **Interpretation & limits:** Subregional burden differences are large and statistically detectable (p = `0.007`), reflecting ecological climate zones across equatorial West/Central Africa versus arid/temperate Southern Africa (`n = 4` because malaria-free Lesotho has no incidence rows). Small group sizes in Southern Africa (`n = 4`) and Upper middle income (`n = 5`) make non-parametric medians much more reliable than means.

### 2.2 Country trends over time (`MALARIA_EST_INCIDENCE`, `2000–2024`)

| Country | Years (n) | OLS Slope (cases / 1,000 / yr) | 95% CI | Direction |
| --- | ---: | ---: | --- | --- |
| Uganda (`UGA`) | 25 | -11.65 | [-13.12, -10.17] | Strong sustained decline |
| Ghana (`GHA`) | 25 | -9.01 | [-10.92, -7.10] | Strong sustained decline |
| DR Congo (`COD`) | 25 | -7.62 | [-9.52, -5.72] | Sustained decline |
| Kenya (`KEN`) | 25 | -6.08 | [-8.16, -4.00] | Sustained decline |
| Nigeria (`NGA`) | 25 | -5.77 | [-7.16, -4.38] | Sustained decline |
| Rwanda (`RWA`) | 25 | +4.69 | [-4.31, +13.70] | Uncertain (CI crosses 0) |
| Lesotho (`LSO`) | 0 | — | — | Skipped (`< 3` years; malaria-free) |

* **Interpretation & limits:** Five of six high-burden endemic countries show clear downward linear slopes whose 95% confidence intervals lie strictly below zero (between `-5.8` and `-11.6` fewer cases per 1,000 per year). Rwanda's wide CI (`[-4.31, +13.70]`) illustrates a critical limitation of straight-line OLS trends: Rwanda experienced a major malaria resurgence in the mid-2010s followed by a rapid decline, which a single straight line cannot capture.

### 2.3 Relationships between indicators (`2015–2019`, `n = 44`)

| X Indicator | Y Indicator | Control | Pearson r (p) | Spearman ρ (p) | Uncontrolled Slope [95% CI] | Controlled Slope [95% CI] |
| --- | --- | --- | --- | --- | --- | --- |
| Current health expenditure (% GDP) | Malaria incidence | `log10(GDP)` | `0.034` (`0.827`) | `0.029` (`0.852`) | `+2.01` `[-16.41, +20.43]` | `-1.21` `[-18.06, +15.64]` |
| Infant mortality rate (`SP.DYN.IMRT.IN`) | Malaria incidence | `log10(GDP)` | `0.395` (`0.008`) | `0.468` (`0.001`) | `+2.71` `[+0.75, +4.67]` | `+1.96` `[+0.02, +3.90]` |
| `log10(GDP per capita)` | Malaria incidence | *(none)* | `-0.444` (`0.003`) | `-0.469` (`0.001`) | `-169.43` `[-276.00, -62.87]` | — |

* **Interpretation & limits:**
  * Health expenditure as `% of GDP` shows **no cross-country association** with malaria incidence (`r = 0.034`, `p = 0.827`), likely because low-GDP countries receiving heavy external health aid can display high health-spending-to-GDP ratios despite high transmission.
  * By contrast, **`log10(GDP per capita)`** has a moderate negative relationship (`r = -0.444`, `ρ = -0.469`, `p = 0.001`): a tenfold higher GDP per capita corresponds to `~169` fewer malaria cases per 1,000 at risk (`[-276, -63]`).
  * **Infant mortality** correlates positively with malaria incidence (`+2.71` cases/1,000 per infant death/1,000 live births), and controlling for `log10(GDP per capita)` shrinks the slope by **28%** to `+1.96` (`[+0.02, +3.90]`), demonstrating partial confounding by national income. As an ecological cross-country analysis (`n = 44`), these associations describe country patterns and cannot establish individual-level causality.

---

## 3. Real-Data Classification Experiments (Task 5.5)

All runs below predict `MALARIA_EST_INCIDENCE` drop `>= 50.0` (`2000–2004` to `2015–2019`, `n = 45`, `28` positives / `17` negatives) from strictly baseline `2000–2004` features (`SH.XPD.CHEX.GD.ZS`, `SP.DYN.IMRT.IN`, `log10(NY.GDP.PCAP.CD)`), `imputer = median`.

| Run | Algorithm | Validation | Scale | Params / Best | TP | FN | FP | TN | Sens. | Spec. | Prec. | NPV | Acc. | Time |
| --- | --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| #1 | **Dummy (baseline)** | LOO | yes | majority class | 28 | 0 | 17 | 0 | 1.000 | 0.000 | 0.622 | N/A | **0.622** | 73 ms |
| #2 | KNN | LOO | yes | `k=3` | 19 | 9 | 11 | 6 | 0.679 | 0.353 | 0.633 | 0.400 | 0.556 | 95 ms |
| #3 | KNN | LOO | yes | `k=5` | 18 | 10 | 12 | 5 | 0.643 | 0.294 | 0.600 | 0.333 | 0.511 | 91 ms |
| #4 | KNN | LOO | yes | `k=7` | 19 | 9 | 14 | 3 | 0.679 | 0.176 | 0.576 | 0.250 | 0.489 | 94 ms |
| #5 | KNN | LOO | **no** | `k=5` | 21 | 7 | 12 | 5 | 0.750 | 0.294 | 0.636 | 0.417 | 0.578 | 78 ms |
| #6 | SVM | LOO | yes | `C=1.0, rbf` | 24 | 4 | 15 | 2 | 0.857 | 0.118 | 0.615 | 0.333 | 0.578 | 84 ms |
| #7 | SVM | LOO | yes | `C=1.0, linear` | 24 | 4 | 14 | 3 | 0.857 | 0.176 | 0.632 | 0.429 | **0.600** | 84 ms |
| #8 | SVM | LOO | yes | `C=10.0, rbf` | 20 | 8 | 13 | 4 | 0.714 | 0.235 | 0.606 | 0.333 | 0.533 | 85 ms |
| #9 | KNN | **Nested CV** | yes | best `k=11` | 19 | 9 | 13 | 4 | 0.679 | 0.235 | 0.594 | 0.308 | 0.511 | 2103 ms |
| #10 | SVM | **Nested CV** | yes | best `C=100.0` | 19 | 9 | 11 | 6 | 0.679 | 0.353 | 0.633 | 0.400 | 0.556 | 1537 ms |
| #11 | KNN | **Hold-out (25%)** | yes | `k=5`, `seed=42` | 6 | 1 | 3 | 2 | 0.857 | 0.400 | 0.667 | 0.667 | 0.667 | 20 ms |
| #12 | SVM | **Hold-out (25%)** | yes | `C=1.0, rbf` | 6 | 1 | 5 | 0 | 0.857 | 0.000 | 0.545 | 0.000 | 0.500 | 16 ms |

### Controlled Single-Setting Comparisons & Critical Reflection

1. **Majority-class baseline check (Run #1 vs. Runs #2–#10):**
   * Because 28 of 45 endemic countries (`62.2%`) achieved a `>= 50` case reduction, the Dummy baseline gets `Accuracy = 0.622` (`Sensitivity = 1.000`, `Specificity = 0.000`, `NPV = N/A`) without using any features.
   * Under unbiased Leave-One-Out CV (`n = 45`) and Nested CV, **neither KNN (`0.489–0.578`) nor SVM (`0.533–0.600`) beats the Dummy baseline on overall accuracy**, though both recover non-zero specificity (`0.118–0.353`) that Dummy completely misses (`0.000`).
   * **Epidemiological explanation:** Baseline (`2000–2004`) macro-economic indicators alone are insufficient to predict 15-year malaria reductions because: (a) major progress depended heavily on **post-2004 donor-funded interventions** (mass ITN bed-net campaigns, ACT antimalarials, IRS) that occurred *after* the baseline window, and (b) low-endemicity countries such as Botswana (`BWA`), Cabo Verde (`CPV`), and Eritrea (`ERI`) started below 50 cases/1,000, making a 50-case absolute drop mathematically impossible regardless of wealth or health spending.
2. **Effect of `k` in KNN (`scale = True`, LOO: Runs #2, #3, #4):**
   * Increasing `k` from `3` → `5` → `7` monotonically lowers accuracy (`0.556` → `0.511` → `0.489`) and specificity (`0.353` → `0.294` → `0.176`), showing that larger neighborhoods smooth away local minority-class pockets when `n = 45`.
3. **Effect of feature scaling (`KNN k=5`, LOO: Run #3 vs. Run #5):**
   * Without `StandardScaler`, infant mortality (`~10–140`) dominates Euclidean distance over health expenditure (`~2–10`) and `log10(GDP)` (`~2.0–4.0`), changing sensitivity from `0.643` to `0.750` and accuracy from `0.511` to `0.578`. This shows that scaling materially alters distance-based classifiers whenever features sit on different numeric scales.
4. **Effect of kernel & `C` in SVM (LOO: Runs #6, #7, #8):**
   * Switching from `rbf` (`Acc = 0.578`, `Spec = 0.118`) to `linear` (`Acc = 0.600`, `Spec = 0.176`) at `C = 1.0` slightly improves generalization on `n = 45` by avoiding non-linear overfitting; raising `C` from `1.0` to `10.0` on RBF reduces accuracy (`0.578` → `0.533`) as tighter margins overfit noisy countries.
5. **Hold-out split variance vs. LOO & Nested CV (Run #11 vs. Run #3 & Run #9):**
   * A single 25% hold-out split (`n = 12` test countries, `seed = 42`) yields an optimistic `Accuracy = 0.667` for `KNN k=5`, whereas Leave-One-Out (`n = 45`) drops to `0.511` and Nested CV confirms `0.511`. With only 45 countries, a single hold-out split has wide sampling variance (~±14 percentage points), demonstrating why LOO and Nested CV are essential for honest reporting.

---

## 4. Automated Test Suite Verification

All 104 automated tests pass cleanly (including AST architecture checks covering `app/domain.py`, `app/repositories/`, `app/services/`, and `app/ml/`):

```text
.venv/bin/python -m pytest -q
104 passed in 4.47s
```

---

## 5. Browser Screenshots (Captured From Local App)

*(Start the server with `uvicorn app.main:app --reload` and capture screenshots of the live interactive pages into `docs/img/` before pushing to GitHub.)*

* **Analysis page — Group comparison & trends:** `docs/img/lab5_analysis_groups_trends.png`
* **Analysis page — Relationship scatter & controlled OLS:** `docs/img/lab5_analysis_relationship.png`
* **Classification page — Latest run & confusion matrix:** `docs/img/lab5_classification_run.png`
* **Classification page — Multi-run history & Plotly comparison bar chart:** `docs/img/lab5_classification_comparison.png`
