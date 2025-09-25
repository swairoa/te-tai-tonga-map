#!/usr/bin/env python3
"""
make_te_tai_tonga_map.py

Overlay New Zealand general electorates with Stats NZ SA2 and Territorial Authority (TA) boundaries,
optionally clipped to the Te Tai Tonga Māori electorate, and export both a static PNG and an interactive HTML map.

USAGE (example):
    python make_te_tai_tonga_map.py \
        --general_electorates /path/to/General_Electorates.shp \
        --maori_electorates /path/to/Maori_Electorates.shp \
        --sa2 /path/to/SA2_2023.shp \
        --ta  /path/to/TA_2023.shp \
        --output_dir ./outputs \
        --clip_to_te_tai_tonga

Notes:
- All inputs can be ESRI Shapefiles or GeoPackage layers; pass the path to the layer (for GPKG use "file.gpkg|layer=layer_name").
- CRS are auto-detected; the script will reproject everything to NZTM2000 (EPSG:2193) for clean overlays.
- If --clip_to_te_tai_tonga is provided, only the area inside the Te Tai Tonga Māori electorate is kept.
- If you also want to color SA2 by a demographic value (e.g., Māori %), prepare a CSV with two columns: "SA22023_V1_00" and "value".
  Then pass: --sa2_csv /path/to/sa2_values.csv and the script will join and color.
"""

import argparse
import os
import sys
from pathlib import Path

import matplotlib.pyplot as plt

# Defer heavy imports; show a useful error if missing
try:
    import geopandas as gpd
except ImportError as e:
    sys.stderr.write("This script requires GeoPandas. Install with: pip install geopandas shapely pyproj fiona\n")
    raise

try:
    import folium
except ImportError:
    folium = None  # Interactive output becomes optional

NZTM = "EPSG:2193"   # NZ Transverse Mercator 2000
WGS84 = "EPSG:4326"  # For web (Folium)

def read_vector(path: str) -> gpd.GeoDataFrame:
    """Read a vector dataset (Shapefile or GPKG layer)."""
    if "|layer=" in path:  # geopackage layer syntax
        file_path, layer_part = path.split("|layer=")
        return gpd.read_file(file_path, layer=layer_part)
    return gpd.read_file(path)

def ensure_crs(gdf: gpd.GeoDataFrame, crs: str) -> gpd.GeoDataFrame:
    if gdf.crs is None:
        raise ValueError("One of your files has no CRS set. Please define its CRS in QGIS or provide a version with CRS metadata.")
    if gdf.crs.to_string() != crs:
        return gdf.to_crs(crs)
    return gdf

def safe_make_dir(p: str):
    Path(p).mkdir(parents=True, exist_ok=True)

