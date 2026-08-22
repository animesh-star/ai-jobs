"""
base.py — shared contract for every EdgeDash agent.

Every agent must implement the Agent protocol:
  - name: a short identifier used in logs and cycle_log rows
  - run(config, db_path) -> AgentResult

AgentResult is what the orchestrator reads to decide next steps and to write
the cycle_log row.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol


@dataclass
class AgentResult:
    agent: str
    status: str          # "ok" | "failed"
    records_touched: int
    notes: str = ""


class Agent(Protocol):
    """Structural protocol — no inheritance required, just match the shape."""

    name: str

    def run(self, config: object, db_path: str) -> AgentResult:
        ...
