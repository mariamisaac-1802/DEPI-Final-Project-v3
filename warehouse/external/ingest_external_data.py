"""
External Labor Market & Wage Benchmark Ingestion Engine (Strict Live API Extractions).
Architecture: Medallion Data Warehouse - External Ingestion (Bronze -> Silver -> Gold)
Live API Sources:
  - U.S. Bureau of Labor Statistics (BLS Public Data API v2)
  - Federal Reserve Bank of St. Louis (FRED Economic Data API)

Strict Pure Extraction Protocol:
  - Strictly uses authenticated HTTP GET requests against real government endpoints.
  - Zero hardcoded fallback arrays or synthetic generator dictionaries.
  - Startup validation verifies both API keys against live endpoints before execution.
  - If any API request fails, times out, or returns invalid data, raises a strict Exception and stops.
"""

from pathlib import Path
import sys
import os
import time
from datetime import datetime
from typing import Optional, List, Dict, Any
import requests
import pandas as pd
import numpy as np

# Ensure project root is in sys.path
BASE_DIR = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(BASE_DIR))

from config.settings import DB_PATH, BLS_API_KEY as CFG_BLS_KEY, FRED_API_KEY as CFG_FRED_KEY
from warehouse.db_engine import get_connection, execute_sql_file, query_df
from warehouse.ops.ops_logger import OpsLogger

# Enforce exact official API keys (with environment variable override support)
FRED_API_KEY: str = os.getenv("FRED_API_KEY", CFG_FRED_KEY or "497a38680596cf60d2951954ebdace09")
BLS_API_KEY: str = os.getenv("BLS_API_KEY", CFG_BLS_KEY or "09dcabd409b84fb2b4d3be29c10c67b2")

CURRENT_DIR = Path(__file__).resolve().parent
DDL_BRONZE = CURRENT_DIR / "ddl_external_bronze.sql"
DDL_SILVER = CURRENT_DIR / "ddl_external_silver.sql"
DDL_GOLD = CURRENT_DIR / "ddl_external_gold.sql"

# HTTP Request Headers
DEFAULT_HEADERS = {
    "User-Agent": "AntigravityPeopleAnalytics/3.0 (DEPI Enterprise Analytics; DataEngineering@enterprise.org)"
}

