# Copyright © 2026 Devin B. Royal. All Rights Reserved.
"""Configuration for the TreatYourAI platform.

All settings come from environment variables with safe local defaults.
Plans are CONFIGURABLE COMMERCIAL HYPOTHESES, not published pricing; no
billing provider is connected and no charges can occur from this code.
"""
import os
from dataclasses import dataclass, field

# Plan quotas: None means unlimited. Prices are hypotheses for planning only.
PLANS = {
    "community": {
        "name": "Community", "price_usd_month": 0,
        "events_per_month": 1000, "api_requests_per_month": 10000, "agents": 5,
    },
    "developer": {
        "name": "Developer", "price_usd_month": 29,
        "events_per_month": 50000, "api_requests_per_month": 200000, "agents": 50,
    },
    "professional": {
        "name": "Professional", "price_usd_month": 149,
        "events_per_month": 500000, "api_requests_per_month": 2000000, "agents": 500,
    },
    "enterprise": {
        "name": "Enterprise", "price_usd_month": None,  # custom annual licensing
        "events_per_month": None, "api_requests_per_month": None, "agents": None,
    },
}

ROLES = ("viewer", "member", "admin", "owner")
ROLE_RANK = {role: i for i, role in enumerate(ROLES)}


@dataclass
class Config:
    host: str = "127.0.0.1"
    port: int = 8765
    db_path: str = "treatyourai.db"
    dashboard_dir: str = ""
    pbkdf2_iterations: int = 260000
    session_ttl_seconds: int = 7 * 24 * 3600
    rate_limit_per_minute: int = 300
    auth_rate_limit_per_minute: int = 30
    max_body_bytes: int = 262144
    default_plan: str = "community"
    plans: dict = field(default_factory=lambda: {k: dict(v) for k, v in PLANS.items()})

    @classmethod
    def from_env(cls):
        cfg = cls()
        cfg.host = os.environ.get("TREATYOURAI_HOST", cfg.host)
        cfg.port = int(os.environ.get("TREATYOURAI_PORT", cfg.port))
        cfg.db_path = os.environ.get("TREATYOURAI_DB", cfg.db_path)
        cfg.dashboard_dir = os.environ.get("TREATYOURAI_DASHBOARD_DIR", cfg.dashboard_dir)
        cfg.pbkdf2_iterations = int(os.environ.get(
            "TREATYOURAI_PBKDF2_ITERATIONS", cfg.pbkdf2_iterations))
        cfg.rate_limit_per_minute = int(os.environ.get(
            "TREATYOURAI_RATE_LIMIT_PER_MINUTE", cfg.rate_limit_per_minute))
        cfg.auth_rate_limit_per_minute = int(os.environ.get(
            "TREATYOURAI_AUTH_RATE_LIMIT_PER_MINUTE", cfg.auth_rate_limit_per_minute))
        return cfg
# Copyright © 2026 Devin B. Royal. All Rights Reserved.
