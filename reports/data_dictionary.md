# Data Dictionary & Raw Data Audit — Egypt Cancer Intelligence (Release 1)

- **Audit Timestamp (UTC):** `2027-01-01 15:52:50 UTC`
- **Raw Directory Audited:** `data/raw/` (strictly read-only)
- **Peak Process Memory Usage:** `296.55 MB` (Ceiling: `<= 6,144 MB`)
- **Physical Files Discovered:** `13`

## 1. Source Bucket Overview

| Source Bucket | Bucket Status | Physical Files | Geographic Level | Required for Task 02 | Usability / Notes |
| :--- | :--- | :---: | :--- | :---: | :--- |
| `globocan` | **AVAILABLE** | 10 | National (Egypt) | Yes | NEEDS_EXTRACTION, READY |
| `admin_boundaries` | **AVAILABLE** | 1 | Governorate (Admin 1 — 27 Governorates) | Yes | READY |
| `worldpop` | **AVAILABLE** | 1 | Gridded Population Raster (~100m / 1km) | No | READY |
| `oncology_centers` | **AVAILABLE** | 1 | Facility (Point Coordinates) | Yes | READY |
| `capmas` | **MISSING** | 0 | Governorate (Admin 1 — General Healthcare Capacity) | No | No raw files in `data/raw/capmas/` |
| `national_registry` | **MISSING** | 0 | 5 Governorates Only (Beheira, Damietta, Minya, Sohag, Luxor) | No | No raw files in `data/raw/national_registry/` |

## 2. Detailed Bucket & File Schemas

### Bucket: `globocan`
- **Role:** Core Epidemiological (National cancer incidence & mortality estimates)
- **Geographic Level:** National (Egypt)
- **Provenance Rule:** National-level statistical estimates only (NOT a direct patient census; NEVER disaggregate to governorates).

#### File: `data/raw/globocan/818-egypt-fact-sheet.pdf`
- **Format:** `PDF` | **Size:** `0.6985 MB`
- **Status:** `AVAILABLE` | **Usability:** `NEEDS_EXTRACTION` | **Rows / Features:** `2 pages`
- **CRS / Encoding:** `Digitally Extractable Text` | **Max Null %:** `N/A`
- **Warnings / Findings:**
  - PDF (2 pages): Digitally Extractable Text (2/2 sampled pages had >=30 non-whitespace chars).
- **PDF Inspection:**
  - Pages: `2` | Sampled: `2` | Text Extractability: `Digitally Extractable Text`

#### File: `data/raw/globocan/dataset-inc-both-sexes-in-2024-egypt.csv`
- **Format:** `CSV` | **Size:** `0.0020 MB`
- **Status:** `AVAILABLE` | **Usability:** `READY` | **Rows / Features:** `36`
- **CRS / Encoding:** `utf-8 (conf=1.00)` | **Max Null %:** `0.0`

**Schema** — Rows/Features: `36`, Columns: `11`

| Column Name | Dtype | Null % | Sample Non-Null Values |
| :--- | :--- | :---: | :--- |
| `Cancer code` | `int64` | 0.00% | `40`, `1`, `2` |
| `ICD Code` | `str` | 0.00% | `C00-97/C44`, `C00-06`, `C07-08` |
| `Country` | `int64` | 0.00% | `818` |
| `Label` | `str` | 0.00% | `All cancers excl. non-melanoma skin cancer`, `Lip, oral cavity`, `Salivary glands` |
| `Sex` | `int64` | 0.00% | `0` |
| `Number` | `int64` | 0.00% | `135938`, `1644`, `365` |
| `95% UI low` | `str` | 0.00% | `127370`, `893`, `205` |
| `95% UI high` | `str` | 0.00% | `145082`, `3025`, `651` |
| `ASR (World)` | `float64` | 0.00% | `136.1`, `1.7`, `0.36` |
| `Crude rate` | `float64` | 0.00% | `116.7`, `1.4`, `0.31` |
| `Cumulative risk` | `float64` | 0.00% | `14.5`, `0.19`, `0.04` |

