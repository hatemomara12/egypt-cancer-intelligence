# Spatial Accessibility Analysis — Egypt Oncology Centers (Release 1)

- **Generated (UTC):** `2027-01-01 01:33:14 UTC`
- **Population Raster:** `data/raw/worldpop/egy_pop_2025_CN_1km_R2025A_UA_v1.tif` (`WorldPop 2025 Constrained 1km UN-Adjusted`, `EPSG:4326` -> reprojected to `EPSG:32636`)
- **Active Facilities Modeled:** `28` total (`25` Primary General Adult, `24` Public/NGO General, `27` Breast Care)
- **Peak Pipeline Memory Usage:** `200.55 MB` *(Ceiling: `<= 6,144 MB`; streamed via `rasterio.block_windows`)*

> **Methodological Framing (AGENT_RULES.md Sections 4 & 5):**
> - Straight-line (Euclidean) distance in EPSG:32636 — an approximate geographic accessibility lower-bound proxy ONLY; NOT road travel time, public transit time, wait time, or clinical care quality (AGENT_RULES.md Section 5).
> - All distances were computed strictly in meters in **`EPSG:32636` (WGS 84 / UTM Zone 36N)** and converted to kilometers; zero geographic degree (`EPSG:4326`) distance calculations were performed.
> - Curated facilities represent verified hubs (`28` active centers across `20` governorates); results should not be interpreted as clinical quality, wait times, or treatment probability.

---

## 1. WorldPop 2025 Raster Population Reconciliation

| Assignment Category | Populated 1km Cells | Estimated Population | Share of Raster Total (%) | Notes |
| :--- | ---: | ---: | ---: | :--- |
| **Total Valid Raster Population (`pop > 0`)** | 121,982 | 117,498,106 | 100.000% | Streamed across 9 raster blocks (`512x512`) |
| Direct Within-Polygon Assignment (`EPSG:32636`) | 120,260 | 117,295,344 | 99.827% | Exact spatial containment inside 27 Admin 1 polygons |
| Coastal/Border Snapped (`<= 2.5 km`) | 1,343 | 191,450 | 0.163% | Populated coastal/edge cells outside generalized `GADM v4.1` polygons |
| **Total Assigned to 27 Governorates** | 121,603 | 117,486,794 | 99.990% | Denominator for all national & governorate accessibility KPIs |
| Unassigned (`> 2.5 km` outside polygons) | 379 | 11,312 | 0.010% | Excluded transparently (no forced snapping beyond 2.5 km) |

---

## 2. National Spatial Accessibility Headline KPIs (Primary `general_adult` Cohort)

| Metric | Value |
| :--- | ---: |
| Assigned WorldPop 2025 Population (27 Governorates) | 117,486,794 |
| Active General Adult Oncology Centers (`All` / `Adults`) | 25 across 20 / 27 governorates |
| Governorates with `0` Local General Oncology Centers | 7 / 27 |
| Population-Weighted Mean Straight-Line Distance | **22.41 km** |
| Population-Weighted Median Distance (P50) | **15.80 km** |
| Population-Weighted 90th Percentile Distance (P90) | **44.05 km** |
| Share of Residents Within `<= 30 km` | **78.57%** |
| Share of Residents Over `> 30 km` | 21.43% |
| Residents Over `> 60 km` (% / Absolute) | **3.48%** (`4,089,855` residents) |
| Residents Over `> 100 km` (% / Absolute) | **1.61%** (`1,893,600` residents) |

---

## 3. Most Underserved Governorates (Approximate Geographic Proximity)

### Top 5 Most Underserved by Population-Weighted Mean Distance

