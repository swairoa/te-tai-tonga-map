# interactive_map.py
# Builds interactive Leaflet HTML maps (party & candidate) with layer toggles:
# - Swing/Competitive/Solid (by latest margin)
# - Consistency across last 3 elections (TPM vs Other vs Mixed)
#
# Uses your CSV columns exactly as provided in the conversation.

import json
from pathlib import Path

import geopandas as gpd
import pandas as pd
import folium
from folium.features import GeoJson, GeoJsonTooltip

# =========================
# CONFIG — adjust if needed
# =========================

# Paths to data
ME_PATH = "statsnz-maori-electorates-2025-GPKG/maori-electorates-2025.gpkg"
GE_PATH = "statsnz-general-electorates-2025-GPKG/general-electorates-2025.gpkg"
RESULTS_CSV = "te_tai_tonga_by_general_electorate_aggregated.csv"

# Māori electorate name field & value for Te Tai Tonga
ME_NAME_FIELD = "MED2025_V1_00_NAME"
ME_TTT_NAME   = "Te Tai Tonga"

# Candidate GE name fields in the GPKG (one of these should exist)
GE_NAME_CANDIDATES = ["GED2025_V1_00_NAME", "GE2025_V1_00_NAME", "GE_NAME", "NAME"]

# CSV column names (match your file)
CSV_GE_NAME    = "General Electorate"
CSV_YEAR       = "Year"
CSV_VOTE_TYPE  = "Vote Type"  # synthesized by this script ("party" / "candidate")

# Winner/runner columns (computed by this script; don't change names below)
CSV_WINNER     = "Winner Party"
CSV_WINNER_PCT = "Winner %"
CSV_RUNNER     = "Runner-up Party"
CSV_RUNNER_PCT = "Runner-up %"

# Turnout is not present in your CSV yet; leave as None to skip that layer.
CSV_TURNOUT    = None  # set to e.g. "Turnout %" when you add it

# Who counts as TPM in your data
TPM_LABEL = "TPM"

# Style thresholds
SWING_MAX = 5.0             # <5% = swing potential
COMP_MIN, COMP_MAX = 6.0, 15.0   # 6–15% = competitive
SOLID_MIN = 15.0            # ≥15% = solid

# =========================
# Helpers
# =========================

def find_ge_name_field(gdf: gpd.GeoDataFrame) -> str:
    for c in GE_NAME_CANDIDATES:
        if c in gdf.columns:
            return c
    raise RuntimeError(
        f"Could not find a General Electorate name column. "
        f"Tried: {GE_NAME_CANDIDATES}. Columns are: {list(gdf.columns)}"
    )

def classify_margin(m):
    if pd.isna(m): return "Insufficient data"
    if m < SWING_MAX: return "Swing (<5%)"
    if COMP_MIN <= m <= COMP_MAX: return "Competitive (6–15%)"
    if m >= SOLID_MIN: return "Solid (≥15%)"
    # handle 5.0–5.9 and 15.1–15.9 cleanly
    if m < 6.0: return "Swing (<5%)"
    if m < 15.0: return "Competitive (6–15%)"
    return "Solid (≥15%)"

def compute_consistency(group: pd.DataFrame) -> str:
    g = group.sort_values(CSV_YEAR, ascending=False).head(3)
    winners = g[CSV_WINNER].fillna("").str.upper().tolist()
    if len(winners) < 3:
        return "Insufficient data"
    all_tpm = all(w == TPM_LABEL for w in winners)
    all_same_non = len(set(winners)) == 1 and not all_tpm
    if all_tpm:
        return "Consistently TPM (3/3)"
    elif all_same_non:
        return f"Consistently Other (3/3: {winners[0]})"
    else:
        return "Mixed/Changed (last 3)"

def base_map(bounds):
    minx, miny, maxx, maxy = bounds
    center = [(miny + maxy) / 2, (minx + maxx) / 2]
    m = folium.Map(location=center, zoom_start=5, tiles="cartodbpositron", control_scale=True)
    return m

def add_boundary_outline(m, gdf, name, color="#1f78b4", weight=2):
    GeoJson(
        gdf.to_json(),
        name=name,
        style_function=lambda x: {"fill": False, "color": color, "weight": weight, "opacity": 0.9}
    ).add_to(m)

