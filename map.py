import geopandas as gpd
import matplotlib.pyplot as plt

# Paths to the GeoPackages
me_path = "statsnz-maori-electorates-2025-GPKG/maori-electorates-2025.gpkg"
ge_path = "statsnz-general-electorates-2025-GPKG/general-electorates-2025.gpkg"

# Read data
maori   = gpd.read_file(me_path)
general = gpd.read_file(ge_path)

# Ensure same CRS
if general.crs != maori.crs:
    general = general.to_crs(maori.crs)

# Define colors
highlight_color = (0.0, 0.3, 0.8, 0.7)  # Blue for Te Tai Tonga
base_color      = (0.7, 0.8, 0.9, 0.5)  # Light blue/grey

# Color each Māori electorate
colors = [
    highlight_color if row["MED2025_V1_00_NAME"] == "Te Tai Tonga" else base_color
    for _, row in maori.iterrows()
]

# Plot
fig, ax = plt.subplots(figsize=(10, 10))
maori.plot(ax=ax, color=colors, edgecolor="black", linewidth=0.5)

# Overlay general electorates with transparent fill
general.plot(
    ax=ax,
    facecolor="none",    # fully transparent
    edgecolor="black",
    linewidth=0.6,
    zorder=10
)

plt.title("Te Tai Tonga Highlighted + General Electorate Borders")
plt.axis("off")
plt.savefig("nz_maori_with_general_borders.png", dpi=300, bbox_inches="tight")
plt.show()
