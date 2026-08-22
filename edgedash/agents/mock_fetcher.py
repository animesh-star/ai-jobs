"""
mock_fetcher.py — a MockFetcher that returns realistic fake job listings.

No network calls. Used to prove the pipeline and deduplication logic before
the real Fetcher is wired in.

Dedup guarantee: 4 of the 12 listings have hardcoded stable IDs. Running the
fetcher twice will show 0 new rows for those 4 on the second run.
"""

from __future__ import annotations

from datetime import datetime, timezone

from edgedash.agents.base import Agent, AgentResult
from edgedash.config import Config
from edgedash import storage

# ---------------------------------------------------------------------------
# Stable listings — same id every run, so run 2 inserts 0 new rows for these
# ---------------------------------------------------------------------------

_STABLE: list[dict] = [
    {
        "id": "stable_001",
        "title": "Data Analyst",
        "company": "Flipkart",
        "location": "Bengaluru, Karnataka",
        "url": "https://careers.flipkart.com/jobs/data-analyst-blr-001",
        "description": (
            "Own reporting pipelines for the supply chain org. "
            "Daily use of SQL, Python (pandas, numpy), and Tableau. "
            "Build dashboards that drive inventory decisions. "
            "3+ years experience expected."
        ),
        "source": "mock",
        "posted_at": "2026-08-15T09:00:00+00:00",
    },
    {
        "id": "stable_002",
        "title": "Senior Data Analyst",
        "company": "Swiggy",
        "location": "Bengaluru, Karnataka",
        "url": "https://careers.swiggy.com/jobs/senior-data-analyst-001",
        "description": (
            "Drive growth analytics for the food delivery vertical. "
            "Strong SQL, Python, and A/B testing skills required. "
            "Experience with Redshift or BigQuery a plus. "
            "5+ years in analytics roles."
        ),
        "source": "mock",
        "posted_at": "2026-08-14T11:30:00+00:00",
    },
    {
        "id": "stable_003",
        "title": "Business Intelligence Analyst",
        "company": "PhonePe",
        "location": "Bengaluru, Karnataka",
        "url": "https://careers.phonepe.com/jobs/bi-analyst-blr-003",
        "description": (
            "Build and maintain BI solutions using Power BI and SQL Server. "
            "Partner with finance and product teams on KPI tracking. "
            "ETL experience with SSIS or Airflow preferred. "
            "2–4 years of BI experience."
        ),
        "source": "mock",
        "posted_at": "2026-08-13T08:00:00+00:00",
    },
    {
        "id": "stable_004",
        "title": "Junior Data Analyst",
        "company": "Razorpay",
        "location": "Bengaluru, Karnataka",
        "url": "https://razorpay.com/jobs/junior-data-analyst-004",
        "description": (
            "Support the payments analytics team with ad-hoc SQL queries "
            "and Excel-based reports. Learn dbt and Looker on the job. "
            "Ideal for candidates with 1–2 years of experience and strong "
            "fundamentals in Python and statistics."
        ),
        "source": "mock",
        "posted_at": "2026-08-16T14:00:00+00:00",
    },
]

# ---------------------------------------------------------------------------
# Dynamic listings — id is derived from source + url (dedup by content hash)
# ---------------------------------------------------------------------------

