"""
Converts raw Excel sheets into CSV files in data/raw for high-speed, portable, environment-agnostic ingestion.
"""

from pathlib import Path
import pandas as pd
import time

BASE_DIR = Path(__file__).resolve().parent.parent   # بيجيب فولدر المشروع الرئيسي
EXCEL_PATH = BASE_DIR / "no_exit_strategy_analytics.xlsx"
RAW_DIR = BASE_DIR / "data" / "raw"
RAW_DIR.mkdir(parents=True, exist_ok=True)

sheets = ['Recruitment', 'Employee_Master', 'Performance_Timeseries', 'Lifecycle_Retention', 'Monthly_Pulse_Timeseries'] # أسامي الـ 5 شيتات اللي هيطلّعهم

print(f"Reading Excel: {EXCEL_PATH.name}")
xls = pd.ExcelFile(EXCEL_PATH) # يفتح الاكسل مرة واحدة بس اسرع من انه يفتحه مع كل شيت

for sheet in sheets:
    t0 = time.time() # بيلف على كل شيت، وبيسجّل وقت البداية
    csv_file = RAW_DIR / f"{sheet.lower()}.csv"
    # لو الملف مش موجود، يبقى يطلّع الشيت ويعمله CSV. لو موجود، يطبع رسالة انه موجود.
    if not csv_file.exists():
        print(f"Extracting sheet '{sheet}' to {csv_file.name}...")
        df = pd.read_excel(xls, sheet_name=sheet)
        df.to_csv(csv_file, index=False)
        print(f" -> Saved {csv_file.name} ({len(df):,d} rows) in {time.time() - t0:.2f}s")
    else:
        print(f" -> {csv_file.name} already exists.")

print("All raw CSV files ready.")
