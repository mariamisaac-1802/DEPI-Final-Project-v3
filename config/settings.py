"""
Central configuration module for the Hire-to-Retire Data Warehouse Project.
Provides environment-agnostic paths, database connections, and pipeline settings.
"""

from pathlib import Path
import os

# Base directory: resolved relative to this settings file location
BASE_DIR = Path(__file__).resolve().parent.parent

# Data Directories
DATA_DIR = BASE_DIR / "data"
RAW_DATA_DIR = DATA_DIR / "raw"
CLEANED_DATA_DIR = DATA_DIR / "cleaned"
WAREHOUSE_DIR = DATA_DIR / "warehouse"

# Raw Excel Source File
EXCEL_SOURCE_PATH = BASE_DIR / "hire_to_retire_analytics.xlsx"

# Raw Source Data Files (CSV cache with Excel fallback)
RAW_DATA_PATHS = {
    "recruitment": RAW_DATA_DIR / "recruitment.csv",
    "employee_master": RAW_DATA_DIR / "employee_master.csv",
    "performance_timeseries": RAW_DATA_DIR / "performance_timeseries.csv",
    "lifecycle_retention": RAW_DATA_DIR / "lifecycle_retention.csv",
    "monthly_pulse_timeseries": RAW_DATA_DIR / "monthly_pulse_timeseries.csv",
}

# SQLite Warehouse Database Path
DB_PATH = WAREHOUSE_DIR / "hire_to_retire_dw.db"

# Documentation and Output Directories
DOCS_DIR = BASE_DIR / "docs"
NOTEBOOKS_DIR = BASE_DIR / "notebooks"
TESTS_DIR = BASE_DIR / "tests"

# Warehouse SQL/Code Directories
WAREHOUSE_CODE_DIR = BASE_DIR / "warehouse"
STAGING_DIR = WAREHOUSE_CODE_DIR / "staging"
BRONZE_DIR = WAREHOUSE_CODE_DIR / "bronze"
SILVER_DIR = WAREHOUSE_CODE_DIR / "silver"
GOLD_DIR = WAREHOUSE_CODE_DIR / "gold"
GOLD_ML_DIR = WAREHOUSE_CODE_DIR / "gold_ml"
OPS_DIR = WAREHOUSE_CODE_DIR / "ops"
ORCHESTRATION_DIR = BASE_DIR / "orchestration"

# Pipeline Orchestration Settings
DEFAULT_MAX_RETRIES = 3
DEFAULT_RETRY_BACKOFF_SECONDS = 1.0

def ensure_directories():
    """Ensure all required directories exist."""
    for d in [DATA_DIR, RAW_DATA_DIR, CLEANED_DATA_DIR, WAREHOUSE_DIR, DOCS_DIR, NOTEBOOKS_DIR, TESTS_DIR,
              STAGING_DIR, BRONZE_DIR, SILVER_DIR, GOLD_DIR, GOLD_ML_DIR, OPS_DIR, ORCHESTRATION_DIR]:
        d.mkdir(parents=True, exist_ok=True)

if __name__ == "__main__":
    ensure_directories()
    print(f"Base Directory: {BASE_DIR}")
    print(f"Database Path: {DB_PATH}")
    print("All directories verified.")
