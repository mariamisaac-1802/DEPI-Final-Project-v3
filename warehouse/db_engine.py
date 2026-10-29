"""
Database Engine Helper Module for No-Exit Strategy Data Warehouse.
Manages Microsoft SQL Server connections, transactions, SQL script execution,
and high-speed bulk ingestion via SQLAlchemy and pyodbc.
"""

import sys # Lets Python work with system settings. It is used here to add the project folder to Python’s import path.
import re # Lets Python work with regular expressions. It is used here to split SQL scripts into executable batches.
from pathlib import Path # Lets Python work with file/folder paths correctly.
from contextlib import contextmanager # Lets Python create context managers for resource management (like database connections).
from typing import Optional, List # Lets Python understand optional values and lists for type hints.
import pandas as pd 
import pyodbc # Lets Python connect to Microsoft SQL Server using ODBC drivers.
from sqlalchemy import create_engine # Lets Python create SQLAlchemy Engine objects for database connections and operations.
from sqlalchemy.engine import Engine, Connection # Lets Python work with SQLAlchemy Engine and Connection objects for database operations.

# Ensure parent directory is in sys.path
BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

# Load project settings and constants
from config.settings import (
    SQL_SERVER_DB,
    SQL_SERVER_HOST,
    SQL_SERVER_DRIVER,
    get_sql_server_connection_string,
    get_sqlalchemy_connection_url,
    WAREHOUSE_DIR,
    DB_PATH,
)

WAREHOUSE_DIR.mkdir(parents=True, exist_ok=True)

# Patch SQLAlchemy Connection to seamlessly support raw DBAPI cursor and string execution
_orig_connection_execute = Connection.execute

def _patched_connection_execute(self, statement, *args, **kwargs):
    if isinstance(statement, str):
        return self.exec_driver_sql(statement, *args, **kwargs)
    return _orig_connection_execute(self, statement, *args, **kwargs)

Connection.execute = _patched_connection_execute
Connection.cursor = lambda self: self.connection.cursor()

_cached_engine: Optional[Engine] = None

def get_installed_driver() -> str:
    """Detect available ODBC driver for Microsoft SQL Server."""
    available = pyodbc.drivers()
    preferred = [
        SQL_SERVER_DRIVER,
        "ODBC Driver 18 for SQL Server",
        "ODBC Driver 17 for SQL Server",
        "SQL Server Native Client 11.0",
        "SQL Server"
    ]
    for d in preferred:
        if d in available:
            return d
    return SQL_SERVER_DRIVER

def ensure_database_exists():
    """Ensure the target Microsoft SQL Server database exists, creating it if needed."""
    try:
        master_conn_str = get_sql_server_connection_string(database="master")
        with pyodbc.connect(master_conn_str, autocommit=True, timeout=15) as conn:
            with conn.cursor() as cur:
                cur.execute(f"SELECT database_id FROM sys.databases WHERE name = '{SQL_SERVER_DB}'")
                if not cur.fetchone():
                    cur.execute(f"CREATE DATABASE [{SQL_SERVER_DB}];")
    except Exception as e:
        # If user permissions don't allow master access, assume database exists or proceed
        pass

def get_engine() -> Engine:
    """Get or create singleton SQLAlchemy Engine for Microsoft SQL Server with fast_executemany enabled."""
    global _cached_engine
    if _cached_engine is None:
        ensure_database_exists()
        url = get_sqlalchemy_connection_url()
        _cached_engine = create_engine(
            url,
            fast_executemany=True,
            pool_pre_ping=True,
            pool_size=10,
            max_overflow=20
        )
    return _cached_engine

@contextmanager
def get_connection(db_path=None):
    """
    Yield a transactional connection to Microsoft SQL Server.
    Provides cursor() access, raw string execution, and compatibility with pandas.to_sql.
    Commits on successful context exit; rolls back on unhandled exceptions.
    """
    engine = get_engine()
    with engine.begin() as conn:
        yield conn

def split_sql_statements(sql_script: str) -> List[str]:
    """
    Split SQL script into executable T-SQL batches using the 'GO' delimiter.
    If 'GO' is not present, returns non-empty executable blocks.
    """
    # Split by standard T-SQL batch separator 'GO'
    raw_batches = re.split(r"(?im)^\s*GO\s*$", sql_script)
    batches = []
    for b in raw_batches:
        s = b.strip()
        if s:
            batches.append(s)
    return batches

def execute_sql_file(file_path: Path, conn=None):
    """
    Execute T-SQL commands from a file.
    Executes each GO-separated batch using a database cursor.
    """
    with open(file_path, "r", encoding="utf-8") as f:
        sql_content = f.read()

    batches = split_sql_statements(sql_content)

    if conn is not None:
        cursor = conn.cursor()
        for batch in batches:
            if batch:
                cursor.execute(batch)
                while cursor.nextset():
                    pass
    else:
        with get_connection() as c:
            cursor = c.cursor()
            for batch in batches:
                if batch:
                    cursor.execute(batch)
                    while cursor.nextset():
                        pass

def query_df(query: str, params=None, *args, **kwargs) -> pd.DataFrame:
    """Execute a query and return results as a Pandas DataFrame."""
    engine = get_engine()
    with engine.connect() as conn:
        return pd.read_sql_query(query, conn, params=params)

def execute_non_query(query: str, params=None, *args, **kwargs):
    """Execute an INSERT/UPDATE/DELETE/DDL statement."""
    with get_connection() as conn:
        cursor = conn.cursor()
        if params:
            cursor.execute(query, params)
        else:
            cursor.execute(query)
        while cursor.nextset():
            pass
        return cursor.rowcount
