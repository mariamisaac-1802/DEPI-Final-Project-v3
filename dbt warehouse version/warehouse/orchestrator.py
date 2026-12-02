"""
Warehouse Orchestrator Shortcut Entry Point.
Calls the master pipeline orchestrator in orchestration/pipeline_orchestrator.py.
"""

from pathlib import Path
import sys

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

from orchestration.pipeline_orchestrator import run_end_to_end_pipeline

if __name__ == "__main__":
    exit_code = run_end_to_end_pipeline()
    sys.exit(exit_code)