| Rank | Governorate | Region | WorldPop 2025 | Local General Centers | Mean Dist (km) | Median (km) | P90 (km) | % > 60 km | % > 100 km |
| :---: | :--- | :--- | ---: | :---: | ---: | ---: | ---: | ---: | ---: |
| 1 | Matrouh (`EG-MT`) | Frontier | 592,162 | 0 | **254.98** | 254.28 | 454.22 | 99.9% | 85.8% |
| 2 | New Valley (`EG-WAD`) | Frontier | 307,064 | 0 | **234.67** | 264.37 | 299.56 | 98.6% | 97.2% |
| 3 | South Sinai (`EG-JS`) | Frontier | 129,374 | 0 | **223.14** | 244.14 | 278.25 | 100.0% | 99.0% |
| 4 | Red Sea (`EG-BA`) | Frontier | 437,917 | 0 | **165.68** | 158.73 | 210.87 | 100.0% | 99.9% |
| 5 | North Sinai (`EG-SIN`) | Frontier | 568,801 | 0 | **137.20** | 146.10 | 184.07 | 91.1% | 77.8% |

### Top 5 by Absolute Estimated Residents Living `> 60 km` from Nearest General Oncology Center

| Rank | Governorate | Region | WorldPop 2025 | Local General Centers | Residents > 60 km | % > 60 km | Residents > 100 km | Mean Dist (km) |
| :---: | :--- | :--- | ---: | :---: | ---: | ---: | ---: | ---: |
| 1 | Suez (`EG-SUZ`) | Canal | 891,119 | 0 | **852,655** | 95.7% | 20,409 | 73.05 |
| 2 | Aswan (`EG-ASN`) | Upper Egypt | 1,846,338 | 1 | **663,410** | 35.9% | 9,357 | 44.94 |
| 3 | Matrouh (`EG-MT`) | Frontier | 592,162 | 0 | **591,470** | 99.9% | 508,175 | 254.98 |
| 4 | North Sinai (`EG-SIN`) | Frontier | 568,801 | 0 | **518,147** | 91.1% | 442,563 | 137.20 |
| 5 | Red Sea (`EG-BA`) | Frontier | 437,917 | 0 | **437,891** | 100.0% | 437,614 | 165.68 |

---

## 4. Cross-Governorate Reliance (Governorates with `0` Local General Oncology Centers)

All **7** governorates with zero verified local general oncology centers rely entirely on neighboring governorates for closest geographic access:

| Governorate | Region | WorldPop 2025 | Mean Dist (km) | Dominant Nearest General Facility | Facility Governorate | Dominant Pop Share (%) |
| :--- | :--- | ---: | ---: | :--- | :--- | ---: |
| Matrouh (`EG-MT`) | Frontier | 592,162 | 254.98 | Alexandria Main University Hospital (El-Miri) Oncology (`ONC_EG_001`) | Alexandria | 99.6% |
| New Valley (`EG-WAD`) | Frontier | 307,064 | 234.67 | Sohag Cancer Center (`ONC_EG_028`) | Sohag | 42.6% |
| South Sinai (`EG-JS`) | Frontier | 129,374 | 223.14 | Qena Oncology Center (`ONC_EG_026`) | Qena | 55.1% |
| Red Sea (`EG-BA`) | Frontier | 437,917 | 165.68 | Qena Oncology Center (`ONC_EG_026`) | Qena | 82.9% |
| North Sinai (`EG-SIN`) | Frontier | 568,801 | 137.20 | El Tadamon Specialized Hospital (Port Said) (`ONC_EG_025`) | Port Said | 92.7% |
| Suez (`EG-SUZ`) | Canal | 891,119 | 73.05 | Ismailia Oncology Teaching Hospital (`ONC_EG_020`) | Ismailia | 98.7% |
| Qalyubia (`EG-KB`) | Greater Cairo | 6,846,880 | 15.59 | Al-Salam Oncology Center (`ONC_EG_007`) | Cairo | 41.8% |

*Additional governorate(s) with >=1 local center whose largest resident share is still geographically closer to a neighboring governorate's facility:* Giza -> Dar El Salam Oncology Center (Harmal) (Cairo, 42.5%).

---

## 5. Facility Cohort Sensitivity Comparison

