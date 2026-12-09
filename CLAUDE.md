# Peer Districts: Texas Proof of Concept

## What this project is

We show school finance data (Texas and California) in a ChatGPT app and on the web. When a user looks at a district's spending, we suggest "similar districts" to chart alongside it. Today, similar means similar enrollment only, which is misleading. This project replaces that with **k-nearest neighbors (kNN)** on a small set of district characteristics.

This repo is the **Texas proof of concept (POC)**. California comes later with its own model; districts are never compared across states.

## Ground rules (don't change without asking)

- **Never use spending, revenue or test scores as features.** Spending is what we chart; features describe a district's circumstances so the spending comparison is fair.
- **kNN, not clustering.** Each district gets its own ranked list of nearest peers. Don't replace with k-means or similar.
- **Texas only, standardized within Texas.**
- **Charter schools are excluded** from the peer universe (they are neither matched nor suggested as peers).
- **Data comes directly from the publishing agency** (TEA, Census Bureau). No third-party aggregators.
- **One current peer set per district**, built from recent-year features and used for every year shown in a chart. Don't build per-year peer sets.
- **District ID = TEA 6-digit district number, stored as a zero-padded string** (`"057829"`, not `57829`). It's the same ID the spending data uses.
- **TEA district type is a label, not a feature or a filter.** It's built from enrollment, growth and economic disadvantage, which overlap our features, and some categories are tiny (11 major urban districts). Use it only for validation and display.
- **Equal feature weights for the POC.**
- Ask before adding features, changing filters or changing imputation rules.

## Existing notebooks

Cleaning notebooks already exist for each source. Find them in the repo and read them before writing anything new.

| Source | Notebook | Produces |
|---|---|---|
| TEA PEIMS Student Program and Special Populations | `data_cleaning_district_populations.ipynb` | `recent_3_agg`: `ln_avg_enroll`, `mean_emergbil_ratio`, `enroll_trend`, data-quality counts |
| TEA District Type (2024-25) | existing District Type notebook | TEA district type + NCES locale per district, keyed on TEA district ID |
| Census SAIPE school district estimates | existing SAIPE notebook | child (5–17) poverty ratio per district |

**Join key:** everything joins on the TEA 6-digit district ID. The District Type file carries it. **Check how the SAIPE notebook gets to the TEA ID:** SAIPE files are keyed on Census/NCES district codes (state FIPS 48 + 5-digit code), not TEA IDs. If the SAIPE notebook already maps to TEA IDs, document how. If not, use an NCES district ID column in the District Type file as the bridge if one exists. Only if neither works, stop and ask; don't build a separate crosswalk without checking.

## Work plan

### Step 1. Review the data cleaning in the three existing notebooks

Don't rewrite them; fix problems in place and leave a short markdown cell explaining each fix. For each notebook check:

