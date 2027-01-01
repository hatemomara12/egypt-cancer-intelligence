# National Cancer Burden & 5-Governorate Context Analysis — Egypt (Release 1)

- **Generated (UTC):** `2027-01-01 01:33:07 UTC`
- **Primary National Source:** IARC Global Cancer Observatory (Cancer Today — GLOBOCAN 2024 v1.0, Egypt) (`Year: 2024`, Geographic Level: `National` only)
- **5-Governorate Registry Mode:** `COVERAGE_ONLY` (`5` Published Scope Governorates, `22` Uncovered Governorates)
- **Regional/Global Benchmarks:** `SKIPPED_NO_BENCHMARK_ROWS_IN_SOURCE` *(zero fabricated benchmarks)*
- **Peak Pipeline Memory Usage:** `105.17 MB` *(Ceiling: `<= 6,144 MB`)*

> **Methodological Framing (AGENT_RULES.md Section 5):**
> - Exploratory descriptive proxy (Mortality-to-Incidence Ratio = mortality / incidence); NOT direct patient survival or clinical treatment quality (AGENT_RULES.md Section 5).
> - IARC GLOBOCAN figures are **national-level statistical estimates** for Egypt, not a direct patient census, and are **never** disaggregated to governorates.
> - Release 1 contains zero clinical diagnosis, staging, or treatment recommendations.

---

## 1. Executive National KPIs (All Cancers excl. NMSC — GLOBOCAN 2024)

| Sex Stratum | Aggregate Scope | New Cases (Incidence) | Incidence ASR (World) | Deaths (Mortality) | Mortality ASR (World) | 5-Year Prevalence | 5-Yr Prop. (/100k) | Exploratory MIR |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **Both sexes** | All cancers excl. non-melanoma skin cancer | 135,938 | 136.1 | 80,244 | 82.1 | 315,593 | 270.8 | 0.5903 |
| **Males** | All cancers excl. non-melanoma skin cancer | 66,699 | 144.8 | 44,653 | 98.4 | 139,175 | 236.5 | 0.6695 |
| **Females** | All cancers excl. non-melanoma skin cancer | 69,239 | 131.5 | 35,591 | 68.9 | 176,418 | 305.8 | 0.5140 |

---

## 2. Top 10 Cancer Sites by Incidence (Both Sexes — Aggregates Excluded)

| Rank | Cancer Site | ICD-10 | Incidence | Share (%) | ASR (World) | Mortality | 5-Yr Prevalence | Exploratory MIR | MIR Flag |
| :---: | :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: | :--- |
| 1 | Breast | `C50` | 26,052 | 19.16% | 48.3 | 9,717 | 72,241 | 0.3730 | `OK` |
| 2 | Liver and intrahepatic bile ducts | `C22` | 23,287 | 17.13% | 24.0 | 21,018 | 31,003 | 0.9026 | `OK` |
| 3 | Non-Hodgkin lymphoma | `C82-86+C88` | 11,677 | 8.59% | 11.5 | 4,538 | 32,910 | 0.3886 | `OK` |
| 4 | Bladder | `C67` | 10,579 | 7.78% | 11.4 | 5,866 | 28,130 | 0.5545 | `OK` |
| 5 | Trachea, bronchus and lung | `C33-34` | 6,996 | 5.15% | 7.4 | 5,566 | 9,618 | 0.7956 | `OK` |
| 6 | Other specified cancers | `OTH` | 6,937 | 5.10% | 6.7 | 4,175 | 18,846 | 0.6018 | `OK` |
| 7 | Colorectum | `C18-C21` | 6,419 | 4.72% | 6.4 | 2,734 | 15,819 | 0.4259 | `OK` |
| 8 | Leukaemia | `C91-95` | 5,195 | 3.82% | 4.9 | 3,141 | 15,593 | 0.6046 | `OK` |
| 9 | Brain, central nervous system | `C70-72` | 4,600 | 3.38% | 4.3 | 4,033 | 14,796 | 0.8767 | `OK` |
| 10 | Unspecified sites | `C76-80+C96-97` | 4,268 | 3.14% | 4.5 | 4,277 | 5,033 | 1.0021 | `EXCEEDS_ONE_REVIEW` |

## 3. Top 10 Cancer Sites by Mortality (Both Sexes — Aggregates Excluded)