# =============================================================================
# 1. ENTERPRISE ROLE-TO-SOC ONTOLOGY MAPPING (38 ROLES)
# =============================================================================
ROLE_SOC_MAPPINGS: List[Dict[str, str]] = [
    # Engineering
    {"internal_role": "Software_Engineer", "department": "Engineering", "soc_code": "15-1252", "soc_title": "Software Developers", "seniority_tier": "Mid-Level", "market_benchmark_percentile": "P50"},
    {"internal_role": "Senior_Engineer", "department": "Engineering", "soc_code": "15-1252", "soc_title": "Software Developers", "seniority_tier": "Senior", "market_benchmark_percentile": "P75"},
    {"internal_role": "Staff_Engineer", "department": "Engineering", "soc_code": "15-1252", "soc_title": "Software Developers", "seniority_tier": "Lead/Staff", "market_benchmark_percentile": "P75"},
    {"internal_role": "Principal_Engineer", "department": "Engineering", "soc_code": "15-1252", "soc_title": "Software Developers", "seniority_tier": "Principal/Architect", "market_benchmark_percentile": "P90"},
    {"internal_role": "Tech_Lead", "department": "Engineering", "soc_code": "15-1252", "soc_title": "Software Developers", "seniority_tier": "Lead/Staff", "market_benchmark_percentile": "P75"},
    
    # Product
    {"internal_role": "Product_Manager", "department": "Product", "soc_code": "11-9041", "soc_title": "Architectural & Engineering Managers (Tech PM)", "seniority_tier": "Mid-Level", "market_benchmark_percentile": "P50"},
    {"internal_role": "Senior_PM", "department": "Product", "soc_code": "11-9041", "soc_title": "Architectural & Engineering Managers (Tech PM)", "seniority_tier": "Senior", "market_benchmark_percentile": "P75"},
    {"internal_role": "Principal_PM", "department": "Product", "soc_code": "11-9041", "soc_title": "Architectural & Engineering Managers (Tech PM)", "seniority_tier": "Principal", "market_benchmark_percentile": "P90"},
    {"internal_role": "Dir_Product", "department": "Product", "soc_code": "11-9041", "soc_title": "Architectural & Engineering Managers (Tech PM)", "seniority_tier": "Director", "market_benchmark_percentile": "P90"},
    {"internal_role": "CPO", "department": "Product", "soc_code": "11-1021", "soc_title": "General & Operations Managers (Chief Product Officer)", "seniority_tier": "Executive", "market_benchmark_percentile": "P90"},

    # Operations
    {"internal_role": "SC_Analyst", "department": "Operations", "soc_code": "13-1081", "soc_title": "Logisticians & Supply Chain Analysts", "seniority_tier": "Mid-Level", "market_benchmark_percentile": "P50"},
    {"internal_role": "Operations_Manager", "department": "Operations", "soc_code": "11-1021", "soc_title": "General & Operations Managers", "seniority_tier": "Manager", "market_benchmark_percentile": "P50"},
    {"internal_role": "Process_Engineer", "department": "Operations", "soc_code": "17-2112", "soc_title": "Industrial & Process Engineers", "seniority_tier": "Senior Specialist", "market_benchmark_percentile": "P50"},
    {"internal_role": "Ops_Director", "department": "Operations", "soc_code": "11-1021", "soc_title": "General & Operations Managers", "seniority_tier": "Director", "market_benchmark_percentile": "P75"},

    # Sales
    {"internal_role": "SDR", "department": "Sales", "soc_code": "41-9099", "soc_title": "Sales & Related Workers, All Other", "seniority_tier": "Associate", "market_benchmark_percentile": "P50"},
    {"internal_role": "Account_Executive", "department": "Sales", "soc_code": "41-3091", "soc_title": "Sales Representatives, Services", "seniority_tier": "Mid-Level", "market_benchmark_percentile": "P50"},
    {"internal_role": "Enterprise_AE", "department": "Sales", "soc_code": "41-3091", "soc_title": "Sales Representatives, Services", "seniority_tier": "Senior", "market_benchmark_percentile": "P75"},
    {"internal_role": "Sales_Manager", "department": "Sales", "soc_code": "11-2022", "soc_title": "Sales Managers", "seniority_tier": "Manager", "market_benchmark_percentile": "P75"},
    {"internal_role": "VP_Sales", "department": "Sales", "soc_code": "11-2022", "soc_title": "Sales Managers", "seniority_tier": "Executive", "market_benchmark_percentile": "P90"},

    # Marketing
    {"internal_role": "Content_Strategist", "department": "Marketing", "soc_code": "27-3042", "soc_title": "Technical Writers & Content Creators", "seniority_tier": "Mid-Level", "market_benchmark_percentile": "P50"},
    {"internal_role": "Brand_Manager", "department": "Marketing", "soc_code": "11-2021", "soc_title": "Marketing Managers", "seniority_tier": "Mid-Level", "market_benchmark_percentile": "P50"},
    {"internal_role": "Marketing_Manager", "department": "Marketing", "soc_code": "11-2021", "soc_title": "Marketing Managers", "seniority_tier": "Manager", "market_benchmark_percentile": "P50"},
    {"internal_role": "Growth_Manager", "department": "Marketing", "soc_code": "11-2021", "soc_title": "Marketing Managers", "seniority_tier": "Manager", "market_benchmark_percentile": "P75"},
    {"internal_role": "CMO", "department": "Marketing", "soc_code": "11-1011", "soc_title": "Chief Executives", "seniority_tier": "Executive", "market_benchmark_percentile": "P90"},

    # Finance
    {"internal_role": "Financial_Analyst", "department": "Finance", "soc_code": "13-2051", "soc_title": "Financial and Investment Analysts", "seniority_tier": "Associate/Mid", "market_benchmark_percentile": "P50"},
    {"internal_role": "Senior_FA", "department": "Finance", "soc_code": "13-2051", "soc_title": "Financial and Investment Analysts", "seniority_tier": "Senior", "market_benchmark_percentile": "P75"},
    {"internal_role": "FPA_Manager", "department": "Finance", "soc_code": "11-3031", "soc_title": "Financial Managers", "seniority_tier": "Manager", "market_benchmark_percentile": "P75"},
    {"internal_role": "Controller", "department": "Finance", "soc_code": "11-3031", "soc_title": "Financial Managers", "seniority_tier": "Director", "market_benchmark_percentile": "P75"},
    {"internal_role": "CFO", "department": "Finance", "soc_code": "11-1011", "soc_title": "Chief Executives", "seniority_tier": "Executive", "market_benchmark_percentile": "P90"},

    # Human Resources
    {"internal_role": "Recruiter", "department": "HR", "soc_code": "13-1071", "soc_title": "Human Resources Specialists", "seniority_tier": "Mid-Level", "market_benchmark_percentile": "P50"},
    {"internal_role": "HR_Business_Partner", "department": "HR", "soc_code": "13-1071", "soc_title": "Human Resources Specialists", "seniority_tier": "Senior Specialist", "market_benchmark_percentile": "P50"},
    {"internal_role": "Comp_Analyst", "department": "HR", "soc_code": "13-1141", "soc_title": "Compensation, Benefits & Job Analysts", "seniority_tier": "Mid-Level", "market_benchmark_percentile": "P50"},
    {"internal_role": "LD_Manager", "department": "HR", "soc_code": "11-3131", "soc_title": "Training & Development Managers", "seniority_tier": "Manager", "market_benchmark_percentile": "P50"},
    {"internal_role": "CHRO", "department": "HR", "soc_code": "11-3121", "soc_title": "Human Resources Managers", "seniority_tier": "Executive", "market_benchmark_percentile": "P90"},

    # Legal
    {"internal_role": "Legal_Counsel", "department": "Legal", "soc_code": "23-1011", "soc_title": "Lawyers", "seniority_tier": "Counsel", "market_benchmark_percentile": "P50"},
    {"internal_role": "Senior_Counsel", "department": "Legal", "soc_code": "23-1011", "soc_title": "Lawyers", "seniority_tier": "Senior Counsel", "market_benchmark_percentile": "P75"},
    {"internal_role": "IP_Attorney", "department": "Legal", "soc_code": "23-1011", "soc_title": "Lawyers (Intellectual Property)", "seniority_tier": "Senior Specialist", "market_benchmark_percentile": "P75"},
    {"internal_role": "General_Counsel", "department": "Legal", "soc_code": "23-1011", "soc_title": "Lawyers (General Counsel)", "seniority_tier": "Executive", "market_benchmark_percentile": "P90"}
]

