# Phase 1 — Preprocessing Methodology (with Business Justification)

Author: Santiago Bolaños Vega  
Date: 2025-09-22

## Objective
Define a robust, streaming-friendly preprocessing pipeline that converts raw sensor messages into clean, validated, and feature-rich records suitable for analysis and modeling.

## 1) Data Characteristics & Challenges

- Source: UCI Air Quality Dataset (roadside monitoring, 2004–2005)
- Format: Semicolon-separated values; decimal commas (European locale)
- Issues: Missing sentinel values, mixed types, occasional outliers, temporal continuity matters

Business impact:
 - Incorrect parsing (decimal commas) yields wrong magnitudes, which leads to invalid insights.
- Missingness/outliers can bias models.
- Sensor drift/failures must be detectable early.

## 2) Processing Order (Batch of Messages)

1. Assemble inputs
   - Collect Kafka JSON messages and convert to a DataFrame.

2. Type normalization (first)
   - Numeric fields: replace decimal comma with dot; extract the first numeric token; convert to numeric.
   - Timestamp: parse to datetime; if the timestamp is incomplete (date-only) or unparseable, the record is excluded (captured in excluded file with reason).
   - Rationale: Ensures downstream steps operate on true numerics and strictly valid timestamps; malformed temporal records are not carried into the clean dataset.

3. Missing-value handling
   - Drop completely empty rows (all missing sentinel values) entirely.
   - Replace remaining missing sentinel values with NaN.
   - Imputation strategies for partial missingness:
     - Pollutants (CO, NOx, NO2, Benzene): forward-fill then mean — preserves continuity while avoiding long gaps.
     - Environmental (T, RH, AH): linear interpolation then mean — smooths short gaps consistent with physical dynamics.
     - Others: mean — simple and stable default.
   - Rationale: Completely empty rows are meaningless; partial missingness gets imputed to keep time series coherent.

4. Outlier and timestamp integrity cleaning
   - Drop rows with values outside expected physical ranges per field:
     - CO (co_gt): 0-50 mg/m³
     - NOx (nox_gt): 0-1000 ppb  
     - NO2 (no2_gt): 0-500 µg/m³
     - Benzene (benzene_gt): 0-50 µg/m³
     - Temperature: no limits (can be negative in winter)
     - Relative Humidity: ≥0% (no upper limit)
     - Absolute Humidity: ≥0 g/m³ (no upper limit)
   - Timestamp integrity: rows with date-only timestamps (YYYY-MM-DD) or unparseable timestamps are excluded.
   - **Excluded records tracking**: All dropped records (empty rows + outliers + timestamp integrity) are captured with exclusion reasons and saved to `data/processed/air_quality_excluded.csv` for audit purposes.
   - Rationale: These ranges represent realistic physical limits; values outside indicate sensor malfunctions or data corruption that would skew analysis. Temperature has no limits to preserve all weather conditions including winter temperatures. Other environmental parameters only exclude negative values to preserve extreme weather events while still catching invalid readings. Tracking exclusions enables data quality monitoring and debugging.

5. Feature engineering (lightweight)
   - Temporal: hour, day_of_week, month, season — captures daily/weekly/seasonal patterns.
   - Indices:
     - Air Quality Index (simple weighted proxy using CO/NOx/NO2) scaled to 0–100.
     - Comfort Index (temperature and RH) scaled to 0–100.
   - Rationale: Readable single-number proxies that aid EDA and early modeling.

6. Validation & quality scoring (in downstream validation module)
   - Range checks, consistency checks (e.g., NOx ≥ NO2), completeness score.
   - Quality score: begin at 1.0; deduct for missingness, range, and consistency issues; clip to [0,1].
   - Rationale: Enables filtering low-quality records and monitoring sensor health.

7. Persistence
   - Append to CSV: first batch with headers, then rows without headers.
   - Normal runs: `data/processed/air_quality_clean.csv`
   - Test runs: `tests/artifacts/processed/air_quality_test.csv`
   - **Excluded records**: `data/processed/air_quality_excluded.csv` (with exclusion reasons and details)
   - Consumer automatically creates output directories as needed.
   - **Rationale**: Dual-file approach enables comprehensive data auditing - clean data for analysis, excluded data for quality monitoring and debugging.


## 3) Detailed Field Handling

Numeric fields:
- co_gt, pt08_s1_co, nmhc_gt, c6h6_gt, pt08_s2_nmhc,
  nox_gt, pt08_s3_nox, no2_gt, pt08_s4_no2, pt08_s5_o3,
  temperature, relative_humidity, absolute_humidity

Steps:
- Normalize locale: change comma to dot; extract the first decimal token; use `to_numeric(errors='coerce')`.
- Replace missing sentinel values with NaN; impute as per class.
- Outlier filter using expected ranges.

Temporal fields:
- only fully qualified timestamps (with time) are retained; derived features: hour, day_of_week, month, season.

## 4) Business Justification Summary

- Locale normalization: avoids systematic numeric bias, essential for correctness.
- Imputation: minimizes data loss while respecting temporal continuity.
- Outlier removal: mitigates sensor spikes that can distort models.
- Indices: aid interpretability and quick EDA; not regulatory AQI, but useful proxies.
- Quality score: enforces trust in downstream analytics and supports alerting.

## 5) Observability & Debuggability

- Per-message logs (producer, consumer) for full traceability.
- Preprocessing logs: raw preview; numeric BEFORE/AFTER samples; NaN counts.
- Consumer metrics: batch sizes, processing time, validation summary.



