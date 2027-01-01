# Download Manifest — Egypt Cancer Intelligence & Spatial Accessibility (Release 1)

**Task:** Task 01.5, 01.6, 01.7 & 07.4 — Automated Real Data Acquisition, Regional Enrichment & GADM v4.1 Boundary Upgrade  
**Last Updated (UTC):** `2027-01-01`  
**Policy Compliance:** Zero fabrication; every file and facility coordinate comes verbatim from an official API or portal HTTP response.

---

## 1. Successfully Acquired Raw Datasets

| Source Bucket | Saved Relative Path | Acquisition Source / Exact URL | HTTP / Method | Timestamp (UTC) | Size (Bytes) | Size (MB) | Status |
| :--- | :--- | :--- | :--- | :--- | ---: | ---: | :--- |
| `admin_boundaries` | `data/raw/admin_boundaries/gadm41_EGY_1.json` | GADM v4.1 Egypt Level-1 Administrative Boundaries: `https://geodata.ucdavis.edu/gadm/gadm4.1/json/gadm41_EGY_1.json` *(upgraded in Task 07.4, replacing `geoBoundaries-EGY-ADM1.geojson` to eliminate New Valley eastern Nile border overlap)* | `HTTP 200` (Python `urllib`) | `2027-01-01 01:25:06 UTC` | 125,834 | 0.1200 | `SUCCESS (ACTIVE)` |
| `worldpop` | `data/raw/worldpop/egy_pop_2025_CN_1km_R2025A_UA_v1.tif` | `https://data.worldpop.org/GIS/Population/Global_2015_2030/R2025A/2025/EGY/v1/1km_ua/constrained/egy_pop_2025_CN_1km_R2025A_UA_v1.tif` | `HTTP 200` (Python `urllib`) | `2026-12-31 04:05:19 UTC` | 743,009 | 0.7086 | `SUCCESS` |
| `globocan` | `data/raw/globocan/dataset-inc-both-sexes-in-2024-egypt.csv` | `https://gco.iarc.who.int/today/en/dataviz/tables?mode=cancer&group_populations=1&multiple_populations=1&populations=818` | Official Portal Download (`gco.iarc.who.int`) | `2026-12-31 04:34:27 UTC` | 2,133 | 0.0020 | `SUCCESS` |
| `globocan` | `data/raw/globocan/dataset-inc-males-in-2024-egypt.csv` | `https://gco.iarc.who.int/today/en/dataviz/tables?mode=cancer&group_populations=1&multiple_populations=1&populations=818&sexes=1` | Official Portal Download (`gco.iarc.who.int`) | `2026-12-31 04:34:27 UTC` | 1,814 | 0.0017 | `SUCCESS` |
| `globocan` | `data/raw/globocan/dataset-inc-females-in-2024-egypt.csv` | `https://gco.iarc.who.int/today/en/dataviz/tables?mode=cancer&group_populations=1&multiple_populations=1&populations=818&sexes=2` | Official Portal Download (`gco.iarc.who.int`) | `2026-12-31 04:34:27 UTC` | 1,964 | 0.0019 | `SUCCESS` |
| `globocan` | `data/raw/globocan/dataset-mort-both-sexes-in-2024-egypt.csv` | `https://gco.iarc.who.int/today/en/dataviz/tables?mode=cancer&group_populations=1&multiple_populations=1&populations=818&types=1&sexes=0` | Official Portal Download (`gco.iarc.who.int`) | `2026-12-31 04:34:27 UTC` | 2,105 | 0.0020 | `SUCCESS` |
| `globocan` | `data/raw/globocan/dataset-mort-males-in-2024-egypt.csv` | `https://gco.iarc.who.int/today/en/dataviz/tables?mode=cancer&group_populations=1&multiple_populations=1&populations=818&sexes=1&types=1` | Official Portal Download (`gco.iarc.who.int`) | `2026-12-31 04:34:27 UTC` | 1,797 | 0.0017 | `SUCCESS` |
| `globocan` | `data/raw/globocan/dataset-mort-females-in-2024-egypt.csv` | `https://gco.iarc.who.int/today/en/dataviz/tables?mode=cancer&group_populations=1&multiple_populations=1&populations=818&sexes=2&types=1` *(portal returned plain UTF-8 CSV saved as `csv.xlsx`; renamed to `.csv` after content verification)* | Official Portal Download (`gco.iarc.who.int`) | `2026-12-31 04:34:27 UTC` | 1,945 | 0.0019 | `SUCCESS` |
| `globocan` | `data/raw/globocan/dataset-prevalence-both-sexes-in-2024-egypt.csv` | `https://gco.iarc.who.int/today/en/dataviz/tables-prevalence?mode=cancer&group_populations=1&multiple_populations=1&populations=818&sexes=0&types=2` | Official Portal Download (`gco.iarc.who.int`) | `2026-12-31 04:34:27 UTC` | 2,140 | 0.0020 | `SUCCESS` |
| `globocan` | `data/raw/globocan/dataset-prevalence-males-in-2024-egypt.csv` | `https://gco.iarc.who.int/today/en/dataviz/tables-prevalence?mode=cancer&group_populations=1&multiple_populations=1&populations=818&sexes=1&types=2` | Official Portal Download (`gco.iarc.who.int`) | `2026-12-31 04:34:27 UTC` | 1,824 | 0.0017 | `SUCCESS` |
| `globocan` | `data/raw/globocan/dataset-prevalence-females-in-2024-egypt.csv` | `https://gco.iarc.who.int/today/en/dataviz/tables-prevalence?mode=cancer&group_populations=1&multiple_populations=1&populations=818&sexes=2&types=2` | Official Portal Download (`gco.iarc.who.int`) | `2026-12-31 04:34:27 UTC` | 1,972 | 0.0019 | `SUCCESS` |
| `globocan` | `data/raw/globocan/818-egypt-fact-sheet.pdf` | `https://gco.iarc.who.int/media/globocan/factsheets/populations/818-egypt-fact-sheet.pdf` | Official Portal Download (`gco.iarc.who.int`) | `2026-12-31 04:34:27 UTC` | 732,443 | 0.6985 | `SUCCESS` |
| `oncology_centers` | `data/raw/oncology_centers/oncology_centers_egypt.csv` | OSM Overpass API (`HTTP 200`), Wikidata SPARQL (`HTTP 200`), & Google Maps place pins (`https://www.google.com/maps`, `!3d/!4d` exact pins) -> **28 verified real facilities** across **20 governorates** (`ONC_EG_001`–`ONC_EG_028`; removed Al-Shatby Maternity/Pediatrics, added 15 regional hubs) | `HTTP 200` + Official Browser Pin Extraction | `2026-12-31 05:00:00 UTC` | 14,165 | 0.0135 | `SUCCESS (28 VERIFIED)` |

