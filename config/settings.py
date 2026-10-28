"""
Central configuration module for the No-Exit Strategy Data Warehouse Project.
Provides environment-agnostic paths, database connections, and pipeline settings.
"""

from pathlib import Path # It helps create safe file and folder paths
import os # Used to read environment variables like database settings.

# Base directory: resolved relative to this settings file location
# Finds the location of this file. Then goes up two levels to reach the project root folder.
BASE_DIR = Path(__file__).resolve().parent.parent

# Data Directories
DATA_DIR = BASE_DIR / "data"
RAW_DATA_DIR = DATA_DIR / "raw"
CLEANED_DATA_DIR = DATA_DIR / "cleaned"
WAREHOUSE_DIR = DATA_DIR / "warehouse"

# Raw Excel Source File
EXCEL_SOURCE_PATH = BASE_DIR / "no_exit_strategy_analytics.xlsx"

# Raw Source Data Files (CSV cache with Excel fallback)
# Creates a dictionary (a set of labeled values). Each key is a table name, and each value is the CSV file path.
RAW_DATA_PATHS = {
    "recruitment": RAW_DATA_DIR / "recruitment.csv",
    "employee_master": RAW_DATA_DIR / "employee_master.csv",
    "performance_timeseries": RAW_DATA_DIR / "performance_timeseries.csv",
    "lifecycle_retention": RAW_DATA_DIR / "lifecycle_retention.csv",
    "monthly_pulse_timeseries": RAW_DATA_DIR / "monthly_pulse_timeseries.csv",
}

# Database Configuration (Microsoft SQL Server)
# Legacy/Local DB path retained for reference
DB_PATH = WAREHOUSE_DIR / "no_exit_strategy_dw.db"

# Microsoft SQL Server Settings (Configurable via environment variables)
SQL_SERVER_DRIVER = os.getenv("SQL_SERVER_DRIVER", "ODBC Driver 18 for SQL Server") # Reads the SQL Server driver from environment variables. If not set, it uses the default driver.
SQL_SERVER_HOST = os.getenv("SQL_SERVER_HOST", r".\SQLEXPRESS") # Reads the SQL Server host/server name. Default is the local SQL Server instance: .\SQLEXPRESS
SQL_SERVER_DB = os.getenv("SQL_SERVER_DB", "no_exit_strategy_dw") # Reads the database name. If not set, it uses no_exit_strategy_dw.
SQL_SERVER_TRUSTED = os.getenv("SQL_SERVER_TRUSTED", "yes") # Tells Python whether to use trusted Windows authentication. Default is yes.
SQL_SERVER_USER = os.getenv("SQL_SERVER_USER", "") # Reads the SQL Server username. If not provided, it stays empty.
SQL_SERVER_PASSWORD = os.getenv("SQL_SERVER_PASSWORD", "") # Reads the SQL Server password. If not provided, it stays empty.

# External API Configuration (U.S. Bureau of Labor Statistics & St. Louis Federal Reserve)
BLS_API_KEY = os.getenv("BLS_API_KEY", "09dcabd409b84fb2b4d3be29c10c67b2") # Official BLS Public Data API v2 Registration Key
FRED_API_KEY = os.getenv("FRED_API_KEY", "497a38680596cf60d2951954ebdace09") # Official St. Louis Federal Reserve (FRED) API Key

def get_sql_server_connection_string(database: str = None) -> str:
    """Generate ODBC connection string for Microsoft SQL Server."""
    db = database if database is not None else SQL_SERVER_DB
    # Starts a list of connection settings.
    params = [
        f"DRIVER={{{SQL_SERVER_DRIVER}}}",
        f"SERVER={SQL_SERVER_HOST}",
        f"DATABASE={db}",
        "TrustServerCertificate=yes"
    ]
    if SQL_SERVER_USER and SQL_SERVER_PASSWORD:
        params.extend([f"UID={SQL_SERVER_USER}", f"PWD={SQL_SERVER_PASSWORD}"])
    else:
        params.append("Trusted_Connection=yes")
    return ";".join(params) + ";"

def get_sqlalchemy_connection_url(database: str = None) -> str:
    """Generate SQLAlchemy connection URL for Microsoft SQL Server (mssql+pyodbc)."""
    import urllib.parse # Imports Python’s URL encoding tool. Needed because the connection string contains special characters.
    odbc_str = get_sql_server_connection_string(database) # Calls the previous function to create the ODBC connection string.
    return f"mssql+pyodbc:///?odbc_connect={urllib.parse.quote_plus(odbc_str)}"  # Builds the SQLAlchemy URL. It encodes the ODBC string so it can be used safely in a URL.

# Documentation and Output Directories
DOCS_DIR = BASE_DIR / "docs" # Path to the docs folder.
NOTEBOOKS_DIR = BASE_DIR / "notebooks" # Path to the notebooks folder.
TESTS_DIR = BASE_DIR / "tests" # Path to the tests folder.

# Warehouse SQL/Code Directories
WAREHOUSE_CODE_DIR = BASE_DIR / "warehouse" # Path to the warehouse folder containing SQL scripts and code.
STAGING_DIR = WAREHOUSE_CODE_DIR / "staging" # Path to the staging folder for intermediate data processing.
BRONZE_DIR = WAREHOUSE_CODE_DIR / "bronze" # Path to the bronze folder for raw data storage.
SILVER_DIR = WAREHOUSE_CODE_DIR / "silver" # Path to the silver folder for cleaned data storage.
GOLD_DIR = WAREHOUSE_CODE_DIR / "gold" # Path to the gold folder for processed data storage.
GOLD_ML_DIR = WAREHOUSE_CODE_DIR / "gold_ml" # Path to the gold_ml folder for machine learning data storage.
OPS_DIR = WAREHOUSE_CODE_DIR / "ops" # Path to the operations folder for operational scripts and code.
ORCHESTRATION_DIR = BASE_DIR / "orchestration" # Path to the orchestration folder for pipeline orchestration files.

# Pipeline Orchestration Settings
DEFAULT_MAX_RETRIES = 3 # If a pipeline task fails, it will retry up to 3 times.
DEFAULT_RETRY_BACKOFF_SECONDS = 1.0 # Wait 1 second before retrying after a failure.

# Defines a function that makes sure all needed folders exist.
def ensure_directories():
    """Ensure all required directories exist."""
    for d in [DATA_DIR, RAW_DATA_DIR, CLEANED_DATA_DIR, WAREHOUSE_DIR, DOCS_DIR, NOTEBOOKS_DIR, TESTS_DIR,
              STAGING_DIR, BRONZE_DIR, SILVER_DIR, GOLD_DIR, GOLD_ML_DIR, OPS_DIR, ORCHESTRATION_DIR]:
        d.mkdir(parents=True, exist_ok=True) # Creates each folder if it does not already exist. parents=True: creates parent folders if needed. exist_ok=True: does not crash if the folder already exists.

# Runs only when this file is executed directly as a script, not when imported elsewhere.
if __name__ == "__main__": 
    ensure_directories()
    print(f"Base Directory: {BASE_DIR}")
    print(f"Database Path: {DB_PATH}")
    print("All directories verified.")
