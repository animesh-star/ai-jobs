# EdgeDash

EdgeDash is an autonomous career intelligence agent that runs on a schedule,
fetches live job listings from external sources, scores each one for fit against
your profile, identifies the skills you are missing most often across target
roles, verifies its own output before persisting it, and publishes the results
to a read-only Streamlit dashboard — giving you a daily, self-updating picture
of where you stand in your job market.

---

## Architecture

```
Trigger (scheduled)
    |
    v
Orchestrator
    |
    +---> Fetcher       fetch raw listings from job boards
    |
    +---> Scorer        score each listing against your profile
    |
    +---> GapAnalyzer   surface skills you are missing most
    |
    v
Verifier                check output before it is committed
    |
    v
Storage                 single SQLite file (Postgres in week 4)
    |
    v
Dashboard (read-only)   Streamlit, never writes to storage
```

The Orchestrator reads state and delegates; it never fetches or scores directly.
Each sub-agent has one goal and one stop condition and does not call any other
sub-agent.

---

## Current status

- [x] `config.py` — `Config` dataclass, loads from `config.yaml`, validated
- [x] `storage.py` — isolated DB layer; `init_db`, `upsert_listings` (dedup),
      `count_unscored`, `last_fetch_time`, `log_cycle`, `get_listings`
- [x] `agents/base.py` — `Agent` protocol and `AgentResult` dataclass
- [x] `agents/mock_fetcher.py` — **temporary** 12-listing mock; no network calls;
      proves deduplication and cycle logging end-to-end
- [x] `orchestrator.py` — `run_cycle`: reads state, plans, runs agents, logs to
      `cycle_log`, prints readable summary
- [x] `run_cycle.py` — entry point

**Week 2**
- [ ] Real `Fetcher` — HTTP calls to job board APIs; replaces `MockFetcher` in
      one registry line
- [ ] `Scorer` — profile-vs-description fit scoring

**Week 3**
- [ ] `GapAnalyzer` — frequency-ranked skill gaps written to `skill_gaps` table
- [ ] `Verifier` — sanity-checks agent output before it reaches Storage
- [ ] Streamlit `Dashboard`

**Week 4**
- [ ] Swap SQLite for hosted Postgres — one-file change in `storage.py`
- [ ] Scheduled trigger (cron or cloud scheduler)

---

## Setup

Requires **Python 3.11+**.

```bash
pip install pyyaml
```

That is the only dependency for the current skeleton. Streamlit and any HTTP
client will be added when those agents are built.

### Configure your profile

Edit `config.yaml` at the repo root:

```yaml
target_role: "Data Analyst"
target_city: "Bengaluru"

keywords:
  - "SQL"
  - "Python"
  - "Power BI"

my_skills:
  - "SQL"
  - "Python"
  - "pandas"

experience_years: 3
db_path: "edgedash.db"
min_fit_score: 60
```

All user-specific values live here. Nothing is hardcoded in the source.

### Run one cycle

```bash
python run_cycle.py
```

The first run inserts all listings. Every subsequent run skips duplicates and
reports `0 new` for jobs already seen — run it twice back-to-back to verify.

---

## Design decisions

**Storage is isolated behind one module.**
Every other module calls `storage.py`'s public interface and never imports
`sqlite3` directly. When the project moves to hosted Postgres in week 4, only
`storage.py` changes — no other file needs to know the database changed.

**Listing IDs are stable SHA-256 hashes of source + URL.**
The same job posted on the same board always produces the same ID, so
`INSERT OR IGNORE` silently drops duplicates no matter how many times the
Fetcher runs. The count of genuinely new rows is always observable and never
inflated by re-fetched data.

**The Orchestrator delegates; it does not do the work.**
Keeping fetch, score, and gap-analysis logic out of the Orchestrator means each
concern can be tested, replaced, or parallelised independently. The Orchestrator
is just a loop that reads state, routes work, and writes to the log — small
enough to read in one sitting.