---

## 2. Blocked / Manual Download Required / Optional Skipped Sources

| Source Bucket | Resource / Portal | Exact Direct URL | Observed Behavior | Status |
| :--- | :--- | :--- | :--- | :--- |
| `admin_boundaries` *(superseded)* | `geoBoundaries-EGY-ADM1.geojson` (via HDX) | `https://www.geoboundaries.org/data/snapshots/1c423398df24ddf6e730b116567d2181c9782778d0459c3f3b76ca2f9f12b6bc/gbOpen/EGY/ADM1/geoBoundaries-EGY-ADM1.geojson` | Downloaded `2026-12-31` (`1,222,423` bytes); superseded and removed in Task 07.4 after boundary diagnostics confirmed its generalized eastern New Valley border overlapped `1.94M` Nile Valley west-bank pixels (`82.3%`). Replaced by **GADM v4.1** (`gadm41_EGY_1.json`). | `SUPERSEDED_BY_GADM41` |
| `admin_boundaries` *(optional alternate)* | HDX OCHA COD-AB Egypt (`cod-ab-egy`) GeoJSON/SHP/XLSX | `https://data.humdata.org/dataset/cod-ab-egy` | Direct resource downloads returned `HTTP 403 Forbidden` on `HEAD` and stalled on automated `GET`. Replaced cleanly with `gadm41_EGY_1.json` (GADM v4.1, 27 governorates, 0 invalid geometries, `EPSG:4326`). | `OPTIONAL_ALT (BLOCKED_403)` |
| `capmas` *(optional)* | CAPMAS Annual Bulletin of Health Services / Statistical Yearbook | `https://catalog.capmas.gov.eg` and `https://www.capmas.gov.eg` | No unauthenticated direct CSV/XLSX download endpoint; microdata/tables require portal account login or manual PDF/table download. | `MANUAL_DOWNLOAD_REQUIRED (Optional — left MISSING)` |
| `national_registry` *(optional)* | Egypt National Cancer Registry Program (NCRPE 2022–2024, 5 Governorates) | `http://www.cancerregistry.gov.eg/` and `https://ghdx.healthdata.org/` | No public direct CSV/XLSX download for 2022–2024 5-governorate tables; requires institutional request or manual PDF extraction. | `MANUAL_DOWNLOAD_REQUIRED (Optional — left MISSING)` |

