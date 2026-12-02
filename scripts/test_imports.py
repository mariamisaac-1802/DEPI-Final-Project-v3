"""Test script to verify all required modules can be imported."""
import sys

#ليست ياسامي المكتبات المطلوبة للبروجكت 
modules = ['pandas', 'numpy', 'pyodbc', 'sqlalchemy', 'openpyxl', 'pyarrow', 'matplotlib', 'seaborn']
for mod in modules:
    try:
        __import__(mod)
        print(f"{mod:15s}: SUCCESS")
    except Exception as e:
        print(f"{mod:15s}: FAILED -> {e}")