#### File: `data/raw/globocan/dataset-inc-females-in-2024-egypt.csv`
- **Format:** `CSV` | **Size:** `0.0019 MB`
- **Status:** `AVAILABLE` | **Usability:** `READY` | **Rows / Features:** `33`
- **CRS / Encoding:** `utf-8 (conf=1.00)` | **Max Null %:** `0.0`

**Schema** — Rows/Features: `33`, Columns: `11`

| Column Name | Dtype | Null % | Sample Non-Null Values |
| :--- | :--- | :---: | :--- |
| `Cancer code` | `int64` | 0.00% | `40`, `1`, `2` |
| `ICD Code` | `str` | 0.00% | `C00-97/C44`, `C00-06`, `C07-08` |
| `Country` | `int64` | 0.00% | `818` |
| `Label` | `str` | 0.00% | `All cancers excl. non-melanoma skin cancer`, `Lip, oral cavity`, `Salivary glands` |
| `Sex` | `int64` | 0.00% | `2` |
| `Number` | `int64` | 0.00% | `69239`, `683`, `199` |
| `95% UI low` | `str` | 0.00% | `66080`, `424`, `133` |
| `95% UI high` | `str` | 0.00% | `72549`, `1101`, `297` |
| `ASR (World)` | `float64` | 0.00% | `131.5`, `1.3`, `0.37` |
| `Crude rate` | `float64` | 0.00% | `120.0`, `1.2`, `0.34` |
| `Cumulative risk` | `float64` | 0.00% | `13.7`, `0.15`, `0.04` |

#### File: `data/raw/globocan/dataset-inc-males-in-2024-egypt.csv`
- **Format:** `CSV` | **Size:** `0.0017 MB`
- **Status:** `AVAILABLE` | **Usability:** `READY` | **Rows / Features:** `30`
- **CRS / Encoding:** `utf-8 (conf=1.00)` | **Max Null %:** `0.0`

**Schema** — Rows/Features: `30`, Columns: `11`

| Column Name | Dtype | Null % | Sample Non-Null Values |
| :--- | :--- | :---: | :--- |
| `Cancer code` | `int64` | 0.00% | `40`, `1`, `2` |
| `ICD Code` | `str` | 0.00% | `C00-97/C44`, `C00-06`, `C07-08` |
| `Country` | `int64` | 0.00% | `818` |
| `Label` | `str` | 0.00% | `All cancers excl. non-melanoma skin cancer`, `Lip, oral cavity`, `Salivary glands` |
| `Sex` | `int64` | 0.00% | `1` |
| `Number` | `int64` | 0.00% | `66699`, `961`, `166` |
| `95% UI low` | `str` | 0.00% | `63741`, `658`, `109` |
| `95% UI high` | `str` | 0.00% | `69794`, `1404`, `252` |
| `ASR (World)` | `float64` | 0.00% | `144.8`, `2.1`, `0.39` |
| `Crude rate` | `float64` | 0.00% | `113.4`, `1.6`, `0.28` |
| `Cumulative risk` | `float64` | 0.00% | `15.5`, `0.25`, `0.04` |

#### File: `data/raw/globocan/dataset-mort-both-sexes-in-2024-egypt.csv`
- **Format:** `CSV` | **Size:** `0.0020 MB`
- **Status:** `AVAILABLE` | **Usability:** `READY` | **Rows / Features:** `36`
- **CRS / Encoding:** `utf-8 (conf=1.00)` | **Max Null %:** `0.0`

**Schema** — Rows/Features: `36`, Columns: `11`

| Column Name | Dtype | Null % | Sample Non-Null Values |
| :--- | :--- | :---: | :--- |
| `Cancer code` | `int64` | 0.00% | `40`, `1`, `2` |
| `ICD Code` | `str` | 0.00% | `C00-97/C44`, `C00-06`, `C07-08` |
| `Country` | `int64` | 0.00% | `818` |
| `Label` | `str` | 0.00% | `All cancers excl. non-melanoma skin cancer`, `Lip, oral cavity`, `Salivary glands` |
| `Sex` | `int64` | 0.00% | `0` |
| `Number` | `int64` | 0.00% | `80244`, `791`, `161` |
| `95% UI low` | `str` | 0.00% | `74690`, `404`, `85` |
| `95% UI high` | `str` | 0.00% | `86211`, `1549`, `305` |
| `ASR (World)` | `float64` | 0.00% | `82.1`, `0.83`, `0.16` |
| `Crude rate` | `float64` | 0.00% | `68.9`, `0.68`, `0.14` |
| `Cumulative risk` | `float64` | 0.00% | `9.3`, `0.1`, `0.02` |

