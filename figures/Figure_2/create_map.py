#!/usr/bin/env python3
"""
Figure 2: US Data Center Analysis Regions Map

Generates an interactive D3.js map of US ISO/RTO regions and LSE territories,
then exports it as PNG and PDF.

Usage:
    python create_map.py              # fetch data (if needed), serve, and export
    python create_map.py --no-fetch   # skip data fetch, use existing data/regions.geojson

Outputs:
    figures/Figure_2/map.png
    figures/Figure_2/map.pdf

Requirements:
    pip install requests geopandas shapely
    npm install  (from repo root, for puppeteer)
"""

import argparse
import json
import os
import shutil
import subprocess
import sys
import threading
import time
from http.server import HTTPServer, SimpleHTTPRequestHandler
from pathlib import Path

# ── Paths ────────────────────────────────────────────────────────────
SCRIPT_DIR = Path(__file__).resolve().parent          # figures/Figure_2/
REPO_ROOT = SCRIPT_DIR.parent.parent                  # repo root
DATA_DIR = REPO_ROOT / "data"
REGIONS_FILE = DATA_DIR / "regions.geojson"
HTML_FILE = SCRIPT_DIR / "index.html"
OUTPUT_DIR = SCRIPT_DIR
EXPORT_SCRIPT = SCRIPT_DIR / "_export.js"

PORT = 8765  # local server port for rendering