| Cohort | Inclusion Rule | Active Facilities | National Pop-Weighted Mean Distance (km) | Delta vs. Primary (km) |
| :--- | :--- | :---: | ---: | ---: |
| **Primary (`general_adult`)** | `patient_scope IN ('All', 'Adults')` | 25 | **22.41** | `0.00` |
| Sensitivity 1 (`public_ngo_general`) | `general_adult` AND `affiliation != 'Private'` | 24 | 22.59 | `+0.18` |
| Sensitivity 2 (`breast_care`) | `patient_scope IN ('All', 'Adults', 'Women_Breast')` | 27 | 22.32 | `-0.09` |

Governorates with non-zero sensitivity shift (`>= 0.01 km`):

| Governorate | Primary Mean (km) | Public/NGO Mean (km) | Delta (Public/NGO - Primary) | Breast Care Mean (km) | Delta (Breast - Primary) |
| :--- | ---: | ---: | ---: | ---: | ---: |
| Giza (`EG-GZ`) | 13.48 | 14.63 | `+1.15` | 12.62 | `-0.86` |
| Monufia (`EG-MNF`) | 16.21 | 16.24 | `+0.03` | 16.16 | `-0.05` |
| Qalyubia (`EG-KB`) | 15.59 | 16.64 | `+1.05` | 15.59 | `-0.00` |
| Cairo (`EG-C`) | 8.86 | 9.06 | `+0.20` | 8.86 | `-0.00` |

---

## 6. Complete 27-Governorate Spatial Accessibility Summary