#### File: `data/raw/globocan/dataset-mort-females-in-2024-egypt.csv`
- **Format:** `CSV` | **Size:** `0.0019 MB`
- **Status:** `AVAILABLE` | **Usability:** `READY` | **Rows / Features:** `33`
- **CRS / Encoding:** `utf-8 (conf=1.00)` | **Max Null %:** `0.0`

**Schema** — Rows/Features: `33`, Columns: `11`

| Column Name | Dtype | Null % | Sample Non-Null Values |
| :--- | :--- | :---: | :--- |
| `Cancer code` | `int64` | 0.00% | `40`, `1`, `2` |
| `ICD Code` | `str` | 0.00% | `C00-97/C44`, `C00-06`, `C07-08` |
| `Country` | `int64` | 0.00% | `818` |
| `Label` | `str` | 0.00% | `All cancers excl. non-melanoma skin cancer`, `Lip, oral cavity`, `Salivary glands` |
| `Sex` | `int64` | 0.00% | `2` |
| `Number` | `int64` | 0.00% | `35591`, `329`, `84` |
| `95% UI low` | `str` | 0.00% | `33806`, `194`, `54` |
| `95% UI high` | `str` | 0.00% | `37470`, `557`, `130` |
| `ASR (World)` | `float64` | 0.00% | `68.9`, `0.65`, `0.16` |
| `Crude rate` | `float64` | 0.00% | `61.7`, `0.57`, `0.15` |
| `Cumulative risk` | `float64` | 0.00% | `7.7`, `0.08`, `0.02` |

#### File: `data/raw/globocan/dataset-mort-males-in-2024-egypt.csv`
- **Format:** `CSV` | **Size:** `0.0017 MB`
- **Status:** `AVAILABLE` | **Usability:** `READY` | **Rows / Features:** `30`
- **CRS / Encoding:** `utf-8 (conf=1.00)` | **Max Null %:** `0.0`

**Schema** — Rows/Features: `30`, Columns: `11`

| Column Name | Dtype | Null % | Sample Non-Null Values |
| :--- | :--- | :---: | :--- |
| `Cancer code` | `int64` | 0.00% | `40`, `1`, `2` |
| `ICD Code` | `str` | 0.00% | `C00-97/C44`, `C00-06`, `C07-08` |
| `Country` | `int64` | 0.00% | `818` |
| `Label` | `str` | 0.00% | `All cancers excl. non-melanoma skin cancer`, `Lip, oral cavity`, `Salivary glands` |
| `Sex` | `int64` | 0.00% | `1` |
| `Number` | `int64` | 0.00% | `44653`, `462`, `77` |
| `95% UI low` | `str` | 0.00% | `42476`, `304`, `49` |
| `95% UI high` | `str` | 0.00% | `46941`, `701`, `122` |
| `ASR (World)` | `float64` | 0.00% | `98.4`, `1.0`, `0.19` |
| `Crude rate` | `float64` | 0.00% | `75.9`, `0.79`, `0.13` |
| `Cumulative risk` | `float64` | 0.00% | `11.1`, `0.12`, `0.02` |

#### File: `data/raw/globocan/dataset-prevalence-both-sexes-in-2024-egypt.csv`
- **Format:** `CSV` | **Size:** `0.0020 MB`
- **Status:** `AVAILABLE` | **Usability:** `READY` | **Rows / Features:** `36`
- **CRS / Encoding:** `utf-8 (conf=1.00)` | **Max Null %:** `0.0`

**Schema** — Rows/Features: `36`, Columns: `11`

