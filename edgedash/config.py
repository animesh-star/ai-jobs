"""
config.py — loads and exposes the project-wide Config object.

Call `load_config()` once at startup and pass the result to every agent.
No agent should read config.yaml directly.
"""

from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path

try:
    import yaml  # PyYAML — replaces hand-rolled YAML parsing; worth the dep
except ImportError as exc:  # noqa: F841
    sys.exit(
        "PyYAML is required: pip install pyyaml\n"
        "It is the only practical YAML parser in the standard ecosystem."
    )

_REPO_ROOT = Path(__file__).parent.parent
_DEFAULT_CONFIG_PATH = _REPO_ROOT / "config.yaml"

_DEFAULTS: dict = {
    "target_role": "Software Engineer",
    "target_city": "Remote",
    "keywords": [],
    "my_skills": [],
    "experience_years": 0,
    "db_path": "edgedash.db",
    "min_fit_score": 50,
}


@dataclass
class Config:
    target_role: str
    target_city: str
    keywords: list[str]
    my_skills: list[str]
    experience_years: int
    db_path: str
    min_fit_score: int


def load_config(path: Path = _DEFAULT_CONFIG_PATH) -> Config:
    """Read config.yaml and return a validated Config instance."""
    if not path.exists():
        raise FileNotFoundError(
            f"config.yaml not found at {path}.\n"
            "Copy config.yaml.example to config.yaml and fill in your details."
        )

    with path.open("r", encoding="utf-8") as fh:
        raw: dict = yaml.safe_load(fh) or {}

    merged = {**_DEFAULTS, **raw}

    _validate(merged, path)

    return Config(
        target_role=str(merged["target_role"]),
        target_city=str(merged["target_city"]),
        keywords=list(merged["keywords"]),
        my_skills=list(merged["my_skills"]),
        experience_years=int(merged["experience_years"]),
        db_path=str(merged["db_path"]),
        min_fit_score=int(merged["min_fit_score"]),
    )


def _validate(data: dict, source: Path) -> None:
    """Raise ValueError with a clear message on any bad value."""
    if not data["target_role"].strip():
        raise ValueError(f"{source}: target_role must not be empty.")
    if data["experience_years"] < 0:
        raise ValueError(f"{source}: experience_years must be >= 0.")
    if not (0 <= data["min_fit_score"] <= 100):
        raise ValueError(f"{source}: min_fit_score must be between 0 and 100.")


# ---------------------------------------------------------------------------
# CLI entry point:  python -m edgedash.config
# ---------------------------------------------------------------------------

def _print_config(cfg: Config) -> None:
    w = 24
    print()
    print("  config.yaml resolved values")
    print("  " + "-" * 40)
    print(f"  {'target_role':<{w}} {cfg.target_role}")
    print(f"  {'target_city':<{w}} {cfg.target_city}")
    print(f"  {'experience_years':<{w}} {cfg.experience_years}")
    print(f"  {'min_fit_score':<{w}} {cfg.min_fit_score}")
    print(f"  {'db_path':<{w}} {cfg.db_path}")
    print(f"  {'keywords':<{w}} {', '.join(cfg.keywords) or '(none)'}")
    print(f"  {'my_skills':<{w}} {', '.join(cfg.my_skills) or '(none)'}")
    print()


if __name__ == "__main__":
    try:
        cfg = load_config()
    except FileNotFoundError as exc:
        print(f"ERROR  {exc}", file=sys.stderr)
        sys.exit(1)
    except (ValueError, TypeError) as exc:
        print(f"ERROR  {exc}", file=sys.stderr)
        sys.exit(1)
    except yaml.YAMLError as exc:
        print(f"ERROR  config.yaml is not valid YAML:\n       {exc}", file=sys.stderr)
        sys.exit(1)

    _print_config(cfg)
    print("  OK — config loaded successfully.")
    print()