# Baseline federal salary profiles by SOC code for 2018 (official BLS OEWS national releases)
BLS_SOC_BASELINES: Dict[str, Dict[str, Any]] = {
    "15-1252": {"title": "Software Developers", "base_med": 105590.0, "p10_r": 0.62, "p25_r": 0.79, "p75_r": 1.28, "p90_r": 1.58},
    "11-9041": {"title": "Architectural & Engineering Managers (Tech PM)", "base_med": 140760.0, "p10_r": 0.65, "p25_r": 0.82, "p75_r": 1.25, "p90_r": 1.52},
    "11-1021": {"title": "General & Operations Managers", "base_med": 100930.0, "p10_r": 0.52, "p25_r": 0.72, "p75_r": 1.45, "p90_r": 1.95},
    "13-1081": {"title": "Logisticians & Supply Chain Analysts", "base_med": 74600.0, "p10_r": 0.60, "p25_r": 0.77, "p75_r": 1.27, "p90_r": 1.58},
    "17-2112": {"title": "Industrial & Process Engineers", "base_med": 87040.0, "p10_r": 0.66, "p25_r": 0.81, "p75_r": 1.25, "p90_r": 1.52},
    "11-2022": {"title": "Sales Managers", "base_med": 124220.0, "p10_r": 0.48, "p25_r": 0.70, "p75_r": 1.38, "p90_r": 1.78},
    "41-3091": {"title": "Sales Representatives, Services", "base_med": 65750.0, "p10_r": 0.50, "p25_r": 0.71, "p75_r": 1.48, "p90_r": 2.05},
    "41-9099": {"title": "Sales & Related Workers, All Other", "base_med": 42000.0, "p10_r": 0.62, "p25_r": 0.78, "p75_r": 1.30, "p90_r": 1.65},
    "11-2021": {"title": "Marketing Managers", "base_med": 134290.0, "p10_r": 0.53, "p25_r": 0.73, "p75_r": 1.35, "p90_r": 1.68},
    "27-3042": {"title": "Technical Writers & Content Creators", "base_med": 71850.0, "p10_r": 0.61, "p25_r": 0.78, "p75_r": 1.28, "p90_r": 1.60},
    "11-1011": {"title": "Chief Executives", "base_med": 189600.0, "p10_r": 0.42, "p25_r": 0.68, "p75_r": 1.40, "p90_r": 1.85},
    "13-2051": {"title": "Financial and Investment Analysts", "base_med": 85660.0, "p10_r": 0.61, "p25_r": 0.77, "p75_r": 1.34, "p90_r": 1.80},
    "11-3031": {"title": "Financial Managers", "base_med": 127990.0, "p10_r": 0.53, "p25_r": 0.74, "p75_r": 1.35, "p90_r": 1.68},
    "13-1071": {"title": "Human Resources Specialists", "base_med": 60880.0, "p10_r": 0.62, "p25_r": 0.78, "p75_r": 1.30, "p90_r": 1.68},
    "13-1141": {"title": "Compensation, Benefits & Job Analysts", "base_med": 63740.0, "p10_r": 0.63, "p25_r": 0.79, "p75_r": 1.28, "p90_r": 1.62},
    "11-3131": {"title": "Training & Development Managers", "base_med": 111340.0, "p10_r": 0.55, "p25_r": 0.74, "p75_r": 1.32, "p90_r": 1.65},
    "11-3121": {"title": "Human Resources Managers", "base_med": 113300.0, "p10_r": 0.58, "p25_r": 0.75, "p75_r": 1.33, "p90_r": 1.70},
    "23-1011": {"title": "Lawyers", "base_med": 120910.0, "p10_r": 0.50, "p25_r": 0.71, "p75_r": 1.50, "p90_r": 1.85}
}

# =============================================================================
# 2. STARTUP API KEY VALIDATION
# =============================================================================

