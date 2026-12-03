import numpy as np
import pandas as pd
from scipy import stats
import matplotlib.pyplot as plt

# 1. Load Raw Scan Logs
df = pd.read_csv("kolkata_freight_scans_1_5m.csv")
print(f"Loaded raw rows: {len(df):,}")

# 2. Deduplicate Scans & Standardize Hub Names
dup_count = df.duplicated(subset=["scan_id"]).sum()
df = df.drop_duplicates(subset=["scan_id"]).copy()

reverse_hub_map = {
    "KOL_DANKUNI_OLD": "KOL_DANKUNI",
    "DNK_HUB_01": "KOL_DANKUNI",
    "TRT_PORT_GATE": "KOL_TARATALA",
    "KOL_TARATALA_WEST": "KOL_TARATALA",
    "DGP_INDUSTRIAL_HUB": "KOL_DURGAPUR",
    "SLG_NORTH_LINK": "KOL_SILIGURI",
}
df["canonical_hub"] = df["hub_code"].replace(reverse_hub_map)

# 3. Normalize Mixed Time Zones (IST +0530, UTC Z, Naive) to Asia/Kolkata
has_tz = df["event_timestamp"].str.contains(r"Z$|\+0530$", regex=True)
ts_parsed = pd.Series(pd.NaT, index=df.index, dtype="datetime64[ns, Asia/Kolkata]")
ts_parsed[has_tz] = pd.to_datetime(
    df.loc[has_tz, "event_timestamp"], format="ISO8601", utc=True
).dt.tz_convert("Asia/Kolkata")
ts_parsed[~has_tz] = pd.to_datetime(
    df.loc[~has_tz, "event_timestamp"], format="%Y-%m-%d %H:%M:%S"
).dt.tz_localize("Asia/Kolkata")
df["ts_ist"] = ts_parsed

# 4. Order Scans by Logical Sequence & Aggregate to Shipments
df["scan_seq"] = df["scan_id"].str.split("_").str[1].astype(int)
df = df.sort_values(["shipment_id", "scan_seq"]).reset_index(drop=True)

shipments = df.groupby("shipment_id", as_index=False).agg(
    start_ts=("ts_ist", "min"),
    end_ts=("ts_ist", "max"),
    origin_hub=("canonical_hub", "first"),
    dest_hub=("canonical_hub", "last"),
    carrier_id=("carrier_id", "first"),
    service_tier=("service_tier", "first"),
    distance_km=("distance_km", "first"),
    weight_kg=("weight_kg", "first"),
    sla_hours=("sla_hours", "first"),
)

shipments["actual_transit_hours"] = (shipments["end_ts"] - shipments["start_ts"]).dt.total_seconds() / 3600.0
shipments["is_on_time"] = shipments["actual_transit_hours"] <= shipments["sla_hours"]
shipments["is_late"] = (~shipments["is_on_time"]).astype(int)
shipments["month"] = shipments["start_ts"].dt.month
shipments["month_label"] = shipments["start_ts"].dt.strftime("%Y-%m")
shipments["week_start"] = shipments["start_ts"].dt.tz_localize(None).dt.to_period("W").apply(lambda r: r.start_time)

# 5. Feature Flags for Root-Cause Drivers
shipments["is_monsoon"] = shipments["month"].isin([7, 8, 9]).astype(int)
shipments["is_congested_hub"] = shipments["dest_hub"].isin(["KOL_DANKUNI", "KOL_TARATALA", "KOL_SILIGURI"]).astype(int)
shipments["is_slow_carrier"] = shipments["carrier_id"].isin(["CARRIER_C", "CARRIER_D"]).astype(int)
shipments["is_heavy_load"] = (shipments["weight_kg"] > 500).astype(int)

# 6. Statistical Hypothesis Testing (Welch t-test & Chi-Square)
for label, col in [
    ("H1: Monsoon Season (Jul-Sep)", "is_monsoon"),
    ("H2: Congested Hubs (Dankuni/Taratala/Siliguri)", "is_congested_hub"),
    ("H3: Carriers C & D", "is_slow_carrier"),
    ("H4: Heavy Freight (>500 kg)", "is_heavy_load"),
]:
    sub = shipments[shipments["month"].isin([5, 6, 7, 8, 9])] if col == "is_monsoon" else shipments
    g1, g0 = sub[sub[col] == 1], sub[sub[col] == 0]
    t_stat, p_val = stats.ttest_ind(g1["actual_transit_hours"], g0["actual_transit_hours"], equal_var=False)
    chi2, chi_p, _, _ = stats.chi2_contingency(pd.crosstab(sub[col], sub["is_late"]))
    print(f"{label} -> OTIF Gap: {(g0['is_on_time'].mean() - g1['is_on_time'].mean())*100:.1f} pp | t={t_stat:.1f} | chi2={chi2:.0f}")

# 7. Multivariate OLS Driver Tree Decomposition
reg_df = shipments.dropna(subset=["weight_kg", "carrier_id"]).copy()
X = np.column_stack([
    np.ones(len(reg_df)),
    reg_df["is_monsoon"],
    reg_df["is_congested_hub"],
    reg_df["is_slow_carrier"],
    reg_df["is_heavy_load"],
    (reg_df["service_tier"] == "EXPRESS").astype(int),
])
beta, _, _, _ = np.linalg.lstsq(X, reg_df["is_late"].values, rcond=None)

clean_mask = (reg_df["is_monsoon"] == 0) & (reg_df["is_congested_hub"] == 0) & (reg_df["is_slow_carrier"] == 0) & (reg_df["is_heavy_load"] == 0)
clean_otif = reg_df.loc[clean_mask, "is_on_time"].mean() * 100
overall_otif = reg_df["is_on_time"].mean() * 100
total_gap = clean_otif - overall_otif

explained = (
    beta[1] * reg_df["is_monsoon"].mean() * 100
    + beta[2] * reg_df["is_congested_hub"].mean() * 100
    + beta[3] * reg_df["is_slow_carrier"].mean() * 100
    + beta[4] * reg_df["is_heavy_load"].mean() * 100
)
print(f"Total OTIF Gap: {total_gap:.1f} pp | Variance Explained by Driver Tree: {explained/total_gap*100:.1f}%")
