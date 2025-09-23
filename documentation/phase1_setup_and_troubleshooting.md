# Phase 1 — Setup, Architecture, and Troubleshooting Guide

Author: Santiago Bolaños Vega  
Date: 2025-09-22

## Objective
Stand up a real-time streaming pipeline for the UCI Air Quality dataset using Apache Kafka with a Python producer and consumer, micro-batching, robust preprocessing/validation, structured logging, and simple persistence for testing.


## 1) Complete Setup Procedures

### 1.1 System Requirements
- macOS (Apple Silicon M3 Pro validated)
- ≥ 8 GB RAM (18 GB used here)
- Homebrew installed
- Conda (Anaconda/Miniconda)

### 1.2 Conda Environment
```bash
conda create -n kafka-air-quality python=3.12 -y
conda activate kafka-air-quality
pip install kafka-python pandas numpy
```

### 1.3 Apache Kafka (Homebrew, KRaft)
```bash
brew install kafka
brew services start kafka
# To stop: brew services stop kafka
```

### 1.4 Dataset
- Place `AirQualityUCI.csv` in `data/` (raw).
- Note: semicolon-separated (;) and decimal commas (,).

### 1.5 Project Structure (Phase 1)
```
phase_1_streaming_infrastructure/
  config/
    kafka_config.py
  producer.py
  consumer.py
  data_preprocessing.py
  data_validation.py
  monitoring.py
  tests/
    fast_test_producer.py
    fast_test_consumer.py
    test_consumer.py
    quick_test.py
    artifacts/
      processed/
  data/
    processed/
```

### 1.6 Configuration Highlights
- `KAFKA_CONFIG.topic_name = 'air-quality-data'`
- `DATA_CONFIG.simulation_speed` for temporal playback speed
- `CONSUMER_CONFIG.max_poll_records` as micro-batch size

### 1.7 Quick End-to-End Test
```bash
cd phase_1_streaming_infrastructure
python tests/quick_test.py
```
Expected: unit tests pass; producer sends 10 messages; consumer processes 10; CSV at `tests/artifacts/processed/air_quality_test.csv`.

## 2) Architectural Decisions

### Separation of concerns

We split the pipeline by responsibility. The producer focuses on ingestion: it reads the semicolon/decimal‑comma CSV, preserves the raw values, simulates timing, and publishes JSON to Kafka. Keeping the producer simple and stateless makes it easy to run fast and scale out.

The consumer owns data quality and persistence. It reads in small batches, applies preprocessing and validation, writes results, and emits metrics. Concentrating the “clean‑and‑check” logic here fits how streams are typically consumed by multiple downstreams and lets us evolve quality rules without touching ingestion.

### Preprocessing, validation, and observability

Preprocessing and validation live in dedicated modules. This keeps the logic testable on its own, encourages reuse, and makes changes safer. Monitoring and structured logging are part of the design from the start so we can see what’s happening during a live stream, not only after something breaks.

### Temporal simulation and micro‑batching

Temporal simulation uses the dataset’s timestamps scaled by `simulation_speed`. We keep real spacing when we want realism and turn it way up (and cap records) when we want quick feedback. Micro‑batching adds a sweet spot between throughput and latency: small batches reduce Kafka I/O overhead while still feeling near‑real‑time.

### Persistence for Phase 1

For Phase 1, persistence is a simple append‑to‑CSV approach. It’s easy to inspect, grade, and version. Tests write to a `tests/artifacts` path to avoid mixing with “real” outputs and to keep cleanup trivial.

### Locale and message format

Because the dataset uses decimal commas, we read it with the proper separator and defer locale normalization to preprocessing. That preserves provenance in the messages while ensuring consumers produce consistent numerics for analysis. We keep detailed, per‑message logs during this phase to maximize traceability; if logs grow too large, we can add rotation without changing verbosity.


## 3) Troubleshooting Guide

### 3.1 Common Errors
- "ModuleNotFoundError: kafka": install `kafka-python` in the active Conda env.
- Kafka connection errors: ensure `brew services start kafka`; broker at `localhost:9092`.
- Import paths in tests: tests adjust `sys.path` to import modules from parent.

### 3.2 Timeouts in Tests
- Reduce records (`end_idx`) and/or increase `simulation_speed`.
- Quick test uses 120s timeout and only 10 records.

### 3.3 CSV Not Found After Test
- Consumer writes to `tests/artifacts/processed/air_quality_test.csv`.
- Ensure directory exists; quick test creates/validates it.

### 3.4 Decimal Parsing Errors
- Symptom: "Could not convert string '2,6...' to numeric".
- Fix: preprocessing replaces decimal commas, extracts first numeric token, then converts.

### 3.5 Metrics Save Error
- Serialize timestamps as ISO strings in monitoring.

### 3.6 No Messages Consumed
- Confirm producer ran first, topic name matches, and consumer group is configured.

### 3.7 Data Quality Issues
- **High exclusion rate**: Check `data/processed/air_quality_excluded.csv` for exclusion reasons and patterns
- **Missing records**: Verify that excluded records are being tracked properly in the preprocessing logs
- **Unexpected filtering**: Review outlier ranges in `data_preprocessing.py` if too many records are being filtered
 - **Timestamp integrity**: Records with date-only timestamps (YYYY-MM-DD) or unparseable timestamps are excluded by design to keep the clean dataset strictly time-qualified. See `exclusion_reason` values `timestamp_incomplete` and `timestamp_invalid` in the excluded CSV.


## 4) Runbook (Operator Quick Steps)

### Production-like runbook
1. Start Kafka
   - `brew services start kafka`
2. Ensure topic exists (idempotent)
   - `kafka-topics --bootstrap-server localhost:9092 --create --if-not-exists --topic air-quality-data --partitions 1 --replication-factor 1`
3. Activate environment
   - `conda activate kafka-air-quality`
4. Start the consumer (runs continuously)
   - `python consumer.py`
   - Output will append to `data/processed/air_quality_clean.csv` (or your configured path)
   - **Excluded records** will be saved to `data/processed/air_quality_excluded.csv` with detailed exclusion reasons (including `timestamp_incomplete` and `timestamp_invalid`)
5. Start the producer (full stream)
   - `python producer.py`
   - Uses temporal simulation; adjust `simulation_speed` in `config/kafka_config.py`
   - **Consumer runs indefinitely** (no message limit) - processes entire dataset and continues for new messages
6. Monitor health
   - Tail logs: `tail -f consumer.log` and `tail -f producer.log`
   - Check consumer group lag: `kafka-consumer-groups --bootstrap-server localhost:9092 --group air-quality-consumers --describe`
7. Graceful shutdown
   - Ctrl+C in producer/consumer terminals; both handle cleanup and close Kafka clients
8. Rotate/retain artifacts
   - Periodically archive `data/processed/*.csv` and rotate logs if they grow large

### Quick test (optional)
1. `cd phase_1_streaming_infrastructure`
2. `python tests/quick_test.py`
3. Verify `tests/artifacts/processed/air_quality_test.csv`