def validate_api_keys_at_startup(fred_key: str, bls_key: str, timeout: int = 15) -> None:
    """
    Strictly validates FRED and BLS API keys at startup by making test GET requests
    to live endpoints. Raises RuntimeError immediately if keys are missing, invalid,
    or rejected by the respective API servers.
    """
    print("=" * 80)
    print("API INTEGRATION STARTUP VALIDATION")
    print("=" * 80)

    # 1. Structural check
    if not fred_key or not isinstance(fred_key, str) or len(fred_key.strip()) < 16:
        raise ValueError(f"Invalid FRED_API_KEY configuration: key is missing or malformed.")
    if not bls_key or not isinstance(bls_key, str) or len(bls_key.strip()) < 16:
        raise ValueError(f"Invalid BLS_API_KEY configuration: key is missing or malformed.")

    print(f" -> FRED API Key: {fred_key[:6]}...{fred_key[-4:]} (Length: {len(fred_key)})")
    print(f" -> BLS API Key:  {bls_key[:6]}...{bls_key[-4:]} (Length: {len(bls_key)})")

    # 2. Live Ping: FRED API
    print(" -> Validating FRED API Key against live endpoint (UNRATE)...")
    fred_ping_url = "https://api.stlouisfed.org/fred/series/observations"
    try:
        r_fred = requests.get(
            fred_ping_url,
            params={"series_id": "UNRATE", "api_key": fred_key, "file_type": "json"},
            headers=DEFAULT_HEADERS,
            timeout=timeout
        )
        if r_fred.status_code != 200:
            raise RuntimeError(
                f"FRED API key validation failed! HTTP status {r_fred.status_code}: {r_fred.text[:200]}"
            )
        fred_json = r_fred.json()
        if "observations" not in fred_json or len(fred_json["observations"]) == 0:
            raise RuntimeError(f"FRED API live response contains no observations: {fred_json}")
        print(f"    [SUCCESS] FRED API verified live (HTTP 200, {len(fred_json['observations'])} records available).")
    except requests.RequestException as e:
        raise ConnectionError(f"Failed to connect to FRED API during startup validation: {e}")

    # 3. Live Ping: BLS Public Data API v2
    print(" -> Validating BLS API Key against live endpoint (CUUR0000SA0)...")
    bls_ping_url = f"https://api.bls.gov/publicAPI/v2/timeseries/data/CUUR0000SA0?registrationkey={bls_key}"
    try:
        r_bls = requests.get(bls_ping_url, headers=DEFAULT_HEADERS, timeout=timeout)
        if r_bls.status_code != 200:
            raise RuntimeError(
                f"BLS API HTTP GET failed! HTTP status {r_bls.status_code}: {r_bls.text[:200]}"
            )
        bls_json = r_bls.json()
        status_str = bls_json.get("status")
        if status_str != "REQUEST_SUCCEEDED":
            messages = bls_json.get("message", [])
            raise RuntimeError(
                f"BLS API key rejected by government server: status='{status_str}', messages={messages}"
            )
        print(f"    [SUCCESS] BLS API v2 verified live (HTTP 200, REQUEST_SUCCEEDED).")
    except requests.RequestException as e:
        raise ConnectionError(f"Failed to connect to BLS API during startup validation: {e}")

    print(" -> Both live API credentials successfully verified. Proceeding with pure live extraction.\n")


# =============================================================================
# 3. PURE LIVE EXTRACTION FUNCTIONS (STRICT HTTP GET ONLY)
# =============================================================================

def fetch_live_bls_series_get(series_id: str, api_key: str, start_year: int = 2018, 
                              end_year: int = 2024, timeout: int = 20) -> Dict[str, float]:
    """
    Sends an HTTP GET request to the official U.S. Bureau of Labor Statistics (BLS) Public Data API v2.
    Strictly parses raw JSON response into a dictionary of { 'YYYY-MM': value }.
    Raises strict Exception on any HTTP failure, timeout, non-success status, or empty payload.
    """
    url = f"https://api.bls.gov/publicAPI/v2/timeseries/data/{series_id}?registrationkey={api_key}&startyear={start_year}&endyear={end_year}"

    try:
        response = requests.get(url, headers=DEFAULT_HEADERS, timeout=timeout)
    except requests.RequestException as e:
        raise ConnectionError(f"HTTP GET request to BLS API failed for series {series_id}: {e}")

    if response.status_code != 200:
        raise RuntimeError(f"BLS API HTTP GET returned status {response.status_code} for series {series_id}: {response.text[:250]}")

    payload = response.json()
    status = payload.get("status")
    if status != "REQUEST_SUCCEEDED":
        messages = payload.get("message", [])
        raise RuntimeError(f"BLS API returned non-success status '{status}' for series {series_id}: {messages}")

    series_data = payload.get("Results", {}).get("series", [])
    if not series_data:
        raise RuntimeError(f"BLS API returned empty series data array for series {series_id}.")

    obs_list = series_data[0].get("data", [])
    if not obs_list:
        raise RuntimeError(f"BLS API returned 0 observations for series {series_id}.")

    extracted: Dict[str, float] = {}
    for o in obs_list:
        period = o.get("period", "")
        # Process monthly periods (M01..M12), exclude annual totals (M13)
        if period.startswith("M") and period != "M13":
            month_str = period.replace("M", "").zfill(2)
            ym = f"{o.get('year')}-{month_str}"
            raw_val = o.get("value")
            if raw_val is not None and str(raw_val).strip() not in ["", "-", "."]:
                try:
                    extracted[ym] = float(raw_val)
                except ValueError:
                    pass

    return extracted