| Column Name | Dtype | Null % | Sample Non-Null Values |
| :--- | :--- | :---: | :--- |
| `Cancer code` | `int64` | 0.00% | `40`, `1`, `2` |
| `ICD code` | `str` | 0.00% | `C00-97/C44`, `C00-06`, `C07-08` |
| `Country` | `int64` | 0.00% | `818` |
| `Label` | `str` | 0.00% | `All cancers excl. non-melanoma skin cancer`, `Lip, oral cavity`, `Salivary glands` |
| `Sex` | `int64` | 0.00% | `0` |
| `1-year` | `int64` | 0.00% | `88625`, `1124`, `256` |
| `*Prop. (1-year)` | `float64` | 0.00% | `76.1`, `0.96`, `0.22` |
| `3-year` | `int64` | 0.00% | `218555`, `2867`, `693` |
| `*Prop. (3-year)` | `float64` | 0.00% | `187.5`, `2.5`, `0.59` |
| `5-year` | `int64` | 0.00% | `315593`, `4237`, `1062` |
| `*Prop. (5-year)` | `float64` | 0.00% | `270.8`, `3.6`, `0.91` |

#### File: `data/raw/globocan/dataset-prevalence-females-in-2024-egypt.csv`
- **Format:** `CSV` | **Size:** `0.0019 MB`
- **Status:** `AVAILABLE` | **Usability:** `READY` | **Rows / Features:** `33`
- **CRS / Encoding:** `utf-8 (conf=1.00)` | **Max Null %:** `0.0`

**Schema** — Rows/Features: `33`, Columns: `11`

| Column Name | Dtype | Null % | Sample Non-Null Values |
| :--- | :--- | :---: | :--- |
| `Cancer code` | `int64` | 0.00% | `40`, `1`, `2` |
| `ICD code` | `str` | 0.00% | `C00-97/C44`, `C00-06`, `C07-08` |
| `Country` | `int64` | 0.00% | `818` |
| `Label` | `str` | 0.00% | `All cancers excl. non-melanoma skin cancer`, `Lip, oral cavity`, `Salivary glands` |
| `Sex` | `int64` | 0.00% | `2` |
| `1-year` | `int64` | 0.00% | `47167`, `472`, `140` |
| `*Prop. (1-year)` | `float64` | 0.00% | `81.8`, `0.82`, `0.24` |
| `3-year` | `int64` | 0.00% | `120308`, `1229`, `390` |
| `*Prop. (3-year)` | `float64` | 0.00% | `208.5`, `2.1`, `0.68` |
| `5-year` | `int64` | 0.00% | `176418`, `1837`, `616` |
| `*Prop. (5-year)` | `float64` | 0.00% | `305.8`, `3.2`, `1.1` |

#### File: `data/raw/globocan/dataset-prevalence-males-in-2024-egypt.csv`
- **Format:** `CSV` | **Size:** `0.0017 MB`
- **Status:** `AVAILABLE` | **Usability:** `READY` | **Rows / Features:** `30`
- **CRS / Encoding:** `utf-8 (conf=1.00)` | **Max Null %:** `0.0`

**Schema** — Rows/Features: `30`, Columns: `11`

| Column Name | Dtype | Null % | Sample Non-Null Values |
| :--- | :--- | :---: | :--- |
| `Cancer code` | `int64` | 0.00% | `40`, `1`, `2` |
| `ICD code` | `str` | 0.00% | `C00-97/C44`, `C00-06`, `C07-08` |
| `Country` | `int64` | 0.00% | `818` |
| `Label` | `str` | 0.00% | `All cancers excl. non-melanoma skin cancer`, `Lip, oral cavity`, `Salivary glands` |
| `Sex` | `int64` | 0.00% | `1` |
| `1-year` | `int64` | 0.00% | `41458`, `652`, `116` |
| `*Prop. (1-year)` | `float64` | 0.00% | `70.5`, `1.1`, `0.2` |
| `3-year` | `int64` | 0.00% | `98247`, `1638`, `303` |
| `*Prop. (3-year)` | `float64` | 0.00% | `167.0`, `2.8`, `0.51` |
| `5-year` | `int64` | 0.00% | `139175`, `2400`, `446` |
| `*Prop. (5-year)` | `float64` | 0.00% | `236.5`, `4.1`, `0.76` |

