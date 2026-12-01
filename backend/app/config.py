"""Runtime settings, read from environment variables (see .env.example).

Secrets are never given a default here: the application refuses to start
without JWT_SECRET, so a forgotten secret cannot silently fall back to a
value that is sitting in the source code.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(REPO_ROOT / ".env", ".env"), env_file_encoding="utf-8", extra="ignore"
    )

    # Database
    database_url: str = "postgresql+psycopg://setora:setora@127.0.0.1:5432/setora"

    # Authentication
    jwt_secret: str = Field(min_length=32)
    jwt_algorithm: str = "HS256"
    access_token_minutes: int = 120
    cookie_name: str = "setora_session"
    cookie_secure: bool = False  # set true when served over HTTPS

    # Risk model
    model_artifact_path: Path = REPO_ROOT / "ml" / "artifacts" / "credit_risk_model.joblib"
    model_card_path: Path = REPO_ROOT / "ml" / "artifacts" / "model_card.json"

    # Blockchain audit trail (local Hardhat node)
    chain_enabled: bool = True
    chain_rpc_url: str = "http://127.0.0.1:8545"
    chain_deployment_file: Path = REPO_ROOT / "blockchain" / "deployments" / "localhost.json"
    chain_writer_private_key: str | None = None
    chain_receipt_timeout_seconds: int = 20

    # Audit outbox worker (runs inside the API process)
    audit_worker_enabled: bool = True
    audit_worker_interval_seconds: float = 3.0
    audit_max_attempts: int = 5
    audit_retry_seconds: int = 10

    # Demo data (scripts/seed.py)
    seed_demo_password: str | None = None


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
