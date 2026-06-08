import os
import sys
import json
import time
import argparse
import datetime
import traceback
import random

# We will import pandas, numpy, and yaml. 
# Since they are in requirements.txt, we will import them inside the main logic or at the top.
# If they are missing, we should capture that as an error and output the error JSON.

def write_metrics(output_path, metrics):
    """Writes the metrics dict to output_path as a JSON file."""
    try:
        if output_path:
            # Create directory if it doesn't exist
            out_dir = os.path.dirname(output_path)
            if out_dir:
                os.makedirs(out_dir, exist_ok=True)
            with open(output_path, 'w') as f:
                json.dump(metrics, f, indent=2)
    except Exception as e:
        print(f"CRITICAL: Failed to write metrics file: {e}", file=sys.stderr)

def main():
    start_time = time.perf_counter()
    
    # Parse CLI arguments
    parser = argparse.ArgumentParser(description="MLOps-style batch job")
    parser.add_argument("--input", required=True, help="Path to the input CSV data file")
    parser.add_argument("--config", required=True, help="Path to the config YAML file")
    parser.add_argument("--output", required=True, help="Path to output the metrics JSON file")
    parser.add_argument("--log-file", required=True, help="Path to write the log file")
    
    args = parser.parse_args()
    
    # Setup logging to both file and stdout
    # Ensure log directory exists
    log_dir = os.path.dirname(args.log_file)
    if log_dir:
        os.makedirs(log_dir, exist_ok=True)
        
    import logging
    logger = logging.getLogger("mlops_batch_job")
    logger.setLevel(logging.INFO)
    
    # Formatter
    formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')
    
    # File handler
    file_handler = logging.FileHandler(args.log_file, mode='w')
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)
    
    # Console handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)
    
    # Log job start
    job_start_time_str = datetime.datetime.utcnow().isoformat() + "Z"
    logger.info(f"Job started at {job_start_time_str}")
    
    version = "v1"
    seed = None
    
    try:
        # 1) Load + validate config
        logger.info(f"Loading config from {args.config}")
        if not os.path.exists(args.config):
            raise FileNotFoundError(f"Config file not found: {args.config}")
            
        # Try to import PyYAML
        try:
            import yaml
        except ImportError:
            raise ImportError("PyYAML is not installed. Please install dependencies from requirements.txt.")
            
        try:
            with open(args.config, 'r') as f:
                config = yaml.safe_load(f)
        except Exception as e:
            raise ValueError(f"Failed to parse config YAML: {e}")
            
        if not isinstance(config, dict):
            raise ValueError("Invalid config structure: must be a YAML dictionary")
            
        # Validate required fields
        required_fields = ["seed", "window", "version"]
        for field in required_fields:
            if field not in config:
                raise ValueError(f"Missing required config field: {field}")
                
        version = config["version"]
        seed = config["seed"]
        window = config["window"]
        
        # Validate values
        if not isinstance(version, str) or not version.strip():
            raise ValueError("Config field 'version' must be a non-empty string")
        if not isinstance(seed, int):
            raise ValueError("Config field 'seed' must be an integer")
        if not isinstance(window, int) or window <= 0:
            raise ValueError("Config field 'window' must be a positive integer")
            
        logger.info(f"Config loaded and validated successfully: seed={seed}, window={window}, version={version}")
        
        # Set seeds for reproducibility
        random.seed(seed)
        try:
            import numpy as np
            import pandas as pd
            np.random.seed(seed)
            logger.info("Random seeds set for reproducibility (standard random + numpy)")
        except ImportError:
            raise ImportError("numpy or pandas is not installed. Please install dependencies from requirements.txt.")
            
        # 2) Load + validate dataset
        logger.info(f"Loading dataset from {args.input}")
        if not os.path.exists(args.input):
            raise FileNotFoundError(f"Input data file not found: {args.input}")
            
        if os.path.getsize(args.input) == 0:
            raise ValueError("Input dataset file is empty")
            
        try:
            # Load CSV
            df = pd.read_csv(args.input)
        except Exception as e:
            raise ValueError(f"Invalid CSV format or unable to read input file: {e}")
            
        if df.empty:
            raise ValueError("Loaded dataset is empty (contains no rows)")
            
        # Check required column 'close' case-insensitively
        close_col = None
        for col in df.columns:
            if col.strip().lower() == 'close':
                close_col = col
                break
                
        if not close_col:
            raise ValueError("Missing required column: close")
            
        # Normalize column name to 'close' for internal processing
        if close_col != 'close':
            df = df.rename(columns={close_col: 'close'})
            
        # Ensure 'close' column contains numeric data
        df['close'] = pd.to_numeric(df['close'], errors='coerce')
        if df['close'].isnull().all():
            raise ValueError("The 'close' column does not contain any valid numeric values")
        if df['close'].isnull().any():
            logger.warning("The 'close' column contains missing or non-numeric values. They will be ignored in calculations.")
            
        logger.info(f"Dataset loaded successfully with {len(df)} rows")
        
        # 3) Rolling mean
        logger.info(f"Computing rolling mean on close with window size {window}")
        # Compute rolling mean
        df['rolling_mean'] = df['close'].rolling(window=window).mean()
        
        # 4) Signal Generation
        logger.info("Generating binary signals based on close price vs rolling mean")
        # Define signal logic: close > rolling_mean => 1, else 0
        # For the first window-1 rows, rolling_mean is NaN, so close > rolling_mean evaluates to False => 0.
        # This is a consistent, deterministic handling of the initial rows.
        df['signal'] = (df['close'] > df['rolling_mean']).astype(int)
        
        # 5) Metrics + timing
        rows_processed = len(df)
        signal_rate = float(df['signal'].mean())
        
        # End timer
        end_time = time.perf_counter()
        latency_ms = (end_time - start_time) * 1000.0
        
        # Format success metrics
        metrics = {
            "version": version,
            "rows_processed": rows_processed,
            "metric": "signal_rate",
            "value": round(signal_rate, 4),
            "latency_ms": int(round(latency_ms)),
            "seed": seed,
            "status": "success"
        }
        
        logger.info(f"Processing complete. Rows: {rows_processed}, Signal Rate: {metrics['value']:.4f}, Latency: {metrics['latency_ms']} ms")
        logger.info(f"Writing success metrics to {args.output}")
        write_metrics(args.output, metrics)
        
        # Print metrics JSON to stdout as required
        print(json.dumps(metrics, indent=2))
        
        logger.info("Job ended successfully - Status: success")
        sys.exit(0)
        
    except Exception as e:
        # Error handling & logging
        err_msg = str(e)
        logger.error(f"Job failed: {err_msg}")
        logger.error(traceback.format_exc())
        
        # Construct error JSON
        metrics = {
            "version": version,
            "status": "error",
            "error_message": err_msg
        }
        
        # Write metrics in case of error
        try:
            write_metrics(args.output, metrics)
        except Exception:
            pass
            
        # Print error metrics JSON to stdout
        print(json.dumps(metrics, indent=2))
        
        logger.info("Job ended with failures - Status: error")
        sys.exit(1)

if __name__ == "__main__":
    main()