| Rank | Cancer Site | ICD-10 | Mortality | Share (%) | ASR (World) | Incidence | Exploratory MIR | MIR Flag |
| :---: | :--- | :--- | ---: | ---: | ---: | ---: | ---: | :--- |
| 1 | Liver and intrahepatic bile ducts | `C22` | 21,018 | 26.19% | 21.7 | 23,287 | 0.9026 | `OK` |
| 2 | Breast | `C50` | 9,717 | 12.11% | 18.3 | 26,052 | 0.3730 | `OK` |
| 3 | Bladder | `C67` | 5,866 | 7.31% | 6.4 | 10,579 | 0.5545 | `OK` |
| 4 | Trachea, bronchus and lung | `C33-34` | 5,566 | 6.94% | 5.9 | 6,996 | 0.7956 | `OK` |
| 5 | Non-Hodgkin lymphoma | `C82-86+C88` | 4,538 | 5.66% | 4.6 | 11,677 | 0.3886 | `OK` |
| 6 | Unspecified sites | `C76-80+C96-97` | 4,277 | 5.33% | 4.5 | 4,268 | 1.0021 | `EXCEEDS_ONE_REVIEW` |
| 7 | Other specified cancers | `OTH` | 4,175 | 5.20% | 4.2 | 6,937 | 0.6018 | `OK` |
| 8 | Brain, central nervous system | `C70-72` | 4,033 | 5.03% | 3.8 | 4,600 | 0.8767 | `OK` |
| 9 | Pancreas | `C25` | 3,141 | 3.91% | 3.3 | 3,321 | 0.9458 | `OK` |
| 10 | Leukaemia | `C91-95` | 3,141 | 3.91% | 3.0 | 5,195 | 0.6046 | `OK` |

## 4. Top 10 Cancer Sites by Exploratory MIR (Both Sexes — Aggregates Excluded)

| Rank | Cancer Site | ICD-10 | Incidence | Mortality | Exploratory MIR | MIR Flag |
| :---: | :--- | :--- | ---: | ---: | ---: | :--- |
| 1 | Unspecified sites | `C76-80+C96-97` | 4,268 | 4,277 | 1.0021 | `EXCEEDS_ONE_REVIEW` |
| 2 | Pancreas | `C25` | 3,321 | 3,141 | 0.9458 | `OK` |
| 3 | Oesophagus | `C15` | 1,186 | 1,083 | 0.9132 | `OK` |
| 4 | Liver and intrahepatic bile ducts | `C22` | 23,287 | 21,018 | 0.9026 | `OK` |
| 5 | Brain, central nervous system | `C70-72` | 4,600 | 4,033 | 0.8767 | `OK` |
| 6 | Mesothelioma | `C45` | 241 | 209 | 0.8672 | `OK` |
| 7 | Gallbladder | `C23` | 326 | 268 | 0.8221 | `OK` |
| 8 | Trachea, bronchus and lung | `C33-34` | 6,996 | 5,566 | 0.7956 | `OK` |
| 9 | Stomach | `C16` | 2,576 | 1,748 | 0.6786 | `OK` |
| 10 | Multiple myeloma | `C90` | 1,017 | 688 | 0.6765 | `OK` |

### `mir_flag` Review Notes (`EXCEEDS_ONE_REVIEW`)

In IARC GLOBOCAN modeled national estimates, **Unspecified sites (`C76-80+C96-97`)** yields `MIR > 1.0` across all sex strata (preserved unclamped and explicitly flagged `EXCEEDS_ONE_REVIEW`). This occurs because mortality vital-registration records frequently assign ill-defined or metastatic cancer deaths to unspecified sites at slightly higher counts than modeled site-level incidence:

| Sex Stratum | Cancer ID | Cancer Site | ICD-10 | Incidence | Mortality | Exploratory MIR | Flag |
| :--- | :--- | :--- | :--- | ---: | ---: | ---: | :--- |
| Both sexes | `CAN_038` | Unspecified sites | `C76-80+C96-97` | 4,268 | 4,277 | 1.0021 | `EXCEEDS_ONE_REVIEW` |
| Males | `CAN_038` | Unspecified sites | `C76-80+C96-97` | 2,247 | 2,253 | 1.0027 | `EXCEEDS_ONE_REVIEW` |
| Females | `CAN_038` | Unspecified sites | `C76-80+C96-97` | 2,021 | 2,024 | 1.0015 | `EXCEEDS_ONE_REVIEW` |

---

## 5. Sex-Based Burden Differences (Top 5 Individual Sites by Incidence)

### Males (Top 5 by Incidence)

| Rank | Cancer Site | Incidence | Share (%) | Mortality | Exploratory MIR |
| :---: | :--- | ---: | ---: | ---: | ---: |
| 1 | Liver and intrahepatic bile ducts | 17,684 | 26.51% | 15,856 | 0.8966 |
| 2 | Bladder | 8,054 | 12.08% | 4,489 | 0.5574 |
| 3 | Non-Hodgkin lymphoma | 6,405 | 9.60% | 2,552 | 0.3984 |
| 4 | Trachea, bronchus and lung | 5,023 | 7.53% | 4,053 | 0.8069 |
| 5 | Other specified cancers | 4,034 | 6.05% | 2,388 | 0.5920 |

### Females (Top 5 by Incidence)

