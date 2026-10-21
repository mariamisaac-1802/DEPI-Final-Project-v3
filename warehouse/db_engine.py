"""
Database Engine Helper Module for Hire-to-Retire Data Warehouse.
Manages SQLite connections, SQL script execution, and transactions in an environment-agnostic manner.
"""

import sqlite3
import re
from pathlib import Path
from contextlib import contextmanager
import pandas as pd
import sys

# Ensure parent directory is in sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from config.settings import DB_PATH, WAREHOUSE_DIR

WAREHOUSE_DIR.mkdir(parents=True, exist_ok=True)

@contextmanager
def get_connection(db_path=DB_PATH):
    """Yield a SQLite connection with foreign keys and WAL mode enabled."""
    conn = sqlite3.connect(str(db_path), timeout=60.0)
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA journal_mode = WAL;")
    conn.execute("PRAGMA synchronous = NORMAL;")
    conn.execute("PRAGMA busy_timeout = 60000;")
    try:
        yield conn
        conn.commit()
    except Exception as e:
        conn.rollback()
        raise e
    finally:
        conn.close()

def split_sql_statements(sql_script: str):
    """Split SQL script into executable statements, stripping multiline comments, single line comments and unsupported constructs."""
    # Strip multiline comments /* ... */
    script_without_block_comments = re.sub(r"/\*.*?\*/", "", sql_script, flags=re.DOTALL)
    
    # Strip single line comments -- ...
    clean_lines = []
    for line in script_without_block_comments.splitlines():
        trimmed = line.strip()
        if trimmed.startswith("--"):
            continue
        clean_lines.append(line)
    
    clean_script = "\n".join(clean_lines)
    
    # Split by semicolon
    raw_statements = clean_script.split(";")
    executable = []
    for stmt in raw_statements:
        s = stmt.strip()
        if not s:
            continue
        # Skip stored procedure creation/drop blocks in SQLite execution
        if re.match(r"(?i)^CREATE\s+(OR\s+ALTER\s+)?(PROCEDURE|PROC)", s) or re.match(r"(?i)^DROP\s+PROCEDURE", s):
            continue
        if re.match(r"(?i)^DELIMITER", s):
            continue
        if re.match(r"(?i)^PRINT\b", s):
            continue
        executable.append(s)
    return executable

def execute_sql_file(file_path: Path, conn=None):
    """
    Execute SQL commands from a file.
    Filters out unsupported non-SQLite DDL (such as CREATE PROCEDURE)
    while executing table, view, index creation statements cleanly.
    """
    with open(file_path, "r", encoding="utf-8") as f:
        sql_content = f.read()

    statements = split_sql_statements(sql_content)
    
    if conn is not None:
        cursor = conn.cursor()
        for stmt in statements:
            stmt = stmt.strip()
            if stmt:
                cursor.execute(stmt)
    else:
        with get_connection() as c:
            cursor = c.cursor()
            for stmt in statements:
                stmt = stmt.strip()
                if stmt:
                    cursor.execute(stmt)

def query_df(query: str, params=None, db_path=DB_PATH) -> pd.DataFrame:
    """Execute a query and return results as a Pandas DataFrame."""
    with sqlite3.connect(str(db_path)) as conn:
        return pd.read_sql_query(query, conn, params=params)

def execute_non_query(query: str, params=None, db_path=DB_PATH):
    """Execute an INSERT/UPDATE/DELETE/DDL statement."""
    with get_connection(db_path) as conn:
        cursor = conn.cursor()
        if params:
            cursor.execute(query, params)
        else:
            cursor.execute(query)
        return cursor.rowcount