def add_turnout_layer(m, gdf, vote_type):
    layer_name = f"Turnout — {vote_type.title()} vote"
    folium.Choropleth(
        geo_data=json.loads(gdf.to_json()),
        data=gdf[[CSV_GE_NAME, CSV_TURNOUT]],
        columns=[CSV_GE_NAME, CSV_TURNOUT],
        key_on=f"feature.properties.{CSV_GE_NAME}",
        fill_opacity=0.75,
        line_opacity=0.6,
        nan_fill_opacity=0.15,
        legend_name=f"Turnout (%) — {vote_type.title()}",
        name=layer_name
    ).add_to(m)
    GeoJson(
        gdf.to_json(),
        name=f"{layer_name} (tooltips)",
        style_function=lambda x: {"fillOpacity": 0, "color": "#444", "weight": 0.5},
        tooltip=GeoJsonTooltip(
            fields=[CSV_GE_NAME, CSV_TURNOUT, "Margin %", "Margin Band", "Consistency (3e)",
                    CSV_WINNER, CSV_WINNER_PCT, CSV_RUNNER, CSV_RUNNER_PCT],
            aliases=["GE", "Turnout %", "Margin %", "Band", "Consistency",
                     "Winner", "Winner %", "Runner-up", "Runner-up %"],
            localize=True
        )
    ).add_to(m)

def add_margin_band_layer(m, gdf, vote_type):
    layer_name = f"Swing/Competitive/Solid — {vote_type.title()} vote"
    band_colors = {
        "Swing (<5%)": "#fde725",
        "Competitive (6–15%)": "#2a788e",
        "Solid (≥15%)": "#440154",
        "Insufficient data": "#cccccc"
    }
    def style_fn(feat):
        band = feat["properties"].get("Margin Band", "Insufficient data")
        return {"fillColor": band_colors.get(band, "#bbbbbb"),
                "color": "#222", "weight": 0.6, "fillOpacity": 0.75}
    GeoJson(
        gdf.to_json(),
        name=layer_name,
        style_function=style_fn,
        tooltip=GeoJsonTooltip(
            fields=[CSV_GE_NAME, "Margin %", "Margin Band", CSV_WINNER, CSV_WINNER_PCT, CSV_RUNNER, CSV_RUNNER_PCT],
            aliases=["GE", "Margin %", "Band", "Winner", "Winner %", "Runner-up", "Runner-up %"],
            localize=True
        )
    ).add_to(m)

def add_consistency_layer(m, gdf, vote_type):
    layer_name = f"Consistency (last 3) — {vote_type.title()} vote"
    def style_fn(feat):
        label = feat["properties"].get("Consistency (3e)", "Insufficient data")
        if isinstance(label, str) and label.startswith("Consistently Other"):
            color = "#b30000"
        elif label == "Consistently TPM (3/3)":
            color = "#006d2c"
        elif label == "Mixed/Changed (last 3)":
            color = "#feb24c"
        elif label == "Insufficient data":
            color = "#cccccc"
        else:
            color = "#bbbbbb"
        return {"fillColor": color, "color": "#333", "weight": 0.6, "fillOpacity": 0.75}
    GeoJson(
        gdf.to_json(),
        name=layer_name,
        style_function=style_fn,
        tooltip=GeoJsonTooltip(
            fields=[CSV_GE_NAME, "Consistency (3e)", CSV_WINNER, CSV_WINNER_PCT],
            aliases=["GE", "Consistency", "Latest winner", "Latest winner %"],
            localize=True
        )
    ).add_to(m)

# =========================
# Load geographies & clip
# =========================

maori = gpd.read_file(ME_PATH)
general = gpd.read_file(GE_PATH)

if general.crs != maori.crs:
    general = general.to_crs(maori.crs)

ttt = maori.loc[maori[ME_NAME_FIELD] == ME_TTT_NAME]
if ttt.empty:
    raise RuntimeError(f"Could not find '{ME_TTT_NAME}' in {ME_PATH} (field {ME_NAME_FIELD}).")

# Keep all geometry types after intersection to avoid drops
general_in_ttt = gpd.overlay(general, ttt[["geometry"]], how="intersection", keep_geom_type=False)

# Keep a GE name field and copy it to the CSV field name
GE_NAME_FIELD = find_ge_name_field(general)
general_in_ttt[CSV_GE_NAME] = general_in_ttt[GE_NAME_FIELD]

# Reproject to WGS84 for web maps
ttt_wgs = ttt.to_crs(epsg=4326)
general_wgs = general_in_ttt.to_crs(epsg=4326)

# =========================
# Load results & compute metrics (custom for your CSV)
# =========================

df_wide = pd.read_csv(RESULTS_CSV)

# Validate required basics exist
for col in [CSV_GE_NAME, CSV_YEAR]:
    if col not in df_wide.columns:
        raise RuntimeError(f"CSV missing required column: {col}")

# Candidate side votes (available in your CSV)
cand_votes = {
    "TPM": "TPM C Votes",
    "LAB": "LAB C Votes",
    "GRN": "GRN C Votes",
    # Add other candidate-vote parties if you add them later
}
cand_total_col = "Total C Votes"

