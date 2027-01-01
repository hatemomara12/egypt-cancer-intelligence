# Executive Research Summary — Egypt Cancer Intelligence & Spatial Accessibility (Release 1)

**Date:** January 2027 | **Scope:** Epidemiological Burden & Spatial Accessibility Analytics (Non-Clinical)  
**Primary Sources:** IARC GLOBOCAN 2024 v1.0 (National), WorldPop 2025 Constrained 1km UN-Adjusted, **GADM v4.1** Admin 1 (27 Governorates), Curated Verified Oncology Centers (`28` active facilities across `20` governorates)

---

## 1. Research Gap & Core Questions Addressed

Public health planning for oncology care in Egypt faces two structural data challenges: (1) published national cancer estimates (IARC GLOBOCAN) cannot be disaggregated by governorate, while Egypt's National Cancer Registry covers only 5 of 27 governorates; and (2) there has been no open, reproducible geospatial benchmark linking high-resolution gridded population estimates with spatially validated oncology centers across all 27 governorates.

Release 1 answers three foundational, non-clinical questions under a strict **Zero Fabrication & Strict Source Separation** engineering standard:
1. **National Burden Profile:** Which cancer sites drive estimated incidence, mortality, 5-year prevalence, and exploratory mortality-to-incidence ratios (`MIR`) in Egypt across sex strata?
2. **Approximate Geographic Accessibility:** How close are Egypt's estimated `117.5M` residents (WorldPop 2025) to the nearest active general adult oncology center, and which governorates experience the largest distance gaps or cross-governorate reliance?
3. **Sub-National Registry Transparency:** Where does published sub-national cancer registry coverage exist versus where must gaps be reported transparently as `No Published Registry Data` (`NULL`, never `0`)?

---

## 2. National Cancer Burden Headline Findings (IARC GLOBOCAN 2024 v1.0)

*All figures below are national-level statistical estimates (`geographic_level = 'National'`) reconciled with **`0` residual** between the declared aggregate row (`CAN_040`) and the sum of individual cancer sites (`35` both-sexes sites, `29` male, `32` female), guaranteeing zero double-counting.*

| Sex Stratum | New Cases (Incidence) | Incidence ASR (World) | Deaths (Mortality) | Mortality ASR (World) | 5-Year Prevalence | Exploratory MIR |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| **Both Sexes** | **135,938** | 136.1 | **80,244** | 82.1 | **315,593** | 0.5903 |
| **Males** | 66,699 | 144.8 | 44,653 | 98.4 | 139,175 | 0.6695 |
| **Females** | 69,239 | 131.5 | 35,591 | 68.9 | 176,418 | 0.5140 |

- **Leading Cancer Sites (Both Sexes — Individual Sites Only):**
  - **By Incidence:** **Breast** (`26,052`, `19.16%`), **Liver & intrahepatic bile ducts** (`23,287`, `17.13%`), **Non-Hodgkin lymphoma** (`11,677`, `8.59%`), **Bladder** (`10,579`, `7.78%`), and **Trachea, bronchus & lung** (`6,996`, `5.15%`). Together, these top 5 sites account for **`57.8%`** of national incidence.
  - **By Mortality:** **Liver & intrahepatic bile ducts** is the #1 driver of estimated cancer deaths (**`21,018`**, **`26.19%`** of all cancer deaths), followed by **Breast** (`9,717`, `12.11%`), **Bladder** (`5,866`, `7.31%`), **Lung** (`5,566`, `6.94%`), and **Non-Hodgkin lymphoma** (`4,538`, `5.66%`).