| Rank | Cancer Site | Incidence | Share (%) | Mortality | Exploratory MIR |
| :---: | :--- | ---: | ---: | ---: | ---: |
| 1 | Breast | 26,052 | 37.63% | 9,717 | 0.3730 |
| 2 | Liver and intrahepatic bile ducts | 5,603 | 8.09% | 5,162 | 0.9213 |
| 3 | Non-Hodgkin lymphoma | 5,272 | 7.61% | 1,986 | 0.3767 |
| 4 | Colorectum | 3,204 | 4.63% | 1,369 | 0.4273 |
| 5 | Ovary | 2,981 | 4.31% | 1,914 | 0.6421 |

---

## 6. Aggregate vs. Site-Specific Reconciliation (Zero Double-Counting Verification)

Aggregate rows (`CAN_040: All cancers excl. non-melanoma skin cancer`) are flagged `is_aggregate_row = TRUE` and excluded from all rankings and site totals (`rank_* = NULL`).

| Sex Stratum | Individual Sites | Aggregate Incidence | Sum of Sites (Incidence) | Residual (Inc) | Aggregate Mortality | Sum of Sites (Mortality) | Residual (Mort) | Aggregate 5-Yr Prev | Sum of Sites (5-Yr Prev) | Residual (Prev) | Sum Site Shares (Inc %) |
| :--- | :---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Both sexes | 35 | 135,938 | 135,938 | 0 | 80,244 | 80,244 | 0 | 315,593 | 315,593 | 0 | 99.98% |
| Males | 29 | 66,699 | 66,699 | 0 | 44,653 | 44,653 | 0 | 139,175 | 139,175 | 0 | 100.01% |
| Females | 32 | 69,239 | 69,239 | 0 | 35,591 | 35,591 | 0 | 176,418 | 176,418 | 0 | 100.01% |

---

## 7. Egypt National Cancer Registry Context (5 Covered vs. 22 Uncovered Governorates)

- **Analysis Mode:** `COVERAGE_ONLY` (structured 2022–2024 5-governorate registry tables are currently `MISSING` in `data/raw/national_registry/`).
- **Strict Source Separation Policy:** Registry scope is stored in `data/processed/analytics_registry_coverage_27gov.parquet` strictly separated from national GLOBOCAN estimates. The 22 uncovered governorates are explicitly labeled `No_Published_Registry_Data` with strictly `NULL` (never `0`) metric fields, and the 5 covered governorates are **never** extrapolated to Egypt's remaining 22 governorates.

### 5 Governorates in Published Registry Scope (`Published_5Gov_Registry`)

| P-Code | Governorate (EN) | Governorate (AR) | Region | Coverage Status | Registry Metrics |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `EG-BH` | Beheira | البحيرة | Delta | `Published_5Gov_Registry` | `NULL` *(COVERAGE_ONLY)* |
| `EG-DT` | Damietta | دمياط | Delta | `Published_5Gov_Registry` | `NULL` *(COVERAGE_ONLY)* |
| `EG-LX` | Luxor | الأقصر | Upper Egypt | `Published_5Gov_Registry` | `NULL` *(COVERAGE_ONLY)* |
| `EG-MN` | Minya | المنيا | Upper Egypt | `Published_5Gov_Registry` | `NULL` *(COVERAGE_ONLY)* |
| `EG-SHG` | Sohag | سوهاج | Upper Egypt | `Published_5Gov_Registry` | `NULL` *(COVERAGE_ONLY)* |

### 22 Uncovered Governorates (`No_Published_Registry_Data` — Strictly `NULL`, Never `0`)

Ismailia (`EG-IS`), Port Said (`EG-PTS`), Suez (`EG-SUZ`), Alexandria (`EG-ALX`), Dakahlia (`EG-DK`), Gharbia (`EG-GH`), Kafr El-Sheikh (`EG-KFS`), Monufia (`EG-MNF`), Sharqia (`EG-SHR`), Matrouh (`EG-MT`), New Valley (`EG-WAD`), North Sinai (`EG-SIN`), Red Sea (`EG-BA`), South Sinai (`EG-JS`), Cairo (`EG-C`), Giza (`EG-GZ`), Qalyubia (`EG-KB`), Aswan (`EG-ASN`), Asyut (`EG-AST`), Beni Suef (`EG-BNS`), Faiyum (`EG-FYM`), Qena (`EG-KN`).

### Known Source Limitations
- **GLOBOCAN 2024:** National-level statistical estimates for Egypt (not a direct patient census and NEVER disaggregated by governorate). Colorectum 95% UI values reported as '-' (NULL). MIR is an exploratory descriptive proxy, not direct survival.
- **National Cancer Registry:** Coverage map only until official structured 5-governorate CSV/Excel tables are added to `data/raw/national_registry/`.
