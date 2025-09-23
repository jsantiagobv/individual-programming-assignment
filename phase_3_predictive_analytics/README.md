# Phase 3: Predictive Analytics — Decisions and Plan

## Current Decisions

- Target pollutant: NOx (`nox_gt`)
- Horizons:
  - Linear Regression: 6-hour ahead (h=6)
  - SARIMA: 6-hour ahead (h=6)
- Models selected:
  - Foundation: Linear Regression (with engineered lag/rolling features)
  - Advanced: SARIMA/SARIMAX (seasonal hourly model, s=24; optional exog)

## Forecast Outputs

- Linear Regression (h=6): multi-step point forecasts for NOx at t+1..t+6 using aligned anchors (no recursive feedback)
- SARIMA (h=6): multi-step point forecasts for NOx at t+1..t+6 with 95% prediction intervals

Each prediction record includes: input timestamp t, forecast timestamp (t+h), pollutant, horizon_h, y_hat, model name, and version. SARIMA adds y_pi_low/y_pi_high per step.

## Feature Engineering (leakage-safe, minimal for h=6)

- Alignment: target y(t+6); predictors from ≤ t only (closed='left')
- Lags (NOx): t−1, t−3, t−6, t−12, t−18, t−24, t−48
- Rolling (NOx): mean over last 24h
- Optional exogenous (small): CO(t−1), NO2(t−1)
- Temporal (LR only): sin(hour/24), cos(hour/24)
- Missing/gaps: enforce hourly cadence; interpolate ≤3h; drop remaining NaNs after feature build
- Scaling: standardize LR predictors on Train; SARIMA target unscaled; exog unscaled or lightly standardized

Feature definitions:
- nox_lag1: NOx one hour ago; captures immediate persistence.
- nox_lag3: NOx three hours ago; short-term dynamics beyond t−1.
- nox_lag6: NOx six hours ago; aligned with the 6h horizon’s recent history.
- nox_lag12: NOx twelve hours ago; intra-day pattern influence.
- nox_lag18: NOx eighteen hours ago; fills between 12h and daily cycle.
- nox_lag24: NOx twenty-four hours ago; daily (same hour previous day) seasonality.
- nox_lag48: NOx forty-eight hours ago; two-day repeat effects/slow cycles.
- nox_mean_24h: Rolling mean over the past 24h (excluding current hour); local baseline.
- co_lag1: CO one hour ago; cross-pollutant effect (traffic/combustion co-movement).
- no2_lag1: NO2 one hour ago; chemically/operationally related to NOx.
- sin_hour, cos_hour: Cyclical hour-of-day encoding; models diurnal cycle smoothly.

## Data & Splits

- Source: `phase_1_streaming_infrastructure/data/processed/air_quality_clean.csv`
- Chronological split: Train → Validation → Test (e.g., 70/15/15) covering multiple weekly cycles
- Baseline for comparison: naive ŷ(t+6) = NOx(t)
- Metrics: MAE, RMSE, R², sMAPE (reported vs baseline MAE/RMSE)

## Status (Implemented)

- Data preprocessing for training: hourly cadence, ≤3h interpolation, seasonal-band fill, median fallback
- Minimal, leakage-safe features for NOx h=6; standardization for LR
- Chronological Train/Val/Test split; naive baseline
- Training scripts:
  - Linear/Ridge/Lasso auto-select (validation RMSE); artifacts saved to `models/lr/`
  - SARIMA candidate search (validation RMSE); artifacts saved to `models/sarima/`
- Evaluation: MAE, RMSE, R², sMAPE; baseline MAE/RMSE
- Inference utilities (`predictors.py`):
  - LR: aligned-anchor multi-step t+1..t+6 without recursive feedback
  - SARIMA: multi-step with 95% prediction intervals
- Dashboard integration: Forecasts tab loads models via absolute paths, displays model performance metrics (MAE, RMSE, R², sMAPE with baseline comparison), computes next 6 hours, and overlays on recent NOx time series with a forecast table

## Next Steps

1. Implement reusable feature builder for NOx with horizon parameter (6 or 12)
2. Train Linear Regression (h=6) with standardized exogenous features as needed
3. Train SARIMA/SARIMAX (h=6) with small seasonal grid (s=24) and optional exog
4. Persist artifacts (models, scalers, config) and evaluation metrics/plots
5. Add lightweight inference script to generate rolling forecasts (CSV or Kafka topic)

## Notes

- Rationale: Linear Regression is fast, transparent, and works with minimal features; SARIMA adds seasonal structure and prediction intervals
- Scope by choice: no statistical significance tests or confidence intervals for metrics (can be added later if needed)
- Optional future work: ACF/PACF diagnostics, STL decomposition, drift monitoring, significance testing (Diebold–Mariano), bootstrap CIs for metrics

## Install & Train

Common prerequisites:
- Activate env: `conda activate kafka-air-quality`
- Install deps: `pip install -r requirements.txt`
- Data source: `phase_1_streaming_infrastructure/data/processed/air_quality_clean.csv`

Linear Regression family (auto-select best model):
- Run: `python phase_3_predictive_analytics/train_linear_regression.py`
- Optional overrides: `--model linear|ridge|lasso` and `--alphas "0.1,1,10"`

SARIMA (h=6):
- Run: `python phase_3_predictive_analytics/train_sarima.py`

## Training Outputs (Artifacts)
Saved artifacts include model file(s), feature metadata, metrics, data summary, and training logs.

- Linear / Ridge / Lasso (NOx, h=6)
  - Folder: `phase_3_predictive_analytics/models/lr/`
  - `model.pkl`, `scaler.pkl`
  - `features.json` (includes `selected_algo`, `selected_alpha`)
  - `metrics.json`
    - Val/Test: MAE, RMSE, R², sMAPE; naive baseline MAE/RMSE
    - `data_summary`: rows after feature build; Train/Val/Test row counts and time ranges; feature count
  - `training.log` (console-mirrored log of the training steps)

- SARIMA (NOx, h=6)
  - Folder: `phase_3_predictive_analytics/models/sarima/`
  - `model.pkl`, `config.json`
  - `metrics.json` (Val RMSE, and Test MAE/RMSE, R², sMAPE; baseline MAE/RMSE; `data_summary`)
  - `training.log`

- SARIMA (NOx, h=6)
  - Fitted model (pickle)
  - Config: `(p,d,q)×(P,D,Q, s=24)`, target, horizon
  - MAE/RMSE (val/test)