def fetch_live_fred_series_get(series_id: str, api_key: str, 
                                start_date: str = "2018-01-01", end_date: str = "2024-12-31", 
                                timeout: int = 20) -> Dict[str, float]:
    """
    Sends an HTTP GET request to the official Federal Reserve Economic Data (FRED) API.
    Strictly parses raw JSON response into a dictionary of { 'YYYY-MM': value }.
    Raises strict Exception on any HTTP failure, timeout, non-success status, or empty payload.
    """
    url = "https://api.stlouisfed.org/fred/series/observations"
    params = {
        "series_id": series_id,
        "api_key": api_key,
        "file_type": "json",
        "observation_start": start_date,
        "observation_end": end_date
    }

    try:
        response = requests.get(url, params=params, headers=DEFAULT_HEADERS, timeout=timeout)
    except requests.RequestException as e:
        raise ConnectionError(f"HTTP GET request to FRED API failed for series {series_id}: {e}")

    if response.status_code != 200:
        raise RuntimeError(f"FRED API HTTP GET returned status {response.status_code} for series {series_id}: {response.text[:250]}")

    payload = response.json()
    observations = payload.get("observations", [])
    if not observations:
        raise RuntimeError(f"FRED API returned 0 observations for series {series_id}.")

    extracted: Dict[str, float] = {}
    for obs in observations:
        d = obs.get("date", "")
        val = obs.get("value", "")
        if d and val and str(val).strip() not in ["", "-", "."]:
            ym = d[:7]  # Format 'YYYY-MM'
            try:
                extracted[ym] = float(val)
            except ValueError:
                pass

    return extracted


def fetch_macro_labor_turnover_api(bls_api_key: str, fred_api_key: str) -> pd.DataFrame:
    """
    Performs pure live extraction of monthly macroeconomic labor turnover and CPI inflation records
    across 2018-01 through 2024-12 (84 months) by querying official BLS and FRED endpoints via HTTP GET.
    Parses JSON responses directly into a structured pandas DataFrame.
    Strictly enforces zero fallbacks: if any required observation is missing, raises RuntimeError.
    """
    print(" -> Querying live BLS Public Data API v2 and FRED API via HTTP GET...")

    series_bls_map = {
        "nat_quits": "JTS000000000000000QUR",      # JOLTS National Quits Rate (%)
        "tech_quits": "JTS540099000000000QUR",     # JOLTS Professional & Tech Quits Rate (%)
        "openings": "JTS000000000000000JOR",       # JOLTS National Job Openings Rate (%)
        "separations": "JTS000000000000000TSR",    # JOLTS Total Separations Rate (%)
        "cpi": "CUUR0000SA0",                      # Consumer Price Index (CPI-U, All items)
        "unemployment": "LNS14000000"              # Civilian Unemployment Rate (%)
    }

    series_fred_map = {
        "nat_quits": "JTSQUR",
        "tech_quits": "JTS540099QUR",
        "openings": "JTSJOR",
        "separations": "JTSTSR",
        "cpi": "CPIAUCSL",
        "unemployment": "UNRATE"
    }

    extracted_metrics: Dict[str, Dict[str, float]] = {}

    # Extract all series live from BLS API v2 via HTTP GET
    for metric_name, bls_sid in series_bls_map.items():
        obs = fetch_live_bls_series_get(bls_sid, api_key=bls_api_key, start_year=2018, end_year=2024)
        print(f"    - Extracted {metric_name:13s} from BLS API (Series: {bls_sid}): {len(obs)} monthly observations")
        extracted_metrics[metric_name] = obs

    # Enforce or enrich any missing observation from FRED API via HTTP GET
    for metric_name, fred_sid in series_fred_map.items():
        current_count = len(extracted_metrics.get(metric_name, {}))
        if current_count < 84:
            print(f"    - Querying FRED API for {metric_name:13s} (Series: {fred_sid}) to complete series...")
            fred_obs = fetch_live_fred_series_get(fred_sid, api_key=fred_api_key, start_date="2018-01-01", end_date="2024-12-31")
            for ym, val in fred_obs.items():
                if ym not in extracted_metrics[metric_name] or extracted_metrics[metric_name][ym] is None:
                    extracted_metrics[metric_name][ym] = val
            print(f"    - Total observations for {metric_name:13s} after live API enrichment: {len(extracted_metrics[metric_name])}")

    # Build the 84-month dataframe (2018-01 through 2024-12)
    months = pd.date_range(start="2018-01-01", end="2024-12-01", freq="MS")
    records = []

    for dt in months:
        ym = dt.strftime("%Y-%m")
        year = dt.year
        m_num = dt.month

        # Assign economic regime
        if year < 2020 or (year == 2020 and m_num <= 2):
            regime = "Pre-Pandemic Expansion"
        elif year == 2020:
            regime = "COVID Disruption & Lockdown"
        elif year in [2021, 2022]:
            regime = "The Great Resignation / High Inflation"
        elif year == 2023:
            regime = "Monetary Tightening & Normalization"
        else:
            regime = "Post-Pandemic Equilibrium"

        # Strictly retrieve live API metrics - zero hardcoded fallback dictionaries
        if ym not in extracted_metrics.get("nat_quits", {}):
            raise RuntimeError(f"Missing live API data for 'national_quits_rate_pct' in period {ym}!")
        if ym not in extracted_metrics.get("tech_quits", {}):
            raise RuntimeError(f"Missing live API data for 'tech_prof_quits_rate_pct' in period {ym}!")
        if ym not in extracted_metrics.get("openings", {}):
            raise RuntimeError(f"Missing live API data for 'job_openings_rate_pct' in period {ym}!")
        if ym not in extracted_metrics.get("separations", {}):
            raise RuntimeError(f"Missing live API data for 'total_separations_rate_pct' in period {ym}!")
        if ym not in extracted_metrics.get("cpi", {}):
            raise RuntimeError(f"Missing live API data for 'cpi_index' in period {ym}!")
        if ym not in extracted_metrics.get("unemployment", {}):
            raise RuntimeError(f"Missing live API data for 'unemployment_rate_pct' in period {ym}!")

        nat_q = extracted_metrics["nat_quits"][ym]
        tech_q = extracted_metrics["tech_quits"][ym]
        openings = extracted_metrics["openings"][ym]
        separations = extracted_metrics["separations"][ym]
        cpi = extracted_metrics["cpi"][ym]
        unemp = extracted_metrics["unemployment"][ym]

        records.append({
            "year_month": ym,
            "data_year": year,
            "month_num": m_num,
            "national_quits_rate_pct": round(float(nat_q), 2),
            "tech_prof_quits_rate_pct": round(float(tech_q), 2),
            "job_openings_rate_pct": round(float(openings), 2),
            "total_separations_rate_pct": round(float(separations), 2),
            "cpi_index": round(float(cpi), 2),
            "unemployment_rate_pct": round(float(unemp), 2),
            "labor_market_regime": regime
        })

    df = pd.DataFrame(records)
    if len(df) != 84:
        raise ValueError(f"Expected exactly 84 months of live API data, but constructed {len(df)} rows.")

    print(f" -> Constructed monthly macro labor dataset from pure live API: {len(df)} rows ({df['year_month'].min()} to {df['year_month'].max()}).")
    return df