- **Distinct Sex Divergence:** In **Females**, Breast cancer dominates incidence (`26,052`, `37.6%` of female cancers), followed by Liver (`5,603`, `8.1%`) and Non-Hodgkin lymphoma (`5,272`, `7.6%`). In **Males**, Liver (`17,684`, `26.5%`), Bladder (`8,054`, `12.1%`), and Non-Hodgkin lymphoma (`6,405`, `9.6%`) lead incidence.
- **Exploratory MIR & `CAN_038` Flag:** Excluding unspecified sites, the highest exploratory MIR values occur in **Pancreas** (`0.9458`), **Oesophagus** (`0.9132`), **Liver** (`0.9026`), and **Brain/CNS** (`0.8767`). **`CAN_038` (Unspecified sites, `C76-80+C96-97`)** yields `MIR > 1.0` across all sex strata (`1.0021` Both sexes, `1.0027` Males, `1.0015` Females) because vital-registration death certificates assign slightly more ill-defined/metastatic deaths to unspecified sites than modeled site-level incidence. Per Release 1 rules, this value is preserved unclamped and explicitly flagged `EXCEEDS_ONE_REVIEW`. *MIR is framed strictly as an exploratory descriptive proxy, not direct patient survival.*

---

## 3. Spatial Accessibility Findings (WorldPop 2025 & 28 Verified Centers)

All spatial calculations were performed strictly in metric meters in **`EPSG:32636` (WGS 84 / UTM Zone 36N)** by streaming `egy_pop_2025_CN_1km_R2025A_UA_v1.tif` across `9` tiled raster blocks (`121,982` populated 1km cells; `117,498,106` total residents; **`99.827%`** assigned directly within GADM v4.1 polygons, **`0.163%`** coastal-snapped `<= 2.5 km`, and `0.010%` / `11,312` residents unassigned `> 2.5 km`).

### National Headline Accessibility (Primary `general_adult` Cohort — `25` Active Centers)
- **Population-Weighted Mean Straight-Line Distance:** **`22.41 km`** | **Median (P50):** **`15.80 km`** | **P90:** **`44.05 km`**
- **Within `<= 30 km`:** **`78.57%`** of residents | **Over `> 30 km`:** `21.43%`
- **Long-Distance Burden:** **`4,089,855` residents (`3.48%`)** live **`> 60 km`** from the nearest active general adult oncology center, and **`1,893,600` residents (`1.61%`)** live **`> 100 km`** away.

### Underserved Governorates & Cross-Governorate Reliance
- **Top 5 by Population-Weighted Mean Distance** (all 5 are Frontier governorates with `0` local general oncology centers):
  1. **Matrouh** (`254.98 km`, `99.9% > 60 km`; `99.6%` nearest to Alexandria El-Miri)
  2. **New Valley** (`234.67 km`, `98.6% > 60 km`; `307,064` residents cleanly isolated in Western Desert oases under GADM v4.1; `42.6%` nearest to Sohag)
  3. **South Sinai** (`223.14 km`, `100.0% > 60 km`)
  4. **Red Sea** (`165.68 km`, `100.0% > 60 km`; `82.9%` nearest to Qena)
  5. **North Sinai** (`137.20 km`, `91.1% > 60 km`; `92.7%` nearest to Port Said Al-Tadamon)
- **Top 5 by Absolute Residents `> 60 km`:** **Suez** (`852,655`, `95.7%`), **Aswan** (`663,410`, `35.9%` — large geographic footprint despite 1 local center), **Matrouh** (`591,470`, `99.9%`), **North Sinai** (`518,147`, `91.1%`), and **Red Sea** (`437,891`, `100.0%`).
- **Cross-Governorate Reliance:** All **`7` governorates with `0` local general oncology centers** (Matrouh, New Valley, South Sinai, Red Sea, North Sinai, Suez, and Qalyubia) depend on neighboring governorates—with **Qalyubia** (`6.85M` pop, `15.59 km` mean) relying heavily on Cairo's Al-Salam Oncology Center (`41.8%` share) and **Suez** (`891k` pop) relying almost entirely on Ismailia (`98.7%`).
- **3-Cohort Sensitivity Comparison:** Excluding the single private facility (`Alfa Cure`) raises the national mean only modestly to **`22.59 km`** (`+0.18 km`; Giza `+1.15 km`, Qalyubia `+1.05 km`). Adding specialized breast cancer hubs (`Baheya` Haram & Sheikh Zayed, `27` centers) lowers the national mean to **`22.32 km`** (`-0.09 km`; Giza `-0.86 km`).