# Party side votes (available in your CSV)
party_votes = {
    "TPM": "TPM P Votes",
    "LAB": "LAB P Votes",
    "GRN": "GRN P Votes",
    "NAT": "NAT P Votes",
    "ACT": "ACT P Votes",
    "NZF": "NZF P Votes",
    # Add others if present later
}
party_total_col = "Total P Votes"

def long_from_wide(df, vote_cols_map, total_col, vote_type_label):
    keep_cols = [CSV_YEAR, CSV_GE_NAME, total_col]
    for c in keep_cols:
        if c not in df.columns:
            raise RuntimeError(f"CSV missing expected column: {c}")
    for p, col in vote_cols_map.items():
        if col not in df.columns:
            raise RuntimeError(f"CSV missing expected column: {col}")

    rows = []
    for _, row in df[keep_cols + list(vote_cols_map.values())].iterrows():
        total = row[total_col]
        total = float(total) if pd.notna(total) and float(total) > 0 else float("nan")

        # (party, votes, pct)
        shares = []
        for party, col in vote_cols_map.items():
            votes = float(row[col]) if pd.notna(row[col]) else 0.0
            pct = (votes / total * 100.0) if pd.notna(total) else float("nan")
            shares.append((party, votes, pct))

        # Sort by percentage
        shares_sorted = sorted(shares, key=lambda t: (t[2] if pd.notna(t[2]) else -1), reverse=True)
        winner_party, _, winner_pct = shares_sorted[0]
        if len(shares_sorted) > 1:
            runner_party, _, runner_pct = shares_sorted[1]
        else:
            runner_party, runner_pct = None, float("nan")

        margin = abs(winner_pct - runner_pct) if pd.notna(winner_pct) and pd.notna(runner_pct) else float("nan")

        rows.append({
            CSV_YEAR: row[CSV_YEAR],
            CSV_GE_NAME: row[CSV_GE_NAME],
            CSV_VOTE_TYPE: vote_type_label,
            CSV_WINNER: winner_party,
            CSV_WINNER_PCT: winner_pct,
            CSV_RUNNER: runner_party,
            CSV_RUNNER_PCT: runner_pct,
            "Margin %": margin,
        })
    return pd.DataFrame(rows)

df_c = long_from_wide(df_wide, cand_votes, cand_total_col, "candidate")
df_p = long_from_wide(df_wide, party_votes, party_total_col, "party")

df_long = pd.concat([df_p, df_c], ignore_index=True)

# Keep only last 3 elections overall
years = sorted(df_long[CSV_YEAR].dropna().unique())[-3:]
df3 = df_long[df_long[CSV_YEAR].isin(years)].copy()

# Classify margins
df3["Margin Band"] = df3["Margin %"].apply(classify_margin)

# Consistency across last 3 elections per (GE, vote_type)
cons = (
    df3.groupby([CSV_GE_NAME, CSV_VOTE_TYPE])
       .apply(compute_consistency)
       .reset_index(name="Consistency (3e)")
)

# Latest snapshot per (GE, vote_type)
latest = df3.loc[df3.groupby([CSV_GE_NAME, CSV_VOTE_TYPE])[CSV_YEAR].idxmax()].copy()

# Join latest + consistency
metrics = latest.merge(cons, on=[CSV_GE_NAME, CSV_VOTE_TYPE], how="left")

# =========================
# Build and save maps
# =========================

outputs = {}
for vt in ["party", "candidate"]:
    mdf = metrics[metrics[CSV_VOTE_TYPE].str.lower() == vt]
    if mdf.empty:
        continue
    merged = general_wgs.merge(mdf, on=CSV_GE_NAME, how="left")
    outputs[vt] = merged

bounds = ttt_wgs.total_bounds

for vt, gdf in outputs.items():
    m = base_map(bounds)
    add_boundary_outline(m, ttt_wgs, "Te Tai Tonga boundary")

    # Layers (turnout skipped if CSV_TURNOUT is None or missing)
    if CSV_TURNOUT and CSV_TURNOUT in gdf.columns:
        add_turnout_layer(m, gdf, vt)

    add_margin_band_layer(m, gdf, vt)
    add_consistency_layer(m, gdf, vt)

    # Always add GE outlines
    GeoJson(
        gdf.to_json(),
        name="GE outlines",
        style_function=lambda x: {"fillOpacity": 0.0, "color": "#000", "weight": 0.6}
    ).add_to(m)

    folium.LayerControl(collapsed=False).add_to(m)
    out = f"ttt_{vt}_map.html"
    m.save(out)
    print(f"Wrote: {out}")

print("Done.")
