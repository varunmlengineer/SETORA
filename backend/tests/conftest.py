"""Shared test setup.

Tests run against a real PostgreSQL database (TEST_DATABASE_URL), because the
things worth testing here - row locks, CHECK constraints, unique constraints -
only behave like production on PostgreSQL. The schema is built by running the
Alembic migrations, so the migrations are tested too.
"""
from __future__ import annotations

import os

TEST_DATABASE_URL = os.environ.get(
    "TEST_DATABASE_URL", "postgresql+psycopg://setora:setora@127.0.0.1:5432/setora_test"
)
# Must be set before the application is imported.
os.environ["DATABASE_URL"] = TEST_DATABASE_URL
os.environ["JWT_SECRET"] = "test-only-secret-not-used-anywhere-else-0123456789"
os.environ["AUDIT_WORKER_ENABLED"] = "false"
os.environ["CHAIN_ENABLED"] = "false"
os.environ["COOKIE_SECURE"] = "false"

import pytest  # noqa: E402
from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import text  # noqa: E402

from app.database import Base, get_engine, get_session_factory  # noqa: E402
from app.main import app  # noqa: E402

BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PASSWORD = "Str0ng-enough-pass"

FINANCIALS = {
    "annual_income_paise": 9_00_000_00,       # Rs 9,00,000 a year
    "employment_status": "EMPLOYED",
    "employment_tenure_years": 6,
    "housing_status": "RENT",
    "monthly_debt_paise": 8_000_00,           # Rs 8,000 a month -> DTI about 10.7%
    "credit_utilisation_pct": 30,
    "total_credit_accounts": 8,
    "credit_history_years": 9,
    "delinquencies_2y": 0,
}
LOAN = {
    **FINANCIALS,
    "requested_amount_paise": 1_00_000_00,    # Rs 1,00,000
    "term_months": 36,
    "purpose": "home_improvement",
}


@pytest.fixture(scope="session", autouse=True)
def _database():
    """Fresh schema, built by the migrations, once per test session."""
    engine = get_engine()
    with engine.begin() as connection:
        connection.execute(text("DROP SCHEMA public CASCADE"))
        connection.execute(text("CREATE SCHEMA public"))
    config = Config(os.path.join(BACKEND_DIR, "alembic.ini"))
    config.set_main_option("script_location", os.path.join(BACKEND_DIR, "alembic"))
    command.upgrade(config, "head")
    yield
    engine.dispose()


@pytest.fixture(scope="session")
def _started_app(_database):
    """Run application start-up once (loads the risk model)."""
    with TestClient(app):
        yield app


@pytest.fixture(autouse=True)
def _clean_tables(_started_app):
    tables = ", ".join(f'"{t.name}"' for t in Base.metadata.sorted_tables)
    with get_engine().begin() as connection:
        connection.execute(text(f"TRUNCATE {tables} RESTART IDENTITY CASCADE"))
    yield


@pytest.fixture
def new_client(_started_app):
    """Factory for independent API clients (each has its own cookie jar)."""
    def make() -> TestClient:
        return TestClient(app)

    return make


@pytest.fixture
def client(new_client) -> TestClient:
    return new_client()


@pytest.fixture
def db():
    with get_session_factory()() as session:
        yield session


_counter = {"n": 0}


def unique_email(prefix: str) -> str:
    _counter["n"] += 1
    return f"{prefix}{_counter['n']}@setora.example"


def register(client: TestClient, role: str, email: str | None = None, **overrides) -> dict:
    body = {
        "full_name": "Test Person",
        "email": email or unique_email(role.lower()),
        "password": PASSWORD,
        "role": role,
        "accept_terms": True,
        **overrides,
    }
    response = client.post("/api/auth/register", json=body)
    assert response.status_code == 201, response.text
    return response.json()


@pytest.fixture
def borrower(new_client) -> TestClient:
    """A logged-in borrower with a completed profile."""
    client = new_client()
    register(client, "BORROWER")
    assert client.put("/api/borrower/profile", json=FINANCIALS).status_code == 200
    return client


@pytest.fixture
def make_borrower(new_client):
    def make() -> TestClient:
        client = new_client()
        register(client, "BORROWER")
        assert client.put("/api/borrower/profile", json=FINANCIALS).status_code == 200
        return client

    return make


@pytest.fixture
def make_investor(new_client):
    """Factory: a logged-in investor with a profile. Amounts are in rupees for readability."""
    def make(capital_rupees: int = 50_000, *, max_grade: str = "F",
             cap_rupees: int = 10_00_000, auto: bool = True) -> TestClient:
        client = new_client()
        register(client, "INVESTOR")
        response = client.put(
            "/api/investor/profile",
            json={
                "available_capital_paise": capital_rupees * 100,
                "max_risk_grade": max_grade,
                "max_allocation_per_loan_paise": cap_rupees * 100,
                "auto_allocate": auto,
            },
        )
        assert response.status_code == 200, response.text
        client.profile = response.json()
        return client

    return make


def apply(client: TestClient, **overrides) -> dict:
    response = client.post("/api/borrower/applications", json={**LOAN, **overrides})
    assert response.status_code == 201, response.text
    return response.json()


def listed_loan(client: TestClient, **overrides) -> dict:
    """Apply and list for matching. Returns the loan detail."""
    loan = apply(client, **overrides)
    assert loan["status"] == "ASSESSED", loan
    response = client.post(f"/api/borrower/applications/{loan['id']}/list")
    assert response.status_code == 200, response.text
    return response.json()


def error_code(response) -> str:
    return response.json()["error"]["code"]
