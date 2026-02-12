# Figure 2 — Data Sources

## Overview

Figure 2 depicts the geographic boundaries of the electricity market regions and load-serving entities (LSEs) considered in this study. The map covers the contiguous United States and delineates ten analysis regions: five Independent System Operators / Regional Transmission Organizations (ISO/RTOs) with detailed LSE-level boundaries (PJM, CAISO), three ISO/RTOs shown as aggregate footprints (ERCOT, MISO, SPP), and four state-level groupings (Southeast, Mountain West, ISO-NE, NYISO). The Northwest Power and Conservation Council (NWPCC) region is shown for geographic context.

Regions designated as "Secondary Source (EPRI)" are indicated with a diagonal hatch overlay, denoting that demand projections for those areas rely on supplementary estimates from the Electric Power Research Institute rather than direct ISO/RTO filings.

---

## Data Sources

### 1. U.S. State Boundaries

| Field | Value |
|-------|-------|
| **Source** | U.S. Census Bureau, via the `us-atlas` TopoJSON package |
| **Dataset** | `states-10m.json` (1:10m resolution) |
| **URL** | https://cdn.jsdelivr.net/npm/us-atlas@3/states-10m.json |
| **Format** | TopoJSON |
| **Projection** | NAD83 geographic coordinates (EPSG:4269), reprojected to Albers Equal-Area Conic (`d3.geoAlbers`) at render time |
| **Usage** | Basemap for all 48 contiguous states and the District of Columbia. State FIPS codes are used to assign fill colors for state-level regions (Southeast, Mountain West, ISO-NE, NYISO, NWPCC). |

### 2. Electric Retail Service Territories (PJM and CAISO LSEs)

| Field | Value |
|-------|-------|
| **Source** | Homeland Infrastructure Foundation-Level Data (HIFLD), U.S. Department of Homeland Security |
| **Dataset** | Electric Retail Service Territories |
| **URL** | `https://services3.arcgis.com/OYP7N6mAJJCyH6hd/arcgis/rest/services/Electric_Retail_Service_Territories_HIFLD/FeatureServer/0` |
| **Access method** | ArcGIS REST API (POST queries with `NAME IN (...)` filters) |
| **Format** | GeoJSON (returned via API; `f=geojson`) |
| **Coordinate system** | WGS 84 (EPSG:4326) |

**Processing steps:**
1. Individual utility service territory polygons are queried by utility name in batches of four to respect API URL-length constraints.
2. Polygons belonging to the same LSE aggregation group (e.g., all ODEC member cooperatives) are dissolved into a single geometry using Shapely's `unary_union`.
3. Dissolved geometries are simplified with a tolerance of 0.003 degrees (`preserve_topology=True`) to reduce file size for web rendering.

**LSE groupings within PJM:**

| Label | Constituent utilities |
|-------|----------------------|
| AEP | Appalachian Power Co., Ohio Power Co. |
| DOM | Virginia Electric & Power Co. |
| REC | Rappahannock Electric Coop |
| NOVEC | Northern Virginia Elec Coop |
| ODEC | Southside Electric Coop, Mecklenburg Electric Cooperative, Community Electric Coop, Choptank Electric Coop, Prince George Electric Coop, A & N Electric Coop, Powell Valley Electric Coop |
| BGE | Baltimore Gas & Electric Co. |
| ComEd | Commonwealth Edison Co. |
| PECO | PECO Energy Co. |
| PPL | PPL Electric Utilities Corp. |
| ATSI | Cleveland Electric Illum Co., Ohio Edison Co., The Toledo Edison Co. |
| APS | Monongahela Power Co., The Potomac Edison Company, West Penn Power Company |
| DAYTON | Dayton Power & Light Co. |
| PSE&G | Public Service Elec & Gas Co. |

**LSE groupings within CAISO:**

| Label | Constituent utilities |
|-------|----------------------|
| PG&E | Pacific Gas & Electric Co. |
| SCE | Southern California Edison Co. |
| SMUD | Sacramento Municipal Util Dist |
| Palo Alto | City of Palo Alto (CA) |
| SVP | City of Santa Clara (CA) |

### 3. ISO/RTO Balancing Authority Boundaries (ERCOT, MISO, SPP)

| Field | Value |
|-------|-------|
| **Source** | ArcGIS Online hosted feature service (Data Center Demand by Region layer) |
| **Dataset** | Data Center Demand by Region — FeatureServer Layer 2 |
| **URL** | `https://services1.arcgis.com/4yjifSiIG17X0gW4/ArcGIS/rest/services/Data_Center_Demand_by_Region/FeatureServer/2` |
| **Access method** | ArcGIS REST API (POST queries with `NAME LIKE '%...'` filters) |
| **Format** | GeoJSON (returned via API; `f=geojson`) |
| **Coordinate system** | WGS 84 (EPSG:4326) |

**Processing steps:**
1. Geometries are validated using Shapely's `make_valid` to correct self-intersections.
2. Multi-part geometries are unified via `unary_union` and simplified with a tolerance of 0.01 degrees.
3. A zero-width buffer (`buffer(0)`) is applied to resolve residual topology errors.
4. Interior rings (holes) are removed by reconstructing polygons from their exterior rings only, producing solid fill regions suitable for cartographic display.

### 4. State-Level Regions (defined in visualization code)

The following regions are not sourced from external shapefiles but are instead defined by mapping U.S. Census FIPS state codes to region labels directly in the D3.js rendering code (`index.html`). State boundary geometries come from Source 1 above.

| Region | States (FIPS codes) |
|--------|-------------------|
| **Southeast** | Alabama (01), Georgia (13), Florida (12), South Carolina (45), North Carolina (37), Tennessee (47) |
| **Mountain West** | Arizona (04), Nevada (32), Utah (49), Colorado (08), New Mexico (35), Wyoming (56) |
| **ISO-NE** | Connecticut (09), Maine (23), Massachusetts (25), New Hampshire (33), Rhode Island (44), Vermont (50) |
| **NYISO** | New York (36) |
| **NWPCC** | Washington (53), Oregon (41), Idaho (16), Montana (30) |

---

## Output Files

| File | Description |
|------|-------------|
| `data/regions.geojson` | Processed GeoJSON containing dissolved and simplified polygon features for PJM LSEs, CAISO LSEs, ERCOT, MISO, and SPP. Generated by `create_map.py`. |
| `figures/Figure_2/map.png` | High-resolution raster export (2x device pixel ratio, ~1400px wide). |
| `figures/Figure_2/map.pdf` | Vector-quality PDF export (A3 landscape). |

---

## Reproduction

```bash
pip install -r requirements.txt
npm install
python figures/Figure_2/create_map.py
```

To regenerate the figure without re-downloading data:

```bash
python figures/Figure_2/create_map.py --no-fetch
```