def get_te_tai_tonga(maori_electorates: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    col = None
    # Try common name columns
    for c in ["NAME", "Name", "Electorate", "Elect_Name", "ELNAME", "EL_NAME"]:
        if c in maori_electorates.columns:
            col = c
            break
    if col is None:
        raise KeyError("Could not find a name column in the Māori electorates file. Columns were: %s" % list(maori_electorates.columns))

    # Normalise names to compare
    def norm(s):
        return str(s).strip().lower().replace(" ", "").replace("-", "").replace("’", "'")

    mask = maori_electorates[col].astype(str).apply(norm).str.contains("tetaitonga")
    subset = maori_electorates[mask].copy()
    if subset.empty:
        raise ValueError("Could not find Te Tai Tonga in your Māori electorates. Check the attribute table for the exact name.")
    return subset

def join_sa2_values(sa2_gdf: gpd.GeoDataFrame, csv_path: str, sa2_code_col: str = "SA22023_V1_00", value_col: str = "value") -> gpd.GeoDataFrame:
    import pandas as pd
    if sa2_code_col not in sa2_gdf.columns:
        # Try a few common SA2 code column names
        candidates = [c for c in sa2_gdf.columns if "SA2" in c.upper() and "CODE" in c.upper() or c.upper().startswith("SA220")]
        raise KeyError(f"Expected SA2 code column '{sa2_code_col}' in SA2 layer. Found columns: {list(sa2_gdf.columns)}. "
                       f"If your column name differs, edit the script or preprocess the SA2 shapefile.")
    df_vals = pd.read_csv(csv_path)
    if value_col not in df_vals.columns:
        raise KeyError(f"CSV must contain a '{value_col}' column with numeric values.")
    if sa2_code_col not in df_vals.columns:
        raise KeyError(f"CSV must contain the SA2 code column '{sa2_code_col}'.")

    merged = sa2_gdf.merge(df_vals[[sa2_code_col, value_col]], on=sa2_code_col, how="left")
    return merged

def main():
    ap = argparse.ArgumentParser(description="Overlay general electorates with SA2 and TA, optionally clipped to Te Tai Tonga.")
    ap.add_argument("--general_electorates", required=True, help="Path to general electorates layer (SHP or GPKG|layer=...)")
    ap.add_argument("--maori_electorates", required=True, help="Path to Māori electorates layer (SHP or GPKG|layer=...)")
    ap.add_argument("--sa2", required=True, help="Path to SA2 layer")
    ap.add_argument("--ta", required=True, help="Path to Territorial Authorities layer")
    ap.add_argument("--sa2_csv", default=None, help="Optional CSV of SA2 values to color (columns: SA22023_V1_00, value)")
    ap.add_argument("--output_dir", default="./outputs", help="Directory to save outputs")
    ap.add_argument("--clip_to_te_tai_tonga", action="store_true", help="Clip all layers to Te Tai Tonga boundary")
    ap.add_argument("--transparent_bg", action="store_true", help="Export PNG with transparent background")
    args = ap.parse_args()

    safe_make_dir(args.output_dir)

    # Load layers
    gen = read_vector(args.general_electorates)
    mao = read_vector(args.maori_electorates)
    sa2 = read_vector(args.sa2)
    ta  = read_vector(args.ta)

    # Harmonise CRS
    gen = ensure_crs(gen, gen.crs.to_string())  # keep native; then project all to NZTM
    mao = ensure_crs(mao, mao.crs.to_string())
    sa2 = ensure_crs(sa2, sa2.crs.to_string())
    ta  = ensure_crs(ta,  ta.crs.to_string())

    gen = gen.to_crs(NZTM)
    mao = mao.to_crs(NZTM)
    sa2 = sa2.to_crs(NZTM)
    ta  = ta.to_crs(NZTM)

    # Clip to Te Tai Tonga if requested
    clip_poly = None
    if args.clip_to_te_tai_tonga:
        ttt = get_te_tai_tonga(mao)
        clip_poly = ttt.unary_union
        gen = gpd.clip(gen, clip_poly)
        sa2 = gpd.clip(sa2, clip_poly)
        ta  = gpd.clip(ta,  clip_poly)

    # Optional: Join SA2 values for choropleth
    value_col = None
    if args.sa2_csv:
        sa2 = join_sa2_values(sa2, args.sa2_csv)
        value_col = "value"

    # ---------- Static PNG map with Matplotlib ----------
    fig, ax = plt.subplots(figsize=(10, 12))
    # Order: TA (light), SA2 (thin), General electorates (bold)
    ta.boundary.plot(ax=ax, linewidth=0.6, color="#999999")
    if value_col:
        sa2.plot(ax=ax, column=value_col, cmap="viridis", legend=True, alpha=0.7, edgecolor="white", linewidth=0.2)
    else:
        sa2.boundary.plot(ax=ax, linewidth=0.2, color="#bbbbbb")

    # Bold outlines for general electorates
    gen.boundary.plot(ax=ax, linewidth=1.2, color="#222222")

    # Optionally draw Te Tai Tonga boundary bold blue
    if args.clip_to_te_tai_tonga and clip_poly is not None:
        gpd.GeoSeries([clip_poly], crs=NZTM).boundary.plot(ax=ax, linewidth=1.5, color="#2b6cb0")

    ax.set_axis_off()
    ax.set_title("General Electorates + SA2 + Territorial Authorities" + (" (Te Tai Tonga)" if args.clip_to_te_tai_tonga else ""), fontsize=14)
    png_path = os.path.join(args.output_dir, "te_tai_tonga_overlay.png")
    plt.savefig(png_path, dpi=300, bbox_inches="tight", transparent=args.transparent_bg)
    plt.close(fig)

    # ---------- Interactive HTML map with Folium ----------
    html_path = None
    if folium is not None:
        # Convert to web mercator / WGS84
        gen_wgs = gen.to_crs(WGS84)
        sa2_wgs = sa2.to_crs(WGS84)
        ta_wgs  = ta.to_crs(WGS84)

        # Center map
        center = gen_wgs.unary_union.centroid.coords[0][::-1] if not gen_wgs.empty else (-41.3, 174.7)
        m = folium.Map(location=center, zoom_start=6, tiles="cartodbpositron")

        # TA boundaries
        folium.GeoJson(ta_wgs.__geo_interface__, name="Territorial Authorities",
                       style_function=lambda x: {"color": "#888888", "weight": 1, "fillOpacity": 0}
        ).add_to(m)

        # SA2 layer (optionally choropleth)
        if value_col:
            # Use plain GeoJson with tooltip; Folium Choropleth needs merged keys; for simplicity:
            folium.GeoJson(
                sa2_wgs.__geo_interface__,
                name="SA2 (value)",
                style_function=lambda x: {"color": "#FFFFFF", "weight": 0.3, "fillOpacity": 0.6},
                highlight_function=lambda x: {"weight": 2, "color": "#000000"},
                tooltip=folium.GeoJsonTooltip(fields=[k for k in ["SA22023_V1_00", value_col] if k in sa2_wgs.columns])
            ).add_to(m)
        else:
            folium.GeoJson(
                sa2_wgs.__geo_interface__,
                name="SA2",
                style_function=lambda x: {"color": "#BBBBBB", "weight": 0.4, "fillOpacity": 0}
            ).add_to(m)

        # General electorates outline
        folium.GeoJson(gen_wgs.__geo_interface__, name="General Electorates",
                       style_function=lambda x: {"color": "#222222", "weight": 2, "fillOpacity": 0}
        ).add_to(m)

        folium.LayerControl(collapsed=False).add_to(m)
        html_path = os.path.join(args.output_dir, "te_tai_tonga_overlay.html")
        m.save(html_path)

    print("Exported:")
    print("  PNG :", png_path)
    if html_path:
        print("  HTML:", html_path)
    else:
        print("  (folium not installed; skipped interactive HTML)")

if __name__ == "__main__":
    main()