---

## 3. Acquisition Notes
- **GLOBOCAN Version:** The live IARC Cancer Today portal (`https://gco.iarc.who.int/today/en`) currently serves **GLOBOCAN 2024 estimates** (v1.0); all 9 CSV exports and the official Egypt factsheet PDF reflect 2024 national estimates (`Country=818`, `All cancers excl. NMSC = 135,938` incidence / `80,244` mortality / `315,593` 5-year prevalence).
- **WorldPop Raster:** Selected `egy_pop_2025_CN_1km_R2025A_UA_v1.tif` (2025 Constrained 1km UN-adjusted population count, `0.71 MB`, `1464x1160` px, `EPSG:4326`) to keep memory footprint well below the `<= 6 GB RAM` ceiling.
- **Oncology Centers Dataset (Task 01.5 + 01.6 + 01.7):** Contains **28 verified real facilities** (`ONC_EG_001`–`ONC_EG_028`) across **20 Egyptian governorates** (13 retained from OSM/Wikidata after removing Al-Shatby Maternity/Pediatrics + 15 verified via Google Maps `!3d/!4d` exact building pins). All 28 have exact source URLs, `has_radiotherapy = Unknown`, `verified_date = 2026-12-31`, 100% containment inside Egypt, and minimum pairwise spacing `673.5 m` in `EPSG:32636` (zero `<100 m` duplicates).

---

## 4. Task 01.7 — Google Maps Regional Verification Log (15 / 15 Verified)
All 15 targeted hubs (14 previously unmapped regional hubs + Alexandria Main University Hospital El-Miri replacing Al-Shatby) were verified on `https://www.google.com/maps` using exact `!3d/!4d` pin coordinates:

- **Delta & Alexandria (8/8 verified):** Ayadi Al-Mostakbal Oncology Center (Alexandria), Alexandria Main University Hospital El-Miri (Alexandria), Tanta Cancer Center (Gharbia), Damanhour Oncology Center (Beheira), Kafr El-Sheikh Oncology Center (Kafr El-Sheikh), Mit Ghamr Oncology Center (Dakahlia), Menoufia Oncology Center Shebin El-Kom (Monufia), Zagazig University Oncology Institute (Sharqia).
- **Upper Egypt, Canal & Cairo (7/7 verified):** South Egypt Cancer Institute - SECI Assiut (Asyut), Sohag Cancer Center (Sohag), Qena Oncology Center (Qena), Beni Suef Oncology Center (Beni Suef), Fayoum Oncology Center (Faiyum), Ismailia Oncology Teaching Hospital (Ismailia), Al-Salam Oncology Center (Cairo).
- **Remaining `NOT_FOUND`:** `0` (all 15 verified).

### Spatial Boundary Upgrade Notes (Task 07.4 — GADM v4.1)
- **`ONC_EG_007` (Al-Salam Oncology Center — `30.1668265, 31.4210667`):** Under GADM v4.1 (`gadm41_EGY_1.json`), Al-Salam now lands cleanly inside **Cairo (`EG-C`)** with **`0.0 m`** error (eliminating the previous `991.6 m` `geoBoundaries` Qalyubia border warning).
- **`ONC_EG_022` (Shefaa Al-Orman Oncology Hospital, New Thebes / طيبة الجديدة — `25.7373611, 32.7719722`):** Officially located in Luxor Governorate (`مدينة طيبة الجديدة، محافظة الأقصر`), falls `1,631.9 m` north of GADM v4.1's `AlUqsur` polygon inside `Qina` (`EG-KN`) due to GADM's post-2009 Luxor–Qena desert boundary line; retained under Luxor (`EG-LX`) with a logged `<= 2.0 km` border-generalization warning. All other **27/28** centers match their exact GADM v4.1 governorate polygon (`0.0 m`).
