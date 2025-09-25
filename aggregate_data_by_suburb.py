import pandas as pd

# Load CSV filtered for the Māori electorate
df = pd.read_csv("te_tai_tonga_votes.csv")

# Columns to sum
vote_columns = [
    "TPM C Votes", "LAB C Votes", "GRN C Votes", "Total C Votes",
    "TPM P Votes", "LAB P Votes", "GRN P Votes", "NAT P Votes", "ACT P Votes", "NZF P Votes", "Total P Votes"
]

# Grouping keys
group_keys = ["Year", "Māori Electorate", "General Electorate", "Suburb"]

# Aggregate votes
df_suburb = df.groupby(group_keys)[vote_columns].sum().reset_index()

# Vote shares
df_suburb["TPM C Share"] = df_suburb["TPM C Votes"] / df_suburb["Total C Votes"]
df_suburb["TPM P Share"] = df_suburb["TPM P Votes"] / df_suburb["Total P Votes"]

# Calculate diffs
df_suburb["TPM C Diff"] = df_suburb["TPM C Votes"] - df_suburb[["LAB C Votes", "GRN C Votes"]].max(axis=1)
df_suburb["TPM P Diff"] = df_suburb["TPM P Votes"] - df_suburb[["LAB P Votes", "GRN P Votes", "NAT P Votes", "ACT P Votes", "NZF P Votes"]].max(axis=1)

# Determine win/draw/loss
df_suburb["TPM C Result"] = df_suburb["TPM C Diff"].apply(lambda x: "WIN" if x > 0 else ("DRAW" if x == 0 else "LOSS"))
df_suburb["TPM P Result"] = df_suburb["TPM P Diff"].apply(lambda x: "WIN" if x > 0 else ("DRAW" if x == 0 else "LOSS"))

# Save the aggregated data
df_suburb.to_csv("te_tai_tonga_by_suburb_aggregated.csv", index=False)
