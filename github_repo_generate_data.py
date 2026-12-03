import numpy as np
import pandas as pd

# Set seed for reproducibility
rng = np.random.default_rng(42)

# Configuration: ~1.5M scan events (~250,000 shipments * ~6 scans per shipment)
NUM_SHIPMENTS = 250_000
OUTPUT_FILE = "kolkata_freight_scans_1_5m.csv"

CANONICAL_HUBS = [
    "KOL_HOWRAH_MAIN",
    "KOL_SALT_LAKE",
    "KOL_DANKUNI",
    "KOL_TARATALA",
    "KOL_RAJARHAT",
    "KOL_BARASAT",
    "KOL_KHARAGPUR",
    "KOL_DURGAPUR",
    "KOL_ASANSOL",
    "KOL_SILIGURI",
    "KOL_HALDIA",
    "KOL_BARDDHAMAN",
]

HUB_RENAME_MAP = {
    "KOL_DANKUNI": ["KOL_DANKUNI_OLD", "DNK_HUB_01"],
    "KOL_TARATALA": ["TRT_PORT_GATE", "KOL_TARATALA_WEST"],
    "KOL_DURGAPUR": ["DGP_INDUSTRIAL_HUB"],
    "KOL_SILIGURI": ["SLG_NORTH_LINK"],
}

ROUTES = [
    ("KOL_HOWRAH_MAIN", "KOL_DANKUNI", 28.0),
    ("KOL_DANKUNI", "KOL_DURGAPUR", 165.0),
    ("KOL_DURGAPUR", "KOL_ASANSOL", 48.0),
    ("KOL_HOWRAH_MAIN", "KOL_KHARAGPUR", 125.0),
    ("KOL_HOWRAH_MAIN", "KOL_HALDIA", 112.0),
    ("KOL_SALT_LAKE", "KOL_BARASAT", 24.0),
    ("KOL_DANKUNI", "KOL_BARDDHAMAN", 95.0),
    ("KOL_BARDDHAMAN", "KOL_SILIGURI", 475.0),
    ("KOL_TARATALA", "KOL_HOWRAH_MAIN", 16.0),
    ("KOL_RAJARHAT", "KOL_SALT_LAKE", 14.0),
]

CARRIERS = ["CARRIER_A", "CARRIER_B", "CARRIER_C", "CARRIER_D"]
SERVICE_TIERS = ["EXPRESS", "STANDARD", "ECONOMY"]

print("Generating shipment metadata...")
shipment_ids = np.arange(10_000_001, 10_000_001 + NUM_SHIPMENTS)

start_ts = pd.Timestamp("2025-05-01 00:00:00")
dispatch_offsets_sec = rng.integers(0, 180 * 24 * 3600, size=NUM_SHIPMENTS)
dispatch_times = [start_ts + pd.Timedelta(seconds=int(s)) for s in dispatch_offsets_sec]

route_idx = rng.integers(0, len(ROUTES), size=NUM_SHIPMENTS)
origin_hubs = [ROUTES[i][0] for i in route_idx]
dest_hubs = [ROUTES[i][1] for i in route_idx]
distances_km = np.array([ROUTES[i][2] for i in route_idx])

weights_kg = np.round(rng.lognormal(mean=5.2, sigma=0.85, size=NUM_SHIPMENTS), 2)
carriers = rng.choice(CARRIERS, size=NUM_SHIPMENTS, p=[0.35, 0.30, 0.20, 0.15])
tiers = rng.choice(SERVICE_TIERS, size=NUM_SHIPMENTS, p=[0.25, 0.55, 0.20])

months = np.array([dt.month for dt in dispatch_times])
is_monsoon = np.isin(months, [7, 8, 9]).astype(float)
heavy_load = (weights_kg > 500).astype(float)
congested_dest = np.isin(dest_hubs, ["KOL_DANKUNI", "KOL_TARATALA", "KOL_SILIGURI"]).astype(float)
slow_carrier = np.isin(carriers, ["CARRIER_C", "CARRIER_D"]).astype(float)
express_boost = (tiers == "EXPRESS").astype(float)

sla_hours = np.where(
    tiers == "EXPRESS",
    18.0 + distances_km * 0.04,
    np.where(tiers == "STANDARD", 36.0 + distances_km * 0.06, 60.0 + distances_km * 0.08),
)