### Bucket: `admin_boundaries`
- **Role:** Core Geospatial (Master governorate polygons for spatial joins & UTM 36N projection)
- **Geographic Level:** Governorate (Admin 1 — 27 Governorates)
- **Provenance Rule:** Must verify CRS, repair invalid geometries, standardize to 27 governorates, and reproject to EPSG:32636 before metric distance/area calculations.

#### File: `data/raw/admin_boundaries/gadm41_EGY_1.json`
- **Format:** `JSON` | **Size:** `0.1200 MB`
- **Status:** `AVAILABLE` | **Usability:** `READY` | **Rows / Features:** `27`
- **CRS / Encoding:** `EPSG:4326` | **Max Null %:** `0.0`
- **Warnings / Findings:**
  - JSON file is a GeoJSON FeatureCollection; inspecting as vector layer.
  - [gadm41_EGY_1] Geographic CRS (EPSG:4326) uses degrees; MUST reproject to EPSG:32636 before computing metric distances or areas (Rule 4).

**Sheet / Layer: `gadm41_EGY_1`** — Rows/Features: `27`, Columns: `11`
- **CRS:** `EPSG:4326` | **Geometry Types:** `['MultiPolygon']` | **Invalid Geometries:** `0` | **Bounds:** `[24.6981, 21.7254, 36.2487, 31.6674]`

| Column Name | Dtype | Null % | Sample Non-Null Values |
| :--- | :--- | :---: | :--- |
| `GID_1` | `str` | 0.00% | `EGY.1_1`, `EGY.2_1`, `EGY.3_1` |
| `GID_0` | `str` | 0.00% | `EGY` |
| `COUNTRY` | `str` | 0.00% | `Egypt` |
| `NAME_1` | `str` | 0.00% | `AdDaqahliyah`, `AlBahralAhmar`, `AlBuhayrah` |
| `VARNAME_1` | `str` | 0.00% | `AlDaqahliyah/Dacahlia/Dagahlia/`, `MarRojo/MarVermelho/MerRouge/`, `Beheira/Behera/ElBuhayra/Béhéra` |
| `NL_NAME_1` | `str` | 0.00% | `الدقهلية`, `محافظةالبحرالأحمر`, `البحيرة` |
| `TYPE_1` | `str` | 0.00% | `Muhafazah` |
| `ENGTYPE_1` | `str` | 0.00% | `Governorate` |
| `CC_1` | `str` | 0.00% | `NA` |
| `HASC_1` | `str` | 0.00% | `EG.DQ`, `EG.BA`, `EG.BH` |
| `ISO_1` | `str` | 0.00% | `EG-DK`, `EG-BA`, `EG-BH` |

### Bucket: `worldpop`
- **Role:** Spatial Accessibility Modeling (Required for Task 03)
- **Geographic Level:** Gridded Population Raster (~100m / 1km)
- **Provenance Rule:** Inspect metadata only; never load full GeoTIFF raster into RAM. Use windowed/chunked reading (rasterio.windows) during spatial modeling.

#### File: `data/raw/worldpop/egy_pop_2025_CN_1km_R2025A_UA_v1.tif`
- **Format:** `TIF` | **Size:** `0.7086 MB`
- **Status:** `AVAILABLE` | **Usability:** `READY` | **Rows / Features:** `1464x1160 px (1 band)`
- **CRS / Encoding:** `EPSG:4326` | **Max Null %:** `N/A`
- **Warnings / Findings:**
  - Raster CRS is geographic (EPSG:4326); use windowed/zonal processing and metric reprojection (EPSG:32636) for distance calculations.
- **Raster Metadata (Metadata-Only Inspection — Zero Array Load):**
  - Dimensions: `1464 x 1160` px | Bands: `1` | Dtypes: `['float32']`
  - CRS: `EPSG:4326` | Pixel Resolution: `[0.00833333, 0.00833333]` | NoData: `-99999.0` | Compression: `Compression.lzw`
  - Bounds: `[24.699999, 22.0, 36.899999, 31.666667]`

### Bucket: `oncology_centers`
- **Role:** Core Geospatial (Verified oncology treatment centers inside Egypt)
- **Geographic Level:** Facility (Point Coordinates)
- **Provenance Rule:** Only verified real facilities with validated coordinates inside Egypt. Zero fabricated coordinates permitted.

