# Assam-Flood-Hazard-Mapping-2026
# Flood Hazard Mapping of Assam (2026) using Sentinel-1 SAR and Google Earth Engine

## Overview

This project presents a Google Earth Engine (GEE) workflow for mapping flood hazards across Assam, India, using Sentinel-1 SAR imagery. The workflow detects newly inundated areas by comparing pre-flood and post-flood backscatter and generates a five-level flood hazard map.

## Objectives

- Detect flood inundation using Sentinel-1 SAR imagery
- Remove permanent water bodies using the JRC Global Surface Water dataset
- Generate a Flood Hazard Map with five hazard classes
- Calculate flood area statistics
- Export flood products for GIS analysis

---

## Study Area

Assam, India

---

## Datasets

| Dataset | Source |
|---------|--------|
| Sentinel-1 GRD (VH) | Copernicus |
| JRC Global Surface Water v1.4 | European Commission |
| FAO GAUL Administrative Boundaries | FAO |

---

## Methodology

1. Define Assam boundary
2. Collect Sentinel-1 pre-flood imagery
3. Collect Sentinel-1 post-flood imagery
4. Apply median speckle filtering
5. Extract water using VH threshold
6. Remove permanent water using JRC dataset
7. Calculate VH backscatter difference
8. Classify flood hazard into five classes
9. Calculate area statistics
10. Export raster and CSV outputs

---

## Flood Hazard Classes

| Class | Description |
|--------|-------------|
| 1 | Very Low |
| 2 | Low |
| 3 | Moderate |
| 4 | High |
| 5 | Very High |

---

## Outputs

- Pre-flood SAR image
- Post-flood SAR image
- Water mask
- Flood hazard map
- Flood area statistics (CSV)

---

## Software

- Google Earth Engine
- JavaScript API
- ArcGIS/QGIS (optional)

---

## Author

**Aditya Pal**

Department of Geography
(VISVA-BHARATI)