_DYNAMIC_TEMPLATES: list[dict] = [
    {
        "title": "Data Analyst – Marketing",
        "company": "Myntra",
        "location": "Bengaluru, Karnataka",
        "url": "https://myntra.com/careers/data-analyst-marketing",
        "description": (
            "Analyse customer acquisition funnels and campaign performance. "
            "Proficiency in SQL, Google Analytics, and Python required. "
            "Experience with Tableau or Power BI strongly preferred."
        ),
        "source": "mock",
        "posted_at": "2026-08-17T10:00:00+00:00",
    },
    {
        "title": "Product Analyst",
        "company": "Zepto",
        "location": "Bengaluru, Karnataka",
        "url": "https://zepto.com/careers/product-analyst-blr",
        "description": (
            "Work closely with PMs to define metrics, run experiments, and "
            "build self-serve dashboards. Core stack: SQL, Python, Amplitude. "
            "3 years of product analytics experience required."
        ),
        "source": "mock",
        "posted_at": "2026-08-16T09:00:00+00:00",
    },
    {
        "title": "Data Analyst – Risk",
        "company": "CRED",
        "location": "Bengaluru, Karnataka",
        "url": "https://cred.club/careers/data-analyst-risk",
        "description": (
            "Model credit risk and fraud patterns using Python (scikit-learn) "
            "and SQL. Deliver weekly risk scorecards. "
            "Experience with statistical modelling or ML is a plus."
        ),
        "source": "mock",
        "posted_at": "2026-08-15T15:00:00+00:00",
    },
    {
        "title": "Analytics Engineer",
        "company": "Meesho",
        "location": "Bengaluru, Karnataka",
        "url": "https://meesho.com/careers/analytics-engineer",
        "description": (
            "Own the data model layer in dbt. Translate business questions "
            "into clean SQL transformations on BigQuery. "
            "Strong Python, SQL, and data warehousing skills required."
        ),
        "source": "mock",
        "posted_at": "2026-08-14T13:00:00+00:00",
    },
    {
        "title": "Data Analyst – Operations",
        "company": "Porter",
        "location": "Bengaluru, Karnataka",
        "url": "https://porter.in/careers/data-analyst-ops",
        "description": (
            "Build operational dashboards for last-mile logistics. "
            "Daily SQL and Excel work; Python scripts for automation. "
            "Experience with Metabase or Superset is a bonus."
        ),
        "source": "mock",
        "posted_at": "2026-08-13T11:00:00+00:00",
    },
    {
        "title": "Senior Analyst – Growth",
        "company": "upGrad",
        "location": "Bengaluru, Karnataka",
        "url": "https://upgrad.com/careers/senior-analyst-growth",
        "description": (
            "Drive cohort and retention analysis for edtech products. "
            "Tech stack: SQL (Snowflake), Python, Looker. "
            "4–6 years of experience in growth or marketing analytics."
        ),
        "source": "mock",
        "posted_at": "2026-08-12T09:30:00+00:00",
    },
    {
        "title": "Data Analyst – Supply Chain",
        "company": "Nykaa",
        "location": "Bengaluru, Karnataka",
        "url": "https://nykaa.com/careers/data-analyst-supply-chain",
        "description": (
            "Forecast demand and track inventory health across 3PL partners. "
            "Strong SQL and Python (pandas) skills essential. "
            "Knowledge of warehouse management systems is a plus."
        ),
        "source": "mock",
        "posted_at": "2026-08-11T08:00:00+00:00",
    },
    {
        "title": "Business Analyst",
        "company": "InMobi",
        "location": "Bengaluru, Karnataka",
        "url": "https://inmobi.com/careers/business-analyst-blr",
        "description": (
            "Support the ad-tech monetisation team with revenue analytics. "
            "SQL, Excel, and Python scripting are daily tools. "
            "Experience in digital advertising or programmatic is preferred."
        ),
        "source": "mock",
        "posted_at": "2026-08-10T10:00:00+00:00",
    },
]


def _build_dynamic_rows() -> list[dict]:
    """Attach stable IDs derived from source + url to the dynamic templates."""
    rows = []
    for template in _DYNAMIC_TEMPLATES:
        row = dict(template)
        row["id"] = storage.make_listing_id(row["source"], row["url"])
        rows.append(row)
    return rows


class MockFetcher:
    name: str = "mock_fetcher"

    def run(self, config: Config, db_path: str) -> AgentResult:
        rows = _STABLE + _build_dynamic_rows()  # 4 stable + 8 dynamic = 12

        try:
            new_count = storage.upsert_listings(db_path, rows)
        except Exception as exc:
            return AgentResult(
                agent=self.name,
                status="failed",
                records_touched=0,
                notes=str(exc),
            )

        return AgentResult(
            agent=self.name,
            status="ok",
            records_touched=new_count,
            notes=f"{new_count} new listing(s) inserted out of {len(rows)} fetched.",
        )
