# Oncology Centers Spatial & Schema Validation Report

- **Validation Timestamp (UTC):** `2027-01-01 15:52:59 UTC`
- **Source CSV:** `data/raw/oncology_centers/oncology_centers_egypt.csv`
- **Total Facilities Evaluated:** `28`
- **Overall Result:** **PASSED WITH WARNINGS** (`0` hard errors, `1` warnings)
- **Approved Border-Generalization Tolerance (Check 3):** `<= 2000 m` (`2.0 km` in `EPSG:32636`)

## 1. Five-Check Summary

| Check | Rule | Hard Errors | Warnings | Status |
| :--- | :--- | :---: | :---: | :--- |
| Check 1 — Bounding Box | lat in [22.0, 31.7], lon in [24.7, 36.9] | 0 | 0 | **PASS** |
| Check 2 — Within-Egypt Polygon | Point within standardized Egypt Admin 1 polygons | 0 | 0 | **PASS** |
| Check 3 — Governorate Match | Polygon gov_pcode matches declared gov_pcode (<= 2000m border tolerance) | 0 | 1 | **PASS (WITH WARNING)** |
| Check 4 — Near-Duplicate Proximity | Pairwise distance >= 50 m in EPSG:32636 | 0 | 0 | **PASS** |
| Check 5 — Schema & Null Integrity | Required cols, unique ID, allowed enums, 0 critical nulls, AR/EN gov agreement | 0 | 0 | **PASS** |

- **Minimum Pairwise Distance (`EPSG:32636`):** `673.5 m` between `ONC_EG_008` and `ONC_EG_010` (Near-duplicate threshold: `< 50 m`).

## 2. Logged Issues & Warnings

| Severity | Check | Facility ID | Facility Name (EN) | Detail |
| :--- | :--- | :--- | :--- | :--- |
| **WARNING** | Check 3 (Border-Generalization Warning) | `ONC_EG_022` | Shefaa Al-Orman Oncology Hospital (Tiba, Luxor) | Declared gov_pcode='EG-LX', containing GADM v4.1 polygon='EG-KN' (Qena); distance to declared governorate border is 1631.9 m (<= 2000 m approved tolerance; kept as 'EG-LX'). |

## 3. Facility Coverage by Governorate

- **Governorates with >= 1 Verified Facility:** `20` / `27`