| P-Code | Governorate | Region | WorldPop 2025 | Centers (Tot / Gen) | Mean (km) | Median (km) | P90 (km) | <=30km | >60km | >100km | Dominant Nearest Center |
| :--- | :--- | :--- | ---: | :---: | ---: | ---: | ---: | ---: | ---: | ---: | :--- |
| `EG-MT` | Matrouh | Frontier | 592,162 | 0 / 0 | 254.98 | 254.28 | 454.22 | 0.0% | 99.9% | 85.8% | Alexandria Main University Hospital (El-Miri) Oncology (100%) |
| `EG-WAD` | New Valley | Frontier | 307,064 | 0 / 0 | 234.67 | 264.37 | 299.56 | 0.0% | 98.6% | 97.2% | Sohag Cancer Center (43%) |
| `EG-JS` | South Sinai | Frontier | 129,374 | 0 / 0 | 223.14 | 244.14 | 278.25 | 0.0% | 100.0% | 99.0% | Qena Oncology Center (55%) |
| `EG-BA` | Red Sea | Frontier | 437,917 | 0 / 0 | 165.68 | 158.73 | 210.87 | 0.0% | 100.0% | 99.9% | Qena Oncology Center (83%) |
| `EG-SIN` | North Sinai | Frontier | 568,801 | 0 / 0 | 137.20 | 146.10 | 184.07 | 0.0% | 91.1% | 77.8% | El Tadamon Specialized Hospital (Port Said) (93%) |
| `EG-SUZ` | Suez | Canal | 891,119 | 0 / 0 | 73.05 | 72.95 | 75.44 | 0.0% | 95.7% | 2.3% | Ismailia Oncology Teaching Hospital (99%) |
| `EG-ASN` | Aswan | Upper Egypt | 1,846,338 | 1 / 1 | 44.94 | 42.35 | 85.14 | 30.1% | 35.9% | 0.5% | Aswan Oncology Center (75%) |
| `EG-KN` | Qena | Upper Egypt | 4,845,049 | 1 / 1 | 33.63 | 31.42 | 59.05 | 48.3% | 7.4% | 0.0% | Qena Oncology Center (58%) |
| `EG-MN` | Minya | Upper Egypt | 7,019,212 | 1 / 1 | 33.06 | 35.99 | 54.08 | 41.4% | 1.0% | 0.0% | Minya Cancer Institute (89%) |
| `EG-AST` | Asyut | Upper Egypt | 5,548,914 | 1 / 1 | 25.12 | 23.22 | 53.29 | 61.4% | 0.1% | 0.0% | South Egypt Cancer Institute (SECI) - Assiut University (95%) |
| `EG-SHG` | Sohag | Upper Egypt | 6,331,417 | 1 / 1 | 24.95 | 24.74 | 46.16 | 57.6% | 0.0% | 0.0% | Sohag Cancer Center (94%) |
| `EG-KFS` | Kafr El-Sheikh | Delta | 4,101,608 | 1 / 1 | 23.34 | 21.34 | 43.81 | 73.7% | 0.0% | 0.0% | Kafr El-Sheikh Oncology Center (70%) |
| `EG-BH` | Beheira | Delta | 7,751,884 | 1 / 1 | 22.65 | 22.28 | 36.46 | 78.1% | 1.4% | 0.0% | Damanhour Oncology Center (62%) |
| `EG-SHR` | Sharqia | Delta | 8,854,894 | 1 / 1 | 20.92 | 19.98 | 37.46 | 78.3% | 0.0% | 0.0% | Zagazig University Oncology Institute (73%) |
| `EG-BNS` | Beni Suef | Upper Egypt | 3,973,197 | 1 / 1 | 19.27 | 18.11 | 34.93 | 76.9% | 0.0% | 0.0% | Beni Suef Oncology Center (96%) |
| `EG-DK` | Dakahlia | Delta | 7,938,530 | 2 / 2 | 17.46 | 17.84 | 31.32 | 86.6% | 0.0% | 0.0% | Oncology Center - Mansoura University - OCMU (65%) |
| `EG-MNF` | Monufia | Delta | 5,250,471 | 1 / 1 | 16.21 | 14.71 | 28.50 | 94.8% | 0.0% | 0.0% | Menoufia Oncology Center (Shebin El-Kom) (83%) |
| `EG-KB` | Qalyubia | Greater Cairo | 6,846,880 | 0 / 0 | 15.59 | 13.10 | 26.62 | 98.3% | 0.0% | 0.0% | Al-Salam Oncology Center (42%) |
| `EG-LX` | Luxor | Upper Egypt | 731,442 | 1 / 1 | 15.50 | 13.81 | 28.67 | 91.5% | 0.0% | 0.0% | Shefaa Al-Orman Oncology Hospital (Tiba, Luxor) (100%) |
| `EG-FYM` | Faiyum | Upper Egypt | 4,526,646 | 1 / 1 | 14.66 | 14.52 | 25.52 | 97.1% | 0.0% | 0.0% | Fayoum Oncology Center (100%) |
| `EG-IS` | Ismailia | Canal | 1,559,178 | 1 / 1 | 13.66 | 9.51 | 31.28 | 87.9% | 0.0% | 0.0% | Ismailia Oncology Teaching Hospital (93%) |
| `EG-GZ` | Giza | Greater Cairo | 10,688,416 | 4 / 2 | 13.48 | 7.07 | 37.66 | 84.9% | 0.5% | 0.5% | Dar El Salam Oncology Center (Harmal) (43%) |
| `EG-GH` | Gharbia | Delta | 6,203,140 | 1 / 1 | 12.86 | 13.85 | 20.94 | 100.0% | 0.0% | 0.0% | Tanta Cancer Center (48%) |
| `EG-ALX` | Alexandria | Delta | 6,227,300 | 2 / 2 | 11.94 | 9.65 | 22.70 | 94.8% | 0.1% | 0.0% | Alexandria Main University Hospital (El-Miri) Oncology (62%) |
| `EG-DT` | Damietta | Delta | 1,815,986 | 1 / 1 | 11.66 | 10.09 | 26.09 | 96.8% | 0.0% | 0.0% | Damietta Cancer Institute (98%) |
| `EG-C` | Cairo | Greater Cairo | 11,595,148 | 4 / 3 | 8.86 | 8.09 | 16.21 | 99.8% | 0.0% | 0.0% | Al-Salam Oncology Center (36%) |
| `EG-PTS` | Port Said | Canal | 904,707 | 1 / 1 | 5.21 | 3.05 | 7.32 | 95.0% | 0.0% | 0.0% | El Tadamon Specialized Hospital (Port Said) (100%) |