- **IDs:** TEA district ID is a 6-digit zero-padded string everywhere; one row per district (per year where applicable); no duplicates.
- **Masking:** TEA masks small counts as `-999` / `-9999999` (CSV) or `<10` / `N/A`. These must become NaN, never 0, and never be averaged in as numbers. Report how many values were masked per column per year.
- **Types and ranges:** counts are numeric; ratios are in [0, 1]; SAIPE ratio uses one scale (proportion, not percent) across all years; log is only taken of positive values.
- **Silent NaN handling:** any `mean()` over years must be paired with a count of non-missing years.
- **Charter handling:** charters are identifiable (`charter_status` in the populations data, "Charter" type in the District Type file) and are excluded before percentiles are computed.
- **Years:** each notebook states which years it uses.
- **District Type:** NCES locale maps to an ordinal 1–12 with every row mapped:
  City Large=1, City Mid-size=2, City Small=3, Suburb Large=4, Suburb Mid-size=5, Suburb Small=6, Town Fringe=7, Town Distant=8, Town Remote=9, Rural Fringe=10, Rural Distant=11, Rural Remote=12 (match the file's exact spelling; assert no unmapped values).
- **SAIPE:** uses the ratio of children 5–17 in poverty (not total population); averages the latest 3 income years, requiring ≥2 years.

Each cleaning notebook should save its result to `data/clean/` (parquet) so later notebooks don't rerun them.

What `data_cleaning_district_populations.ipynb` already does (verify, don't redo):
- 6 years of TEA files, school years 2020-21 to 2025-26.
- Masked Emergent Bilingual counts filled with 5 (midpoint of a hidden 1–9 count), flagged in `eb_masked`. Its masked-count check cell compares enrollment of masked vs. published districts; if large districts are masked, flag them rather than filling with 5.
- `recent_3_agg`: latest 3 school years (2023-24 to 2025-26), traditional ISDs open in the latest year, ≥2 years of data.
- `enroll_trend`: slope of ln(All Enrollment) by year over all 6 years, ≥4 years required.
- Uses All Enrollment (TEA headcount), not membership. Fine for peer matching; never use it to recompute per-pupil spending.

### Step 2. Compile features, winsorize, standardize (`build_features.ipynb`)

Load the three cleaned outputs and join on TEA district ID. Print row counts after every join and filter, and list unmatched districts on each side.

Features (5):

| Feature | Column | Source |
|---|---|---|
| Size | `ln_avg_enroll` | TEA Special Populations |
| English learners | `mean_emergbil_ratio` | TEA Special Populations |
| Enrollment trend | `enroll_trend` | TEA Special Populations |
| Poverty | `poverty_rate` | Census SAIPE |
| Urbanicity | `locale_ordinal` | TEA District Type (NCES locale) |

- **Universe:** traditional ISDs (no charters), open in the latest TEA year.
- **Missing values:** missing one feature → fill with the Texas median for that feature and record it in `imputed_features`. Missing two or more → drop the district and record why.
- **Correlations:** print the correlation matrix; flag pairs with |r| > 0.8 (report, don't drop).
- **Winsorize** each continuous feature at the 1st/99th percentile, computed on the final universe. **Don't winsorize `locale_ordinal`.** Record the cutoffs and how many districts were capped per feature.
- **Standardize:** z-score all five features.
- Keep raw, winsorized and z-scored columns. Save to `data/features/district_features.parquet`.

### Step 3. Compute peers (`build_peers.ipynb`, separate notebook)

- `X` = the five z-scored features, equal weights, Euclidean distance.
- For each district, the **25 nearest other districts** (exclude itself): `peer_rank` (1 = closest), `distance`. `sklearn.neighbors.NearestNeighbors(n_neighbors=26)` and drop the self-match.
- `match_reasons`: the 2–3 features with the smallest absolute z-score difference for each district–peer pair (for text like "similar enrollment, poverty rate and locale").
- `few_close_peers` flag: distance to the 5th peer in the top ~2% (expect very large urban districts here).
- Also compute **size-only peers** (nearest by `ln_avg_enroll` alone) for comparison in validation. Don't include them in the output tables.

### Step 4. Validate (`validate_peers.ipynb`, or a section of `build_peers.ipynb`)

Against TEA district types:
- **Same-type share:** for each district, the share of its top 10 peers with the same TEA district type. Report the overall average, the average by type, and the 20 lowest districts. Do the same for size-only peers so the two can be compared.
- **Type mix matrix:** rows = a district's TEA type, columns = its peers' TEA types (top 10), values = share.

Spot checks:
- For ~15 review districts, show top 10 kNN peers next to top 10 size-only peers, with names, TEA type and raw feature values. Start with: Houston ISD (101912), Dallas ISD, Austin ISD (227901), Fort Worth ISD, Northside ISD, Frisco ISD, Highland Park ISD, Brownsville ISD (031901), Laredo ISD (240901), Ysleta ISD (071905), Goose Creek CISD (101911), Castleberry ISD (220917), one small West Texas rural district and one small East Texas rural district. Look up missing IDs by name.
- Note expected gaps: property wealth isn't a feature, so wealthy districts (e.g. Highland Park ISD) may get peers that match on paper but differ in spending. Note these; don't fix them in the POC.

Charts (matplotlib or seaborn, saved to `output/charts/` as PNG):
1. Heatmap of the type mix matrix (kNN), and the same for size-only peers.
2. Bar chart: average same-type share by TEA district type, kNN vs. size-only.
3. Box plots of each raw feature by TEA district type (shows how the features relate to TEA's categories).
4. Histogram of distance to the 5th peer, with the `few_close_peers` cutoff marked.
5. Correlation heatmap of the five features.

### Step 5. Outputs

Write to `output/` as both parquet and CSV:

- **`district_features`**: `district_number`, `district_name`, `tea_district_type`, raw / winsorized / z-scored value of each feature, `imputed_features`, `few_close_peers`, data-quality counts (years available per feature, masked years).
- **`district_peers`**: `district_number`, `peer_rank`, `peer_district_number`, `peer_district_name`, `distance`, `match_reasons`.
- **`peer_set_version.json`**: build date, features, weights, universe rules, winsorize cutoffs, k stored, and the years used per source.
- **`data_notes.md`**: the processing record (below).

## Processing record (required)

Every notebook must make clear **what years were used, what was masked, imputed and filtered, and how many districts each step affected.** Collect these into `output/data_notes.md` with these sections:

1. **Years used**

   | Source | Years | Used for |
   |---|---|---|
   | TEA Special Populations | 2023-24 to 2025-26 (3-year average) | size, English learners |
   | TEA Special Populations | 2020-21 to 2025-26 (6 years) | enrollment trend |
   | Census SAIPE | fill in actual income years | poverty |
   | TEA District Type | 2024-25 | locale, TEA type label, charter flag check |

2. **Masking:** per source, how values were masked and how many were masked per column per year.
3. **Imputation:** every fill rule (e.g. masked Emergent Bilingual → 5; one missing feature → Texas median) and how many district-years / districts were affected.
4. **Filtering:** a step-by-step table: starting count, then each filter (charters, closed districts, insufficient years, missing features, unmatched joins) with districts removed and remaining.
5. **Winsorizing:** cutoffs and number of districts capped per feature.
6. **Known limitations:** All Enrollment vs. membership; SAIPE years trail TEA years; no property wealth; masked counts are estimates.

Build this from values computed in the notebooks (don't hand-type the numbers).

## Out of scope for the POC

California; property wealth; special education %; economically disadvantaged % (alternative poverty measure); student density; teacher wage index; tuned weights; writing peers into the app.
