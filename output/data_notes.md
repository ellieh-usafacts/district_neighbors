# Texas peer districts: data notes

Build date: 2026-12-09. Districts in the peer universe: **1019**. Peers stored per district: 25.

## 1. Years used

| Source | Years | Used for |
|---|---|---|
| TEA Special Populations | 2023-24 to 2025-26 (3-year average) | size, English learners |
| TEA Special Populations | 2020-21 to 2025-26 (6 years) | enrollment trend |
| Census SAIPE | 2022 to 2024 (3-year average, >= 2 years required) | poverty (children 5-17 in families in poverty) |
| TEA District Type | 2024-25 | locale, TEA type label, charter flag check |
| NCES CCD district directory | 2025-26 | crosswalk only: SAIPE/NCES LEAID to TEA district number (ST_LEAID) |

**Join key:** everything joins on the TEA 6-digit district number. SAIPE is keyed on the NCES district code and was mapped with the CCD crosswalk. SAIPE districts with no TEA match (dropped): 4841130 Spring Creek Independent School District. Matched pairs whose names differ after normalizing: 9 (all abbreviations or renames; listed in the SAIPE notebook).

## 2. Masking

**TEA Special Populations:** FERPA masking appears as `-999` or a range such as `<10` in the CSVs. All masked values were set to NaN (never 0). Masked values per column per year, all districts including charters:

| School year | Districts | All Enrollment masked | Emergent Bilingual masked |
|---|---|---|---|
| 2020-21 | 1204 | 1 | 169 |
| 2021-22 | 1207 | 2 | 167 |
| 2022-23 | 1209 | 1 | 162 |
| 2023-24 | 1207 | 1 | 153 |
| 2024-25 | 1208 | 1 | 159 |
| 2025-26 | 1202 | 0 | 169 |

**Census SAIPE:** SAIPE publishes model-based estimates for every district; no values are masked.

**TEA District Type:** no masked values. 5 non-charter rows have no TEA type (HARRIS COUNTY DEPT OF ED, LONE STAR SCHOOL DISTRICT, TEXAS SCH FOR THE BLIND & VISUALLY IMPAIRED, TEXAS SCH FOR THE DEAF, WINDHAM SCHOOL DISTRICT); none of them is in the TEA Special Populations files.

## 3. Imputation

| Rule | Fill | Affected |
|---|---|---|
| Masked Emergent Bilingual count (district has enrollment) | filled with 5 (midpoint of 1-9) and flagged | 417 district-years in the latest 3 years, 177 districts in the universe |
| Masked Emergent Bilingual count, enrollment >= 5,000 | left NaN (not filled) | 0 district-years |
| One feature missing | Texas median of the universe | 3 districts: poverty_rate 3 |

Districts imputed with the Texas median:

| District | Name | Imputed feature |
|---|---|---|
| 031916 | SOUTH TEXAS ISD | poverty_rate |
| 152504 | TEXAS TECH UNIVERSITY K-12 | poverty_rate |
| 227506 | UNIVERSITY OF TEXAS AT AUSTIN H S | poverty_rate |

## 4. Filtering

| Step | Districts removed | Districts remaining |
|---|---|---|
| TEA districts in latest 3 school years |  | 1216 |
| not open in latest TEA year (2025-2026) | 14 | 1202 |
| charter (charter_status != TRADITIONAL ISD/CSD) | 182 | 1020 |
| fewer than 2 years of enrollment in latest 3 | 1 | 1019 |
| fewer than 2 years of Emergent Bilingual in latest 3 | 0 | 1019 |
| unmatched in join with district_type (kept; feature imputed or dropped below) | 0 | 1019 |
| unmatched in join with saipe (kept; feature imputed or dropped below) | 0 | 1019 |
| missing 2+ features | 0 | 1019 |

In district_type but not in the universe: 6 (022903, 101000, 227622, 227905, 227906, 236903).
In the universe but not in saipe: 3 (031916, 152504, 227506).
In saipe but not in the universe: 1 (022903).

## 5. Winsorizing

1st/99th percentile on the final universe. `locale_ordinal` is not winsorized.

| Feature | 1st pct | 99th pct | Capped low | Capped high |
|---|---|---|---|---|
| ln_avg_enroll | 4.2513 | 10.9291 | 11 | 11 |
| mean_emergbil_ratio | 0.0000 | 0.5806 | 0 | 11 |
| enroll_trend | -0.0756 | 0.1297 | 11 | 11 |
| poverty_rate | 0.0346 | 0.4022 | 11 | 11 |

## Other checks

- Feature pairs with |r| > 0.8: none.
- `few_close_peers`: 21 districts at or above the cutoff (1.655).

## 6. Known limitations

- **All Enrollment vs. membership:** size uses TEA All Enrollment (headcount), not membership/ADA. Fine for matching; never use it to compute per-pupil spending.
- **SAIPE years trail TEA years:** poverty uses income years 2022 to 2024, while TEA features use school years through 2025-26.
- **No property wealth:** wealthy districts (e.g. Highland Park ISD) can match peers on paper that differ a lot in spending.
- **Masked counts are estimates:** masked Emergent Bilingual counts were filled with 5. TEA notes larger counts are sometimes masked to prevent back-calculation.
- **One peer set for all years:** peers come from recent-year features and are used for every year shown in a chart.