delay_hours = np.maximum(
    0.0,
    rng.normal(loc=4.0, scale=6.0, size=NUM_SHIPMENTS)
    + is_monsoon * 8.5
    + heavy_load * 5.0
    + congested_dest * 7.0
    + slow_carrier * 6.0
    - express_boost * 4.5,
)
actual_transit_hours = np.maximum(4.0, sla_hours * 0.75 + delay_hours)

print("Expanding shipments into scan events...")
rows = []
for i in range(NUM_SHIPMENTS):
    sid = int(shipment_ids[i])
    t0 = dispatch_times[i]
    total_sec = actual_transit_hours[i] * 3600.0
    orig = origin_hubs[i]
    dest = dest_hubs[i]
    mid_hub = CANONICAL_HUBS[(i + 3) % len(CANONICAL_HUBS)]

    fractions = np.sort(rng.uniform(0.02, 0.98, size=4))
    t_steps = [
        t0,
        t0 + pd.Timedelta(seconds=int(total_sec * fractions[0])),
        t0 + pd.Timedelta(seconds=int(total_sec * fractions[1])),
        t0 + pd.Timedelta(seconds=int(total_sec * fractions[2])),
        t0 + pd.Timedelta(seconds=int(total_sec * fractions[3])),
        t0 + pd.Timedelta(seconds=int(total_sec)),
    ]
    scan_hubs = [orig, orig, mid_hub, mid_hub, dest, dest]
    events = [
        "PICKED_UP",
        "HUB_DEPARTURE",
        "HUB_ARRIVAL",
        "HUB_DEPARTURE",
        "OUT_FOR_DELIVERY",
        "DELIVERED",
    ]

    for step_idx in range(6):
        rows.append(
            (
                sid,
                f"SC{sid}_{step_idx}",
                scan_hubs[step_idx],
                events[step_idx],
                t_steps[step_idx],
                float(distances_km[i]),
                float(weights_kg[i]),
                carriers[i],
                tiers[i],
                float(sla_hours[i]),
            )
        )

df = pd.DataFrame(
    rows,
    columns=[
        "shipment_id",
        "scan_id",
        "hub_code",
        "event_type",
        "event_timestamp",
        "distance_km",
        "weight_kg",
        "carrier_id",
        "service_tier",
        "sla_hours",
    ],
)

print(f"Injecting realistic data-quality anomalies into {len(df):,} rows...")
for canon, aliases in HUB_RENAME_MAP.items():
    mask = df["hub_code"] == canon
    idx_to_rename = df[mask].sample(frac=0.15, random_state=42).index
    df.loc[idx_to_rename, "hub_code"] = rng.choice(aliases, size=len(idx_to_rename))

ooo_idx = df.sample(frac=0.025, random_state=43).index
df.loc[ooo_idx, "event_timestamp"] = df.loc[ooo_idx, "event_timestamp"] + pd.to_timedelta(
    rng.integers(2, 24, size=len(ooo_idx)), unit="h"
)

ts_ist = df["event_timestamp"].dt.tz_localize("Asia/Kolkata")
ts_str = ts_ist.dt.strftime("%Y-%m-%d %H:%M:%S%z")
utc_mask = rng.random(len(df)) < 0.20
naive_mask = (~utc_mask) & (rng.random(len(df)) < 0.35)
ts_str[utc_mask] = ts_ist[utc_mask].dt.tz_convert("UTC").dt.strftime("%Y-%m-%dT%H:%M:%SZ")
ts_str[naive_mask] = ts_ist[naive_mask].dt.strftime("%Y-%m-%d %H:%M:%S")
df["event_timestamp"] = ts_str

df.loc[df.sample(frac=0.01, random_state=44).index, "weight_kg"] = np.nan
df.loc[df.sample(frac=0.005, random_state=45).index, "carrier_id"] = np.nan

dup_rows = df.sample(frac=0.005, random_state=46)
df = pd.concat([df, dup_rows], ignore_index=True).sample(frac=1.0, random_state=47).reset_index(drop=True)

df.to_csv(OUTPUT_FILE, index=False)
print(f"Done! Saved {len(df):,} rows to {OUTPUT_FILE}.")
