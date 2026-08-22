"""
orchestrator.py — runs one full EdgeDash cycle.

Reads current state, decides which agents to run, runs them in order,
logs every run to cycle_log, and prints a readable summary.

Registry pattern: swap one line to replace MockFetcher with the real Fetcher.
Scorer and GapAnalyzer are registered as placeholders that log a clear message
and do nothing until they are implemented.
"""

from __future__ import annotations

from datetime import datetime, timezone

from edgedash.agents.base import Agent, AgentResult
from edgedash.agents.mock_fetcher import MockFetcher
from edgedash.config import Config
from edgedash import storage

# ---------------------------------------------------------------------------
# Placeholder agents
# ---------------------------------------------------------------------------

class _Placeholder:
    """A stub agent that announces it is not yet implemented and exits cleanly."""

    def __init__(self, agent_name: str) -> None:
        self.name = agent_name

    def run(self, config: Config, db_path: str) -> AgentResult:
        msg = f"{self.name}: not implemented yet — skipping."
        return AgentResult(
            agent=self.name,
            status="ok",
            records_touched=0,
            notes=msg,
        )


# ---------------------------------------------------------------------------
# Agent registry  ← swap one line here when a real agent is ready
# ---------------------------------------------------------------------------

_AGENTS: list[Agent] = [
    MockFetcher(),                          # week 1: mock data
    # RealFetcher(),                        # week 2: swap this in
    _Placeholder("scorer"),                 # week 2: implement Scorer
    _Placeholder("gap_analyzer"),           # week 3: implement GapAnalyzer
]


# ---------------------------------------------------------------------------
# State helpers
# ---------------------------------------------------------------------------

def _read_state(db_path: str) -> dict:
    return {
        "last_fetch":     storage.last_fetch_time(db_path),
        "unscored":       storage.count_unscored(db_path),
        "total_listings": storage.count_listings(db_path),
    }


def _plan(state: dict) -> tuple[str, str]:
    """Return (decision, reason) for what this cycle will do and why."""
    if state["last_fetch"] is None:
        return (
            "Run all agents",
            "no listings in database — first run",
        )
    return (
        "Run all agents",
        f"last fetch {state['last_fetch'][:19]} UTC"
        f", {state['unscored']} listing(s) still unscored",
    )


# ---------------------------------------------------------------------------
# Console formatting
# ---------------------------------------------------------------------------

_W = 68  # total line width

def _bar(label: str = "") -> str:
    if label:
        side = (_W - len(label) - 2) // 2
        return f"{'─' * side} {label} {'─' * (_W - side - len(label) - 2)}"
    return "─" * _W

def _kv(key: str, value: str, indent: int = 2) -> str:
    pad = " " * indent
    return f"{pad}{key:<22}{value}"

def _agent_row(result: AgentResult) -> str:
    status = "OK     " if result.status == "ok" else "FAILED "
    note = result.notes[:44] if result.notes else ""
    return f"  {result.agent:<20} {status}  {result.records_touched:>4} new   {note}"


# ---------------------------------------------------------------------------
# Main entry point
# ---------------------------------------------------------------------------

def run_cycle(config: Config) -> None:
    cycle_start = _utcnow()

    print()
    print("=" * _W)
    print(f"  EDGEDASH  —  cycle start  {cycle_start[:19]} UTC")
    print("=" * _W)

    # 1. Init DB
    storage.init_db(config.db_path)

    # 2. Read state
    state = _read_state(config.db_path)
    print()
    print(_bar("STATE"))
    print(_kv("Last fetch:", state["last_fetch"][:19] + " UTC" if state["last_fetch"] else "never"))
    print(_kv("Listings in DB:", str(state["total_listings"])))
    print(_kv("Unscored:", str(state["unscored"])))

    # 3. Plan
    decision, reason = _plan(state)
    print()
    print(_bar("PLAN"))
    print(_kv("Decision:", decision))
    print(_kv("Reason:", reason))

    # 4. Run agents
    print()
    print(_bar("AGENTS"))
    print(f"  {'AGENT':<20} {'STATUS':<7}  {'NEW':>4}       NOTE")
    print(f"  {'─'*20} {'─'*7}  {'─'*4}       {'─'*40}")

    results: list[AgentResult] = []
    for agent in _AGENTS:
        agent_start = _utcnow()
        result = agent.run(config, config.db_path)
        agent_end = _utcnow()

        print(_agent_row(result))

        storage.log_cycle(
            path=config.db_path,
            agent=result.agent,
            started_at=agent_start,
            finished_at=agent_end,
            records_touched=result.records_touched,
            status=result.status,
            notes=result.notes or None,
        )
        results.append(result)

    # 5. Summary
    cycle_end = _utcnow()
    new_this_cycle = sum(r.records_touched for r in results)
    total_now = storage.count_listings(config.db_path)
    failed = [r for r in results if r.status == "failed"]

    print()
    print(_bar("SUMMARY"))
    print(_kv("New listings this cycle:", " " + str(new_this_cycle)))
    print(_kv("Total listings in DB:",   " " + str(total_now)))
    print(_kv("Agents run:",             " " + str(len(results))))
    print(_kv("Failures:",               " " + str(len(failed))))
    if failed:
        for r in failed:
            print(f"    ! {r.agent}: {r.notes}")
    print(_kv("Cycle finished:", " " + cycle_end[:19] + " UTC"))
    print()
    print("=" * _W)
    print()


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()
