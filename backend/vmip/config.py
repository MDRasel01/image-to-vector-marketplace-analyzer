"""Central configuration. All values come from environment variables with
safe local-development defaults. No secrets are hard-coded. See .env.example.
"""
from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path


def _bool(name: str, default: bool) -> bool:
    val = os.getenv(name)
    if val is None:
        return default
    return val.strip().lower() in {"1", "true", "yes", "on"}


def _int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, str(default)))
    except (TypeError, ValueError):
        return default


class Settings:
    """Runtime settings resolved from the environment."""

    def __init__(self) -> None:
        # Core
        self.environment: str = os.getenv("VMIP_ENV", "development")
        self.debug: bool = _bool("VMIP_DEBUG", self.environment != "production")

        # Storage: local filesystem for dev; S3-compatible adapter for prod.
        self.storage_backend: str = os.getenv("VMIP_STORAGE_BACKEND", "local")
        base = os.getenv("VMIP_DATA_DIR", str(Path.cwd() / "vmip_data"))
        self.data_dir: Path = Path(base)
        self.storage_dir: Path = self.data_dir / "storage"

        # Database: SQLite for one-command dev; Postgres URL for production.
        default_db = f"sqlite:///{self.data_dir / 'vmip.db'}"
        self.database_url: str = os.getenv("VMIP_DATABASE_URL", default_db)

        # Job runner: 'inprocess' (default, no Redis needed) or 'celery'.
        self.job_backend: str = os.getenv("VMIP_JOB_BACKEND", "inprocess")
        self.redis_url: str = os.getenv("VMIP_REDIS_URL", "redis://localhost:6379/0")

        # Upload limits (Module A / UP-002).
        self.max_upload_bytes: int = _int("VMIP_MAX_UPLOAD_BYTES", 20 * 1024 * 1024)
        self.max_pixels: int = _int("VMIP_MAX_PIXELS", 40_000_000)  # decompression-bomb guard
        self.max_dimension: int = _int("VMIP_MAX_DIMENSION", 10_000)

        # Vector engine defaults.
        self.default_engine: str = os.getenv("VMIP_DEFAULT_ENGINE", "vtracer")

        # Policy freshness window (days) before a stale-source warning (RULE-FRESH).
        self.rule_freshness_days: int = _int("VMIP_RULE_FRESHNESS_DAYS", 120)

        # Prediction: approval probability stays disabled until calibration gates
        # pass AND this flag is explicitly enabled. Default: disabled (spec 6.3/6.4).
        self.enable_probability: bool = _bool("VMIP_ENABLE_PROBABILITY", False)
        self.min_outcomes_for_probability: int = _int("VMIP_MIN_OUTCOMES", 200)

        # Demo mode: clearly-labelled sample data for the preview (spec 18.1).
        self.demo_mode: bool = _bool("VMIP_DEMO_MODE", False)

        # Security
        self.secret_key: str = os.getenv("VMIP_SECRET_KEY", "dev-insecure-change-me")
        self.cors_origins: list[str] = [
            o.strip() for o in os.getenv("VMIP_CORS_ORIGINS", "*").split(",") if o.strip()
        ]

        # Market data connectors: disabled unless credentials/config supplied.
        self.google_trends_enabled: bool = _bool("VMIP_GOOGLE_TRENDS_ENABLED", False)

    def ensure_dirs(self) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.storage_dir.mkdir(parents=True, exist_ok=True)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    s = Settings()
    s.ensure_dirs()
    return s
