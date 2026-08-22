"""
run_cycle.py — entry point for one full EdgeDash cycle.

Usage:
    python run_cycle.py
"""

from edgedash.config import load_config
from edgedash.orchestrator import run_cycle

if __name__ == "__main__":
    cfg = load_config()
    run_cycle(cfg)