---

## 4. Transparent Methodological Limitations & Data Hygiene Notes

1. **Straight-Line Euclidean Proxy (`EPSG:32636`):** Reported distances represent a **lower-bound approximate geographic accessibility indicator**, NOT road driving distance, transit time, wait time, capacity, or clinical quality. For example, straight-line geometry pairs `55.1%` of **South Sinai** residents with Qena across the Red Sea/Gulf of Suez (`223.14 km`), whereas actual road travel routes north around the Gulf toward Suez/Ismailia/Cairo and is substantially longer.
2. **Admin 1 Boundary Upgrade (`geoBoundaries` -> `GADM v4.1`):** Early pre-mart diagnostics revealed that `geoBoundaries-EGY-ADM1.geojson`'s generalized eastern New Valley border overlapped Nile Valley west-bank pixels (`2.36M` assigned residents; `82.3%` overlap). Upgrading to **GADM v4.1** (`gadm41_EGY_1.json`) eliminated that overlap cleanly, bringing **New Valley (`EG-WAD`)** to an accurate **`307,064` residents** and **`234.67 km`** mean distance (`98.6% > 60 km`) without any manual data overriding.
3. **Facility Spatial Validation (`ONC_EG_007` & `ONC_EG_022`):** All 28 curated centers passed bounding-box, within-Egypt containment, schema, and proximity (`min = 673.5 m >= 50 m`) checks. Under GADM v4.1, **27 of 28** centers fall `0.0 m` inside their exact governorate polygon—including **`ONC_EG_007` (Al-Salam Oncology Center)** now matching Cairo (`EG-C`) cleanly. **`ONC_EG_022` (Shefaa Al-Orman Oncology Hospital, New Thebes)**, officially in Luxor (`EG-LX`), falls `1,631.9 m` north of GADM's post-2009 Luxor–Qena desert line and is retained under Luxor within the approved `<= 2.0 km` border-generalization tolerance. `has_radiotherapy` remains `Unknown` pending direct facility verification.
4. **5-vs-22 National Registry Gap & Skipped Optional Sources:** Because no unauthenticated direct machine-readable tables exist publicly for `CAPMAS` health services or the 2022–2024 `Egypt National Cancer Registry` (5 governorates: Beheira, Damietta, Minya, Sohag, Luxor), both optional buckets were cleanly skipped without fabrication. The 27-governorate registry coverage layer operates in `COVERAGE_ONLY` mode, labeling the 22 uncovered governorates `No_Published_Registry_Data` with strictly `NULL` (never `0`) metrics.

---

## 5. Roadmap Preview — Release 2 (Safe Medical Report AI & Grounded RAG Assistant)

Release 1 delivers zero clinical diagnosis, staging, or treatment recommendations. Building on this verified epidemiological and geospatial foundation, **Release 2** will explore an isolated, safety-first **Grounded Medical Report Explanation Assistant** designed strictly for patient literacy and navigation:
- **Synthetic-Only Evaluation Corpus:** Curated synthetic bilingual (Arabic/English) pathology and radiology summary templates (zero real patient PHI).
- **Grounded Retrieval-Augmented Generation (RAG):** Citations strictly anchored to peer-reviewed oncology glossaries and Egypt's verified 28-center navigation directory (`fact_oncology_centers.parquet`).
- **Automated Clinical Safety Benchmark:** Red-team test suite enforcing mandatory refusal of diagnosis, staging, or medication prescribing, hallucination detection, and clear escalation prompts to licensed oncologists.