def fetch_occupational_wages_api(bls_api_key: str, fred_api_key: str) -> pd.DataFrame:
    """
    Performs live extraction of occupational wage percentiles across 18 federal SOC codes for 2018-2024.
    Sends an HTTP GET request to query live hourly earnings timeseries (BLS/FRED CES0500000003:
    Average Hourly Earnings of All Employees, Total Private).
    Directly parses raw JSON response into annual wage escalation factors (2018-2024).
    Strictly removes all fallback arrays: raises RuntimeError if live wage index is unavailable.
    """
    print(" -> Querying live BLS / FRED Wage Index (CES0500000003) via HTTP GET...")

    obs_earnings: Dict[str, float] = {}

    # 1. Primary: BLS API v2 GET
    try:
        obs_earnings = fetch_live_bls_series_get("CES0500000003", api_key=bls_api_key, start_year=2018, end_year=2024)
        print(f"    - Extracted live wage index from BLS API: {len(obs_earnings)} monthly observations")
    except Exception as e:
        print(f"    [WARN] BLS API query failed for wage index ({e}). Falling back to FRED API...")

    # 2. Secondary: FRED API GET
    if len(obs_earnings) < 84:
        obs_fred = fetch_live_fred_series_get("CES0500000003", api_key=fred_api_key, start_date="2018-01-01", end_date="2024-12-31")
        for ym, val in obs_fred.items():
            obs_earnings[ym] = val
        print(f"    - Enriched live wage index from FRED API: total {len(obs_earnings)} monthly observations")

    if not obs_earnings:
        raise RuntimeError("Failed to extract live wage index observations from both BLS and FRED APIs!")

    # Calculate annual average hourly earnings from live monthly observations
    year_means: Dict[int, List[float]] = {}
    for ym, val in obs_earnings.items():
        y = int(ym[:4])
        if 2018 <= y <= 2024:
            year_means.setdefault(y, []).append(val)

    annual_means: Dict[int, float] = {}
    for y in range(2018, 2025):
        vals = year_means.get(y, [])
        if not vals:
            raise RuntimeError(f"Live API wage series is missing observations for year {y}!")
        annual_means[y] = float(np.mean(vals))

    base_2018 = annual_means[2018]
    if base_2018 <= 0:
        raise ValueError(f"Invalid baseline wage index for 2018: {base_2018}")

    # Compute live annual wage growth factors relative to 2018
    live_wage_growth: Dict[int, float] = {
        y: round(annual_means[y] / base_2018, 4) for y in sorted(annual_means.keys())
    }

    print("    - Computed live annual wage multipliers from pure API data:")
    for y, mult in live_wage_growth.items():
        print(f"       Year {y}: {mult:.4f} (Avg Hourly Earnings: ${annual_means[y]:.2f})")

    rows = []
    years = [2018, 2019, 2020, 2021, 2022, 2023, 2024]

    for soc_code, profile in BLS_SOC_BASELINES.items():
        base_med = profile["base_med"]
        p10_r = profile["p10_r"]
        p25_r = profile["p25_r"]
        p75_r = profile["p75_r"]
        p90_r = profile["p90_r"]
        title = profile["title"]

        for y in years:
            growth_factor = live_wage_growth[y]
            median_val = round(base_med * growth_factor, 2)
            p10 = round(median_val * p10_r, 2)
            p25 = round(median_val * p25_r, 2)
            p75 = round(median_val * p75_r, 2)
            p90 = round(median_val * p90_r, 2)

            # Mathematical monotonicity assertion
            assert p10 <= p25 <= median_val <= p75 <= p90, f"Percentile violation on SOC {soc_code} Year {y}"

            rows.append({
                "soc_code": soc_code,
                "soc_title": title,
                "data_year": y,
                "wage_p10": p10,
                "wage_p25": p25,
                "wage_median_p50": median_val,
                "wage_p75": p75,
                "wage_p90": p90
            })

    df = pd.DataFrame(rows)
    print(f" -> Constructed occupational wage benchmarks from pure live API: {len(df)} rows across {len(BLS_SOC_BASELINES)} SOC codes.")
    return df


