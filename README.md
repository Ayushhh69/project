# MLOps Batch Job Assessment (Task 0)

This repository contains a minimal, production-grade MLOps-style batch job implemented in Python. It demonstrates reproducibility, observability, and deployment readiness.

## Deliverables

The repository includes:
- `run.py`: The core batch job script.
- `config.yaml`: The YAML run configuration.
- `data.csv`: Synthetic dataset of 10,000 rows with OHLCV columns (generated via helper).
- `requirements.txt`: Python package dependencies.
- `Dockerfile`: Containerization specification.
- `README.md`: Setup, build, run, and design documentation.
- `metrics.json`: Output metrics file from the successful run.
- `run.log`: Detailed application log file from the successful run.

---

## Getting Started

### Local Environment Setup

1. **Prerequisites**: Ensure you have Python 3.9+ installed.
2. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

### Running Locally

To run the pipeline locally, execute the following command:
```bash
python run.py --input data.csv --config config.yaml --output metrics.json --log-file run.log
```

---

## Docker Setup & Execution

You can build and run the pipeline inside Docker to verify deployment readiness.

### 1. Build the Docker Image
```bash
docker build -t mlops-task .
```

### 2. Run the Docker Container
```bash
docker run --rm mlops-task
```

Running this container will automatically:
- Load the bundled `data.csv` and `config.yaml`.
- Execute the pipeline.
- Write `metrics.json` and `run.log` inside the container.
- Print the final metrics JSON structure directly to standard output (`stdout`).
- Exit with status `0` on success and non-zero on failure.

---

## Design Choices & Implementation Details

### Handling of Initial Rows
For the first `window - 1` rows, the rolling mean on `close` yields `NaN` because there is not enough historical data. We handle this consistently by setting the output `signal` to `0` since the conditional check `close > NaN` evaluates to `False`.

### Error Handling & Validation
- **Missing Files**: The pipeline checks if the input CSV and config YAML files exist. If not, it outputs a descriptive error message in `metrics.json` and exits with code `1`.
- **Malformed CSV / Config**: If the YAML is malformed or the CSV is missing columns or rows, the job logs the exception, writes a structured JSON error payload, and exits with code `1`.
- **Reproducibility**: The run is fully deterministic. Standard Python random and Numpy seeds are explicitly set based on the `seed` key parsed from the config YAML.

---

## Example Outputs

### Example Success `metrics.json`
```json
{
  "version": "v1",
  "rows_processed": 10000,
  "metric": "signal_rate",
  "value": 0.4990,
  "latency_ms": 127,
  "seed": 42,
  "status": "success"
}
```

### Example Error `metrics.json`
```json
{
  "version": "v1",
  "status": "error",
  "error_message": "Missing required column: close"
}
```
