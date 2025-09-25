import geopandas as gpd
import matplotlib.pyplot as plt
import pandas as pd
import numpy as np
from matplotlib.colors import LinearSegmentedColormap, Normalize
from matplotlib import cm

# Paths to the GeoPackages
me_path = "statsnz-maori-electorates-2025-GPKG/maori-electorates-2025.gpkg"
ge_path = "statsnz-general-electorates-2025-GPKG/general-electorates-2025.gpkg"

# Read geographic data
maori = gpd.read_file(me_path)
general = gpd.read_file(ge_path)

# Read aggregated voting data
voting_data = pd.read_csv("te_tai_tonga_by_general_electorate_aggregated.csv")

# Ensure same CRS
if general.crs != maori.crs:
    general = general.to_crs(maori.crs)

# Get Te Tai Tonga boundary for clipping
te_tai_tonga = maori[maori["MED2025_V1_00_NAME"] == "Te Tai Tonga"]

# Find which general electorates intersect with Te Tai Tonga
# Use spatial intersection to get only the parts within Te Tai Tonga
general_in_tet = gpd.overlay(general, te_tai_tonga, how='intersection')

# Merge with voting data - match on electorate names
# Note: You may need to adjust the column name matching depending on your data structure
general_in_tet = general_in_tet.merge(
    voting_data, 
    left_on='GED2025_V1_00_NAME',  # Adjust this column name as needed
    right_on='General Electorate', 
    how='left'
)

# Choose the data column to visualize (change this as needed)
data_column = 'TPM P Share'  # You can change this to any other column
title_text = "TPM Party Vote Share by General Electorate within Te Tai Tonga"

# Handle NaN values (electorates with no data)
general_in_tet[data_column] = general_in_tet[data_column].fillna(0)

# Create colormap - using a blue to red gradient
colors = ['#d73027', '#fee08b', '#abd9e9', '#2166ac']  # Red to Blue
n_bins = 100
cmap = LinearSegmentedColormap.from_list('custom', colors, N=n_bins)

# Normalize the data for coloring
norm = Normalize(vmin=general_in_tet[data_column].min(), 
                vmax=general_in_tet[data_column].max())

# Create the plot
fig, ax = plt.subplots(figsize=(12, 10))

# Plot Te Tai Tonga boundary as background
te_tai_tonga.plot(ax=ax, color='lightgray', edgecolor='black', linewidth=1, alpha=0.3)

# Plot general electorates with data-based colors
general_in_tet.plot(
    ax=ax,
    column=data_column,
    cmap=cmap,
    norm=norm,
    edgecolor='black',
    linewidth=0.8,
    alpha=0.8
)

# Add colorbar
sm = plt.cm.ScalarMappable(cmap=cmap, norm=norm)
sm.set_array([])
cbar = fig.colorbar(sm, ax=ax, shrink=0.8, aspect=20)
cbar.set_label(data_column, rotation=270, labelpad=20)

# Add title and formatting
plt.title(title_text, fontsize=14, pad=20)
plt.axis("off")

# Add text annotations for electorate names (optional - comment out if too cluttered)
for idx, row in general_in_tet.iterrows():
    if pd.notna(row[data_column]) and row[data_column] > 0:  # Only label electorates with data
        centroid = row.geometry.centroid
        plt.annotate(
            f"{row['GED2025_V1_00_NAME']}\n{row[data_column]:.2f}",
            xy=(centroid.x, centroid.y),
            ha='center', va='center',
            fontsize=8,
            bbox=dict(boxstyle="round,pad=0.3", facecolor="white", alpha=0.8)
        )

plt.tight_layout()
plt.savefig("te_tai_tonga_choropleth_map.png", dpi=300, bbox_inches="tight")
plt.show()

# Print summary statistics
print(f"Visualization complete!")
print(f"Data column: {data_column}")
print(f"Min value: {general_in_tet[data_column].min():.3f}")
print(f"Max value: {general_in_tet[data_column].max():.3f}")
print(f"Mean value: {general_in_tet[data_column].mean():.3f}")
print(f"Number of general electorates visualized: {len(general_in_tet)}")

# Show which electorates have data
electorates_with_data = general_in_tet[general_in_tet[data_column] > 0]['GED2025_V1_00_NAME'].tolist()
print(f"General electorates with voting data: {electorates_with_data}")