#### File: `data/raw/oncology_centers/oncology_centers_egypt.csv`
- **Format:** `CSV` | **Size:** `0.0135 MB`
- **Status:** `AVAILABLE` | **Usability:** `READY` | **Rows / Features:** `28`
- **CRS / Encoding:** `utf-8 (conf=0.93)` | **Max Null %:** `32.14`

**Schema** — Rows/Features: `28`, Columns: `16`

| Column Name | Dtype | Null % | Sample Non-Null Values |
| :--- | :--- | :---: | :--- |
| `facility_id` | `str` | 0.00% | `ONC_EG_001`, `ONC_EG_002`, `ONC_EG_003` |
| `name_ar` | `str` | 0.00% | `المستشفى الرئيسي الجامعي (الميري) - الإسكندرية`, `مستشفى أيادي المستقبل لعلاج الأورام`, `مركز أورام أسوان` |
| `name_en` | `str` | 0.00% | `Alexandria Main University Hospital (El-Miri) Oncology`, `Ayadi Al-Mostakbal Oncology Center`, `Aswan Oncology Center` |
| `affiliation` | `str` | 0.00% | `University`, `NGO`, `MOHP_SMC` |
| `patient_scope` | `str` | 0.00% | `All`, `Pediatric`, `Women_Breast` |
| `governorate_ar` | `str` | 0.00% | `الإسكندرية`, `أسوان`, `أسيوط` |
| `governorate_en` | `str` | 0.00% | `Alexandria`, `Aswan`, `Asyut` |
| `city_or_district` | `str` | 32.14% | `Bab Sharq`, `Moharam Bek`, `Assiut` |
| `latitude` | `float64` | 0.00% | `31.2021277`, `31.1712365`, `24.1068137` |
| `longitude` | `float64` | 0.00% | `29.9063757`, `29.9374719`, `32.9004733` |
| `coord_precision` | `str` | 0.00% | `Exact_Building`, `Campus_Gate` |
| `has_radiotherapy` | `str` | 0.00% | `Unknown` |
| `operational_status` | `str` | 0.00% | `Active` |
| `source_url` | `str` | 0.00% | `https://www.google.com/maps/place/%D8%A7%D9%84%D9%85%D8%B...`, `https://www.google.com/maps/place/%D9%85%D8%B3%D8%AA%D8%B...`, `https://www.openstreetmap.org/node/12099138380` |
| `verified_date` | `str` | 0.00% | `2026-12-31` |
| `notes` | `str` | 0.00% | `GOOGLE_MAPS_VERIFIED (!3d/!4d pin); Alexandria University...`, `GOOGLE_MAPS_VERIFIED (!3d/!4d pin); website=ayady4040.org...`, `AUTO_FETCHED_NEEDS_REVIEW; source=osm:node/12099138380` |

### Bucket: `capmas`
- **Role:** Optional Health Capacity Context (Skip cleanly if MISSING)
- **Geographic Level:** Governorate (Admin 1 — General Healthcare Capacity)
- **Provenance Rule:** General healthcare capacity (hospitals, beds, physicians) — NOT oncology-specific unless explicitly separated in source table.

> **STATUS: MISSING** — No files currently exist in `data/raw/capmas/`.
> **Task 02 Handling:** Optional bucket — Task 02 will cleanly skip this bucket without fabricating placeholder tables.

### Bucket: `national_registry`
- **Role:** Optional Registry Sub-National Data (Skip cleanly if MISSING)
- **Geographic Level:** 5 Governorates Only (Beheira, Damietta, Minya, Sohag, Luxor)
- **Provenance Rule:** Covers 5 governorates only. Never extrapolate to remaining 22 governorates; label uncovered governorates as 'No Published Registry Data', never 0.

> **STATUS: MISSING** — No files currently exist in `data/raw/national_registry/`.
> **Task 02 Handling:** Optional bucket — Task 02 will cleanly skip this bucket without fabricating placeholder tables.

## 3. Blockers Before Task 02 (ETL & Master Governorate Standardization)

- None. All required core Task 02 inputs are available and readable.