# ═════════════════════════════════════════════════════════════════════
# STEP 1: Fetch and build regions.geojson
# ═════════════════════════════════════════════════════════════════════
def fetch_data():
    """Download PJM/CAISO LSE territories + ERCOT/MISO/SPP BA boundaries
    and write a single simplified regions.geojson to data/."""
    import requests
    import geopandas as gpd
    from shapely.ops import unary_union
    from shapely.geometry import Polygon, MultiPolygon, mapping
    from shapely.validation import make_valid

    DATA_DIR.mkdir(parents=True, exist_ok=True)

    # ── ArcGIS helpers ───────────────────────────────────────────
    RETAIL_URL = (
        "https://services3.arcgis.com/OYP7N6mAJJCyH6hd/arcgis/rest/services/"
        "Electric_Retail_Service_Territories_HIFLD/FeatureServer/0/query"
    )
    ISO_URL = (
        "https://services1.arcgis.com/4yjifSiIG17X0gW4/ArcGIS/rest/services/"
        "Data_Center_Demand_by_Region/FeatureServer/2/query"
    )

    def query_arcgis(url, where, out_fields="*", max_records=2000):
        all_features = []
        offset = 0
        while True:
            payload = {
                "where": where, "outFields": out_fields, "f": "geojson",
                "resultOffset": offset, "resultRecordCount": max_records,
                "returnGeometry": "true", "outSR": "4326",
            }
            r = requests.post(url, data=payload, timeout=180)
            r.raise_for_status()
            data = r.json()
            if "error" in data:
                print(f"  ArcGIS error: {data['error']}")
                break
            feats = data.get("features", [])
            if not feats:
                break
            all_features.extend(feats)
            print(f"  ... {len(all_features)} features")
            exceeded = data.get("exceededTransferLimit", False)
            if not exceeded and len(feats) < max_records:
                break
            offset += len(feats)
            time.sleep(0.3)
        return {"type": "FeatureCollection", "features": all_features}

    def to_gdf(geojson_dict):
        gdf = gpd.GeoDataFrame.from_features(geojson_dict["features"], crs="EPSG:4326")
        return gdf[gdf.geometry.notna() & gdf.geom_type.isin(["Polygon", "MultiPolygon"])].copy()

    # ── PJM / CAISO LSE definitions ──────────────────────────────
    PJM_AGG = {
        "AEP":    ["APPALACHIAN POWER CO", "OHIO POWER CO"],
        "DOM":    ["VIRGINIA ELECTRIC & POWER CO"],
        "REC":    ["RAPPAHANNOCK ELECTRIC COOP"],
        "NOVEC":  ["NORTHERN VIRGINIA ELEC COOP"],
        "ODEC":   ["SOUTHSIDE ELECTRIC COOP, INC", "MECKLENBURG ELECTRIC COOPERATIVE",
                   "COMMUNITY ELECTRIC COOP", "CHOPTANK ELECTRIC COOP, INC",
                   "PRINCE GEORGE ELECTRIC COOP", "A & N ELECTRIC COOP",
                   "POWELL VALLEY ELECTRIC COOP"],
        "BGE":    ["BALTIMORE GAS & ELECTRIC CO"],
        "ComEd":  ["COMMONWEALTH EDISON CO"],
        "PECO":   ["PECO ENERGY CO"],
        "PPL":    ["PPL ELECTRIC UTILITIES CORP"],
        "ATSI":   ["CLEVELAND ELECTRIC ILLUM CO", "OHIO EDISON CO", "THE TOLEDO EDISON CO"],
        "APS":    ["MONONGAHELA POWER CO", "THE POTOMAC EDISON COMPANY", "POTOMAC EDISON CO",
                   "WEST PENN POWER COMPANY", "WEST PENN POWER CO"],
        "DAYTON": ["DAYTON POWER & LIGHT CO"],
        "PSE&G":  ["PUBLIC SERVICE ELEC & GAS CO"],
    }
    CAISO_AGG = {
        "PG&E":      ["PACIFIC GAS & ELECTRIC CO."],
        "SCE":       ["SOUTHERN CALIFORNIA EDISON CO"],
        "SMUD":      ["SACRAMENTO MUNICIPAL UTIL DIST"],
        "Palo Alto": ["CITY OF PALO ALTO - (CA)"],
        "SVP":       ["CITY OF SANTA CLARA - (CA)"],
    }

    ALL_RETAIL_NAMES = []
    for members in list(PJM_AGG.values()) + list(CAISO_AGG.values()):
        ALL_RETAIL_NAMES.extend(members)
    ALL_RETAIL_NAMES = list(dict.fromkeys(ALL_RETAIL_NAMES))

    # ── Fetch retail LSE polygons ────────────────────────────────
    print("Fetching PJM + CAISO retail territories...")
    all_retail_features = []
    batch_size = 4
    for i in range(0, len(ALL_RETAIL_NAMES), batch_size):
        batch = ALL_RETAIL_NAMES[i:i+batch_size]
        escaped = [n.replace("'", "''") for n in batch]
        where = "NAME IN ('" + "','".join(escaped) + "')"
        result = query_arcgis(RETAIL_URL, where, out_fields="NAME,CNTRL_AREA")
        all_retail_features.extend(result["features"])
        time.sleep(0.5)
    print(f"  Total retail: {len(all_retail_features)}")

    # ── Fetch ISO BA boundaries ──────────────────────────────────
    print("Fetching ERCOT, MISO, SPP boundaries...")
    miso_spp = query_arcgis(
        ISO_URL,
        "NAME LIKE '%MIDCONTINENT%' OR NAME LIKE '%SOUTHWEST POWER%'",
        out_fields="NAME",
    )
    ercot = query_arcgis(
        ISO_URL,
        "NAME LIKE '%ELECTRIC RELIABILITY COUNCIL%'",
        out_fields="NAME",
    )

    # ── Build output features ────────────────────────────────────
    print("Dissolving and simplifying...")
    retail_gdf = to_gdf({"type": "FeatureCollection", "features": all_retail_features})
    retail_gdf["_name_upper"] = retail_gdf["NAME"].str.strip().str.upper()

    output_features = []

    def dissolve_retail(name_list, label, group):
        names_upper = [n.strip().upper() for n in name_list]
        sub = retail_gdf[retail_gdf["_name_upper"].isin(names_upper)]
        if sub.empty:
            print(f"  WARNING: No polygons for {label}")
            return
        merged = unary_union(sub.geometry).simplify(0.003, preserve_topology=True)
        output_features.append({
            "type": "Feature",
            "properties": {"label": label, "group": group},
            "geometry": mapping(merged),
        })
        print(f"  {group}/{label}: OK")

    for label, members in PJM_AGG.items():
        dissolve_retail(members, label, "PJM")
    for label, members in CAISO_AGG.items():
        dissolve_retail(members, label, "CAISO")

    # BA boundaries
    name_map = {
        "MIDCONTINENT INDEPENDENT TRANSMISSION SYSTEM OPERATOR, INC..": "MISO",
        "SOUTHWEST POWER POOL": "SPP",
        "ELECTRIC RELIABILITY COUNCIL OF TEXAS, INC.": "ERCOT",
    }
    for src in [miso_spp, ercot]:
        gdf = to_gdf(src)
        for _, row in gdf.iterrows():
            label = name_map.get(row.get("NAME", ""), row.get("NAME", "Unknown"))
            geom = make_valid(row.geometry)
            geom = unary_union(geom).simplify(0.01, preserve_topology=True).buffer(0)
            # Remove holes for cleaner rendering
            if geom.geom_type == "MultiPolygon":
                geom = MultiPolygon([Polygon(p.exterior) for p in geom.geoms])
            elif geom.geom_type == "Polygon":
                geom = Polygon(geom.exterior)
            output_features.append({
                "type": "Feature",
                "properties": {"label": label, "group": label},
                "geometry": mapping(geom),
            })
            print(f"  {label}: OK")

    # ── Write ────────────────────────────────────────────────────
    output = {"type": "FeatureCollection", "features": output_features}
    with open(REGIONS_FILE, "w") as f:
        json.dump(output, f)
    print(f"\nSaved {REGIONS_FILE} ({REGIONS_FILE.stat().st_size / 1024:.0f} KB, {len(output_features)} features)")


