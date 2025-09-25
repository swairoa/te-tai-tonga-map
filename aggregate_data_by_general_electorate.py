import pandas as pd

# Load the suburb-aggregated CSV data
df = pd.read_csv("te_tai_tonga_by_suburb_aggregated.csv")

# Columns to sum (vote counts)
vote_columns = [
    "TPM C Votes", "LAB C Votes", "GRN C Votes", "Total C Votes",
    "TPM P Votes", "LAB P Votes", "GRN P Votes", "NAT P Votes", "ACT P Votes", "NZF P Votes", "Total P Votes"
]

# Grouping keys - aggregate by General Electorate
group_keys = ["Year", "Māori Electorate", "General Electorate"]

# Aggregate votes by general electorate
df_general = df.groupby(group_keys)[vote_columns].sum().reset_index()

# Calculate vote shares
df_general["TPM C Share"] = df_general["TPM C Votes"] / df_general["Total C Votes"]
df_general["TPM P Share"] = df_general["TPM P Votes"] / df_general["Total P Votes"]

# Calculate differences (TPM votes minus the highest competitor)
df_general["TPM C Diff"] = df_general["TPM C Votes"] - df_general[["LAB C Votes", "GRN C Votes"]].max(axis=1)
df_general["TPM P Diff"] = df_general["TPM P Votes"] - df_general[["LAB P Votes", "GRN P Votes", "NAT P Votes", "ACT P Votes", "NZF P Votes"]].max(axis=1)

# Determine win/draw/loss for each general electorate
df_general["TPM C Result"] = df_general["TPM C Diff"].apply(lambda x: "WIN" if x > 0 else ("DRAW" if x == 0 else "LOSS"))
df_general["TPM P Result"] = df_general["TPM P Diff"].apply(lambda x: "WIN" if x > 0 else ("DRAW" if x == 0 else "LOSS"))

# Add some additional useful metrics
df_general["Total Suburbs"] = df.groupby(group_keys).size().values
df_general["TPM C Win Rate"] = df.groupby(group_keys)["TPM C Result"].apply(lambda x: (x == "WIN").sum() / len(x)).values
df_general["TPM P Win Rate"] = df.groupby(group_keys)["TPM P Result"].apply(lambda x: (x == "WIN").sum() / len(x)).values

# Save the aggregated data
df_general.to_csv("te_tai_tonga_by_general_electorate_aggregated.csv", index=False)

print("Aggregation complete!")
print(f"Data aggregated for {len(df_general)} general electorates within Te Tai Tonga")
print("\nSample of the aggregated data:")
print(df_general[["General Electorate", "TPM P Share", "TPM C Share", "Total Suburbs"]].head())