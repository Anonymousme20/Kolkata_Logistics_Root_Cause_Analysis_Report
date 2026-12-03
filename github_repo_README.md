# Kolkata Freight Operations — Logistics Root-Cause Analysis

**Author:** Yogini Kumari  
**Program:** Logistics Data Analyst Internship in Kolkata (YuvaIntern)  
**Dataset Scale:** 1,507,500 raw warehouse/transit scan events | 250,000 shipments | 12 canonical hubs  

---

## 1. Executive Summary & Problem Statement
Over a two-quarter operating window (May–October 2025), a Kolkata freight trucking network experienced a sharp decline in **On-Time In-Full (OTIF)** delivery performance, with department heads blaming competing causes (monsoon disruption, October festive order surges, hub renames, or carrier performance).

By ingesting, cleaning, and normalizing **1,507,500 raw scan logs** into a clean **250,000-shipment** analytical table across 12 canonical hubs, this project isolates the causal drivers of the downturn:
- **Clean Operational Baseline OTIF:** `86.9%` (May–June pre-monsoon observed average: `68.7%`)
- **Monsoon Trough OTIF (July–September):** `27.0%` (`-41.7 pp` drop vs. May–June)
- **October Recovery OTIF:** `69.3%` (proving the downturn was not driven by an October festive surge)
- **Quarter-over-Quarter Shift:** `54.6%` in Q1 (May–Jul) vs. `40.0%` in Q2 (Aug–Oct)
- **Driver Tree Variance Explained:** **`94.4%`** (surpassing the `80%` project benchmark)

---

## 2. Pre-Analysis Hypothesis Log (Accepted & Rejected)

| ID | Hypothesis | Statistical Test & Slice | Result & Evidence | Impact Share |
| :--- | :--- | :--- | :--- | :--- |
| **H1** | Monsoon rainfall & corridor flooding (Jul–Sep) drive a major seasonal OTIF drop. | Welch t-test & Chi-square (Jul–Sep vs. May–Jun) | **ACCEPTED** — OTIF falls `68.7% -> 27.0%` (`-41.7 pp`); `+7.8h` mean transit; `t = 108.0, p < 0.0001`. | **54.4%** |
| **H2** | Structural congestion at Dankuni, Taratala, and Siliguri delays shipments year-round. | Welch t-test & OLS (3 target hubs vs. 9 others) | **ACCEPTED** — OTIF is `18.5 pp` lower (`32.7%` vs. `51.2%`); `+14.4h` delay; `t = 155.6, p < 0.0001`. | **9.5%** |
| **H3** | Carrier C and Carrier D reliability lags Carrier A and Carrier B. | Welch t-test & Chi-square (Carrier C/D vs. A/B) | **ACCEPTED** — Carrier C/D OTIF is `27.3 pp` lower (`29.8%` vs. `57.0%`); `chi2 = 16,968, p < 0.0001`. | **24.2%** |
| **H4** | Heavy freight (`>500 kg`) suffers loading/unloading dwell bottlenecks. | Welch t-test (`>500 kg` vs. `<=500 kg`) | **ACCEPTED** — Heavy loads have `21.6 pp` lower OTIF (`28.3%` vs. `50.0%`); `+4.7h` delay; `t = 44.5, p < 0.0001`. | **6.4%** |
| **H5** | October festive-season order surge caused the two-quarter collapse. | Monthly cohort comparison (Oct vs. Jul–Sep) | **REJECTED** — October OTIF rebounded to `69.3%` (`+42.3 pp` above Jul–Sep trough). | **0.0%** |
| **H6** | Hub renames & mixed timezones/out-of-order scans caused physical delivery failures. | Pre- vs. post-ETL audit on 1,507,500 scans | **REJECTED** — 15% hub aliases, 20% UTC / 28% naive timestamps, 2.5% inverted scans, and 0.5% dupes distorted dashboards only. | **0.0% (Data Artifact)** |

---

## 3. Repository Structure

```text
kolkata-logistics-root-cause-analysis/
├── README.md                                         # Project overview, methodology & findings
├── requirements.txt                                  # Python dependencies
├── generate_data.py                                  # Reproducible 1.5M-row dataset generator
├── logistics_rca_analysis.py                         # ETL cleaning, statistical tests, driver tree & SPC alerts
└── Kolkata_Logistics_Root_Cause_Analysis.ipynb       # Interactive Jupyter / Google Colab notebook
```

---

## 4. Quickstart Instructions

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Generate the raw 1.5M-row scan dataset (kolkata_freight_scans_1_5m.csv)
python generate_data.py

# 3. Run the ETL cleaning, statistical tests, driver tree decomposition, and early-warning check
python logistics_rca_analysis.py
```

---

## 5. Key Management Recommendations (Named Owners & Targets)
1. **Hub Congestion (`KOL_DANKUNI`, `KOL_TARATALA`, `KOL_SILIGURI`) — Owner: R. Chatterjee (Regional Hub Head):** Add 2 dedicated night cross-dock shifts and automated bay scheduling to cut mean hub transit penalty by `4.5 hrs` and lift hub OTIF from `~37%` to `>=55%` within 6 weeks.
2. **Carrier C & D Underperformance — Owner: S. Banerjee (Fleet Procurement Lead):** Enforce SLA penalty clauses and reallocate `15%` of trunk volume to Carrier A & B to reduce transit lag from `+6.0 hrs` to `<=+2.0 hrs` next quarter.
3. **Heavy Freight (`>500 kg`) — Owner: A. Mukherjee (Linehaul Dispatch Mgr):** Pre-assign hydraulic tail-lift vehicles and dedicated staging lanes to lift `>500 kg` OTIF by `+12 pp` within 30 days.
4. **4-Week Early-Warning SOP — Owner: P. Sen (Control Tower Lead):** Deploy automated weekly Statistical Process Control (SPC) alerts (`<42.2%` weekly OTIF, which triggered during the week of July 7—more than 4 weeks ahead of the August–September trough).
5. **Master Data Governance — Owner: D. Dasgupta (Logistics IT / BI Lead):** Enforce canonical hub IDs, ISO-8601 UTC/IST timestamps, and `scan_id` uniqueness checks (`<0.1%` anomaly rate within 3 weeks).