# ═════════════════════════════════════════════════════════════════════
# STEP 2: Serve HTML + export via Puppeteer
# ═════════════════════════════════════════════════════════════════════
class QuietHandler(SimpleHTTPRequestHandler):
    """Suppress request logs."""
    def log_message(self, *args):
        pass

def serve_and_export():
    """Start a local HTTP server in the figure directory and run Puppeteer to export."""
    # Symlink data/regions.geojson into figures/Figure_2/ so the HTML can load it
    link_path = SCRIPT_DIR / "regions.geojson"
    if link_path.exists() or link_path.is_symlink():
        link_path.unlink()
    link_path.symlink_to(REGIONS_FILE)

    # Start server
    os.chdir(SCRIPT_DIR)
    server = HTTPServer(("127.0.0.1", PORT), QuietHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    print(f"Serving on http://127.0.0.1:{PORT}")

    # Give server a moment
    time.sleep(0.5)

    # Run puppeteer export
    print("Exporting PNG and PDF...")
    result = subprocess.run(
        ["node", str(EXPORT_SCRIPT)],
        cwd=str(REPO_ROOT),
        capture_output=True, text=True,
    )
    if result.returncode != 0:
        print("Export failed:")
        print(result.stderr)
        sys.exit(1)
    print(result.stdout.strip())

    server.shutdown()

    # Clean up symlink
    if link_path.is_symlink():
        link_path.unlink()

    print(f"\nOutputs:")
    print(f"  {OUTPUT_DIR / 'map.png'}")
    print(f"  {OUTPUT_DIR / 'map.pdf'}")


# ═════════════════════════════════════════════════════════════════════
# Main
# ═════════════════════════════════════════════════════════════════════
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Generate Figure 2: US Data Center Regions Map")
    parser.add_argument("--no-fetch", action="store_true",
                        help="Skip data download, use existing data/regions.geojson")
    args = parser.parse_args()

    if not args.no_fetch or not REGIONS_FILE.exists():
        print("=" * 60)
        print("STEP 1: Fetching region data")
        print("=" * 60)
        fetch_data()
    else:
        print(f"Using existing {REGIONS_FILE}")

    print("\n" + "=" * 60)
    print("STEP 2: Rendering and exporting map")
    print("=" * 60)
    serve_and_export()
