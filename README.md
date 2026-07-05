# 💧 AquaMind — Bangalore Water Decision Intelligence

**GenAI Academy APAC Edition, Cohort 2.0 — Prototype Submission**

AquaMind turns fragmented water data — sump levels, borewell yield, tanker logs, and rainfall — into daily, explainable "should I book a tanker today?" decisions for apartment facility managers and RWAs across Bangalore.

## Live Demo
🔗 **[https://aquamind-dashboard-668096641762.asia-south1.run.app](https://aquamind-dashboard-668096641762.asia-south1.run.app)**

## The Problem

Bangalore faces a real, well-documented water security crisis — the city extracts roughly 800 MLD of groundwater against falling supply, and nearly half of Bangalore Urban's borewells have gone dry. Apartment facility managers currently book tankers *reactively*, after the sump is already critically low, leading to panic-pricing and avoidable shortages. There's no visibility into consumption trends, borewell decline, or rainfall-driven relief until it's too late.

## What AquaMind Does

- **Ingests** real historical rainfall (Open-Meteo API) and ward-level groundwater/borewell statistics (calibrated from OpenCity, CGWB, and the Citizen Matters Water Security Index)
- **Simulates** building-level sump, consumption, and tanker-booking behavior across 2,000 buildings in 5 real Bangalore wards, calibrated to match real-world extraction and cost patterns
- **Accelerates** feature engineering (rolling consumption, yield trends, days-until-empty) using NVIDIA RAPIDS (`cudf.pandas`) — benchmarked at **1.9x–4.5x faster** than pandas on 1.46M rows across multiple runs (typical ~3x), reflecting normal GPU warm-up variance
- **Decides**, not just predicts — a rules-based decision engine outputs BOOK TANKER TODAY / MONITOR CLOSELY / WAIT / NO ACTION NEEDED with plain-language reasoning
- **Explains**, via a Gemini-powered "Ask AquaMind why" feature that generates natural-language explanations grounded in each building's real data
- **Visualizes** through a live Streamlit dashboard: KPIs, ward-level tanker demand, 30-day sump trend charts, and cost-of-inaction analysis (proactive vs. reactive booking cost)

## Architecture

```
Real rainfall (Open-Meteo)  ─┐
                              ├──> Cloud Storage ──> BigQuery ──> cuDF/RAPIDS
Synthetic building data     ─┘                                         │
                                                          (feature engineering + forecast)
                                                                       │
                                                                       ▼
                                                  Decision Engine (rules + reasoning)
                                                                       │
                                                                       ▼
                                        Streamlit Dashboard (Cloud Run) + Gemini explainability
```

## Tech Stack

**Google Cloud:** BigQuery, Cloud Storage, Cloud Run, Vertex AI (Gemini)
**NVIDIA:** RAPIDS cuDF / cudf.pandas (benchmarked on Google Colab T4 GPU)

## Data Sources

- Real: [Open-Meteo Historical & Forecast Weather API](https://open-meteo.com/)
- Real (calibration): [OpenCity Bengaluru Data Portal](https://data.opencity.in), CGWB Bangalore Urban District Booklet, Citizen Matters Water Security Index
- Synthetic: Building-level sump/consumption/tanker data, generated and calibrated to match the real ward-level statistics above (no public source exists for per-building telemetry)

## Repository Structure

```
├── app/
│   ├── app.py                  # Streamlit dashboard
│   ├── requirements.txt
│   ├── Dockerfile
│   └── .streamlit/
│       └── config.toml         # Custom theme
├── notebooks/
│   └── aquamind_blr.ipynb      # Data generation, calibration, and GPU benchmark (Colab, T4 GPU)
├── bangalore_rainfall.csv      # Raw pulled rainfall data (Open-Meteo)
└── README.md
```

## Running Locally

```bash
cd app
pip install -r requirements.txt
streamlit run app.py
```

Requires a GCP project with BigQuery access and the tables populated (see `notebooks/aquamind_blr.ipynb` for data generation and loading).

## Deployment

Deployed on Google Cloud Run, built directly from source:

```bash
cd app
gcloud run deploy aquamind-dashboard --source . --region asia-south1 --allow-unauthenticated --memory 1Gi
```

## Team

AquaMind — Gen AI Academy APAC Edition, Cohort 2.0

## License

MIT — see [LICENSE](LICENSE)