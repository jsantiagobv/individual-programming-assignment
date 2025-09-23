# Phase 2: Advanced Environmental Data Intelligence and Pattern Analysis

## Objective
Deliver a real-time(ish) streaming analytics dashboard that performs robust EDA on clean air quality data, visualizes temporal patterns, quantifies cross‑pollutant relationships, and detects outliers/anomalies—while handling data quality issues gracefully.

## Why Streamlit?
- Fast iteration and rich interactivity with minimal boilerplate.
- Native session state and forms to control reruns, keeping the current tab and user selections intact.
- First‑class Plotly support for interactive charts.
- Simple deployment and local development workflow.

## How It Works (Data Flow)
1. Phase 1 generates `air_quality_clean.csv` continuously.
2. `streaming_analytics.py` maintains sliding windows, summary stats, correlations, and anomalies.
3. `streaming_dashboard.py` polls the CSV at a controlled interval, caches filtered data, and renders views.
4. Auto‑refresh and manual refresh ensure the dashboard reflects recent data without excessive reruns.

## Project Structure
```
phase_2_data_intelligence/
├── streaming_analytics.py    # Core streaming analytics engine (sliding windows, anomalies)
├── streaming_dashboard.py    # Streamlit dashboard (visualization & interaction)
└── README.md                 # This document
```

## What the Dashboard Shows (Tabs)

### 📈 Time Series
- Full‑width stacked time series for: `CO (mg/m³)`, `NOx (ppb)`, `NO2 (µg/m³)`, `Benzene (µg/m³)`.
- Time‑range selector: Today, Last 7/30/365 days, All data.
- Uses session state to avoid tab jumps when changing range.

### 📊 Statistics
- Summary metrics per pollutant: count, mean, median, std, variance, min, max, quartiles, IQR, skewness, kurtosis, range, CV%.
- Visuals: bar with error bars (mean ± std) and box plots per pollutant.
- Unit awareness: labels reflect units; warning displayed for mixed units.

### 🔗 Correlations
- Correlation heatmap across pollutants for the selected range.
- Statistical significance heatmap (Benjamini–Hochberg FDR‑adjusted q‑values) side‑by‑side with the correlation matrix.
- Interpretation: darker (lower) q‑values indicate stronger evidence of significant correlation.

### 🚨 Anomalies
- Displays anomalies produced by the streaming analytics engine (Z‑score‑based within sliding windows) with timestamps and z‑scores.
- Complements (but differs from) the Outliers tab, which recomputes methods over the selected range.

### 📊 Patterns
- Hourly patterns (mean by hour) and day‑of‑week patterns stacked vertically.
- Seasonal identification chart (monthly means) with clear seasonal bands and annotations.

### 🔍 Outliers
- Methods: Z‑Score (threshold), IQR, Isolation Forest (contamination).
- Per‑pollutant analysis with correct timestamp mapping and X markers at detected outliers.
- Form‑based configuration to prevent disruptive reruns; selections persist via session state.

## Graceful Data Quality Handling
- Phase 1 excludes incomplete or invalid timestamps from the clean file.
- Phase 2 still guards with `errors='coerce'` and filters `NaT` to avoid crashes.
- Environmental parameter ranges align with requirements: temperature allows negatives; humidity metrics exclude negatives only.

## Auto‑Refresh and Performance
- Auto‑refresh with precise timing; manual refresh button available.
- `st.cache_data(ttl=2)` for filtered data; `st.cache_resource` for analytics instance.
- Unique chart keys to prevent visual bleed‑through across tabs.

## How to Run
1. Install deps (conda env recommended):
   - `conda activate kafka-air-quality`
   - `pip install -r requirements.txt`
2. Ensure Phase 1 producer/consumer pipeline is generating `phase_1_streaming_infrastructure/data/processed/air_quality_clean.csv`.
3. Launch the dashboard from the project root:
   - `streamlit run phase_2_data_intelligence/streaming_dashboard.py`
4. Open the provided local URL in your browser.

## Notes & Rationale
- Streamlit chosen for rapid development, interactivity, and session handling.
- CSV polling provides a pragmatic “near real‑time” experience without binding the UI to a broker client. Direct Kafka ingestion can be added later if required.
- Anomalies vs Outliers: anomalies reflect streaming window logic; outliers provide configurable statistical/ML detection over the user‑selected range.

## Dependencies
- streamlit, plotly
- pandas, numpy
- scipy, scikit‑learn
- seaborn, matplotlib (optional for extended EDA)