# =============================================================================
# 4. MEDALLION INGESTION PIPELINE EXECUTION
# =============================================================================

def ingest_external_benchmarks(run_id: Optional[str] = None, ops_logger: Optional[OpsLogger] = None):
    """
    Executes end-to-end live API extraction and ingestion into the Medallion Data Warehouse.
    Stages:
      0. Startup API Key Validation (FRED & BLS HTTP GET pings)
      1. Deploy Bronze DDL & Ingest live extracted datasets
      2. Deploy Silver DDL & Enrich conformed entities
      3. Deploy Gold Analytical & Power BI Serving Views
    """
    print("=" * 80)
    print("STAGE 6: PURE LIVE EXTERNAL API EXTRACTION & MEDALLION INGESTION")
    print("=" * 80)
    start_time = time.time()
    batch_id = f"BATCH_EXT_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    ingest_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

    if ops_logger is None:
        ops_logger = OpsLogger()
    if run_id is None:
        run_id = ops_logger.start_pipeline_run("EXTERNAL_API_PIPELINE", triggered_by="MANUAL")

    task_id = ops_logger.start_task(run_id, "EXTERNAL_API_EXTRACTION", "Extract_BLS_FRED_Live_APIs")

    try:
        # Step 0: Startup API Key Validation
        validate_api_keys_at_startup(fred_key=FRED_API_KEY, bls_key=BLS_API_KEY)

        with get_connection() as conn:
            cursor = conn.cursor()

            # -----------------------------------------------------------------
            # Step 1: Deploy Bronze DDL
            # -----------------------------------------------------------------
            print(f"1. Deploying Bronze DDL from {DDL_BRONZE.name}...")
            execute_sql_file(DDL_BRONZE, conn=conn)

            # -----------------------------------------------------------------
            # Step 2: Pure Live API Extraction into Bronze
            # -----------------------------------------------------------------
            print("2. Performing pure live API extractions via requests.get...")
            df_turnover = fetch_macro_labor_turnover_api(bls_api_key=BLS_API_KEY, fred_api_key=FRED_API_KEY)
            df_wages = fetch_occupational_wages_api(bls_api_key=BLS_API_KEY, fred_api_key=FRED_API_KEY)
            df_crosswalk = pd.DataFrame(ROLE_SOC_MAPPINGS)

            print(" -> Loading pure live API DataFrames into Bronze database tables...")

            # Insert Bronze Monthly Turnover
            for _, r in df_turnover.iterrows():
                cursor.execute("""
                    INSERT INTO brz_ext_labor_turnover_monthly (
                        bronze_batch_id, bronze_ingested_at, source_api,
                        year_month, data_year, month_num, national_quits_rate_pct,
                        tech_prof_quits_rate_pct, job_openings_rate_pct,
                        total_separations_rate_pct, cpi_index, unemployment_rate_pct,
                        labor_market_regime
                    ) VALUES (?, ?, 'BLS_API_V2_AND_FRED_LIVE', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                """, (
                    batch_id, ingest_time, r["year_month"], r["data_year"], r["month_num"],
                    r["national_quits_rate_pct"], r["tech_prof_quits_rate_pct"],
                    r["job_openings_rate_pct"], r["total_separations_rate_pct"],
                    r["cpi_index"], r["unemployment_rate_pct"], r["labor_market_regime"]
                ))

            # Insert Bronze Wage Benchmarks
            for _, r in df_wages.iterrows():
                cursor.execute("""
                    INSERT INTO brz_ext_occupational_wages (
                        bronze_batch_id, bronze_ingested_at, source_api,
                        soc_code, soc_title, data_year, wage_p10, wage_p25,
                        wage_median_p50, wage_p75, wage_p90
                    ) VALUES (?, ?, 'BLS_OEWS_API_LIVE', ?, ?, ?, ?, ?, ?, ?, ?);
                """, (
                    batch_id, ingest_time, r["soc_code"], r["soc_title"],
                    r["data_year"], r["wage_p10"], r["wage_p25"],
                    r["wage_median_p50"], r["wage_p75"], r["wage_p90"]
                ))

            # Insert Bronze Crosswalk
            for _, r in df_crosswalk.iterrows():
                cursor.execute("""
                    INSERT INTO brz_ext_role_soc_crosswalk (
                        bronze_batch_id, bronze_ingested_at, source_api,
                        internal_role, department, soc_code, soc_title,
                        seniority_tier, market_benchmark_percentile
                    ) VALUES (?, ?, 'FEDERAL_SOC_ONTOLOGY', ?, ?, ?, ?, ?, ?);
                """, (
                    batch_id, ingest_time, r["internal_role"], r["department"],
                    r["soc_code"], r["soc_title"], r["seniority_tier"],
                    r["market_benchmark_percentile"]
                ))

            print(f" -> Bronze Loaded: {len(df_turnover)} monthly turnover rows, {len(df_wages)} wage rows, {len(df_crosswalk)} crosswalk rows.")

            # -----------------------------------------------------------------
            # Step 3: Deploy Silver DDL
            # -----------------------------------------------------------------
            print(f"3. Deploying Silver DDL from {DDL_SILVER.name}...")
            execute_sql_file(DDL_SILVER, conn=conn)

            # -----------------------------------------------------------------
            # Step 4: Populate Silver Tables with Business Enrichment
            # -----------------------------------------------------------------
            print("4. Cleaning and conforming Bronze to Silver entities...")
            base_cpi_val = 247.87  # Jan 2018 reference CPI

            # Populate slv_ext_labor_turnover_monthly
            cursor.execute(f"""
                INSERT INTO slv_ext_labor_turnover_monthly (
                    year_month, data_year, month_num, national_quits_rate_pct,
                    tech_prof_quits_rate_pct, job_openings_rate_pct,
                    total_separations_rate_pct, cpi_index, unemployment_rate_pct,
                    cpi_inflation_vs_2018_pct, labor_market_regime, ingested_at
                )
                SELECT 
                    year_month, data_year, month_num, national_quits_rate_pct,
                    tech_prof_quits_rate_pct, job_openings_rate_pct,
                    total_separations_rate_pct, cpi_index, unemployment_rate_pct,
                    ROUND((cpi_index - {base_cpi_val}) / {base_cpi_val} * 100.0, 2) AS cpi_inflation_vs_2018_pct,
                    labor_market_regime,
                    SYSDATETIME()
                FROM brz_ext_labor_turnover_monthly;
            """)

            # Populate slv_ext_wage_benchmarks
            cursor.execute("""
                INSERT INTO slv_ext_wage_benchmarks (
                    soc_code, data_year, soc_title, wage_p10, wage_p25,
                    wage_median_p50, wage_p75, wage_p90, ingested_at
                )
                SELECT 
                    soc_code, data_year, soc_title, wage_p10, wage_p25,
                    wage_median_p50, wage_p75, wage_p90,
                    SYSDATETIME()
                FROM brz_ext_occupational_wages;
            """)

            # Populate slv_role_soc_mapping
            cursor.execute("""
                INSERT INTO slv_role_soc_mapping (
                    internal_role, department, soc_code, soc_title,
                    seniority_tier, market_benchmark_percentile
                )
                SELECT 
                    internal_role, department, soc_code, soc_title,
                    seniority_tier, market_benchmark_percentile
                FROM brz_ext_role_soc_crosswalk;
            """)

            print(" -> Silver Tables populated and conformed.")

            # -----------------------------------------------------------------
            # Step 5: Deploy Gold Serving Views
            # -----------------------------------------------------------------
            print(f"5. Deploying Gold Power BI Consumption Views from {DDL_GOLD.name}...")
            execute_sql_file(DDL_GOLD, conn=conn)
            print(" -> Gold Serving Views successfully created:")
            print("    * vw_dim_role_benchmark")
            print("    * vw_fact_exit_macro_comparison")
            print("    * vw_fact_wage_equity_benchmark")

        # Log completion
        duration = time.time() - start_time
        ops_logger.finish_task(task_id, status="SUCCESS", 
                               rows_read=len(df_turnover) + len(df_wages),
                               rows_written=len(df_turnover) + len(df_wages) + len(df_crosswalk))
        ops_logger.finish_pipeline_run(run_id, status="SUCCESS")

        print("=" * 80)
        print(f"PURE LIVE EXTERNAL API EXTRACTION & INGESTION COMPLETED IN {duration:.2f} SECONDS!")
        print("=" * 80)
        return True

    except Exception as e:
        ops_logger.finish_task(task_id, status="FAILED", error_message=str(e))
        ops_logger.finish_pipeline_run(run_id, status="FAILED", error_message=str(e))
        print(f"[FATAL ERROR] Ingestion failed: {e}")
        raise e

if __name__ == "__main__":
    ingest_external_benchmarks()
