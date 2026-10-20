import sys

modules = ['pandas', 'numpy', 'sqlite3', 'openpyxl', 'pyarrow', 'matplotlib', 'seaborn']
for mod in modules:
    try:
        __import__(mod)
        print(f"{mod:15s}: SUCCESS")
    except Exception as e:
        print(f"{mod:15s}: FAILED -> {e}")
