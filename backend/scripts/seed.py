"""Load demonstration data by driving the real API in-process.

Every record is created through the same endpoints the frontend uses, so the
demo data has genuine risk assessments (from the trained model), genuine
allocations (from the matching engine) and genuine audit records.

    python -m scripts.seed            refuses to run if users already exist
    python -m scripts.seed --reset    wipes ALL data first, then seeds

Passwords: every demo account gets SEED_DEMO_PASSWORD from the environment
(.env). If it is not set, a random one is generated and printed once.
All amounts are simulated. No real money is involved anywhere.
"""
from __future__ import annotations

import argparse
import os
import secrets
import sys

os.environ.setdefault("AUDIT_WORKER_ENABLED", "false")  # the running API anchors events, not the seed

from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import func, select, text  # noqa: E402

from app.config import get_settings  # noqa: E402
from app.database import Base, get_engine, get_session_factory  # noqa: E402
from app.main import app  # noqa: E402
from app.models import User  # noqa: E402
from app.money import format_inr  # noqa: E402

RS = 100

BORROWERS = {
    "demo.borrower@setora.example": ("Asha Raman", dict(
        annual_income_paise=14_40_000 * RS, employment_status="EMPLOYED", employment_tenure_years=7,
        housing_status="RENT", monthly_debt_paise=14_000 * RS, credit_utilisation_pct=28,
        total_credit_accounts=11, credit_history_years=10, delinquencies_2y=0)),
    "vikram.borrower@setora.example": ("Vikram Sethi", dict(
        annual_income_paise=9_60_000 * RS, employment_status="SELF_EMPLOYED", employment_tenure_years=3,
        housing_status="RENT", monthly_debt_paise=17_000 * RS, credit_utilisation_pct=64,
        total_credit_accounts=7, credit_history_years=5, delinquencies_2y=1)),
    "neha.borrower@setora.example": ("Neha Kulkarni", dict(
        annual_income_paise=7_20_000 * RS, employment_status="EMPLOYED", employment_tenure_years=2,
        housing_status="OTHER", monthly_debt_paise=9_000 * RS, credit_utilisation_pct=41,
        total_credit_accounts=5, credit_history_years=4, delinquencies_2y=0)),
}

INVESTORS = {
    "demo.investor@setora.example": ("Meera Iyer", dict(
        available_capital_paise=2_00_000 * RS, max_risk_grade="D",
        max_allocation_per_loan_paise=60_000 * RS, auto_allocate=True)),
    "rohan.investor@setora.example": ("Rohan Mehta", dict(
        available_capital_paise=1_20_000 * RS, max_risk_grade="C",
        max_allocation_per_loan_paise=50_000 * RS, auto_allocate=True)),
    "kavya.investor@setora.example": ("Kavya Nair", dict(
        available_capital_paise=75_000 * RS, max_risk_grade="E",
        max_allocation_per_loan_paise=40_000 * RS, auto_allocate=True)),
}


def ok(response, expected=(200, 201)):
    if response.status_code not in expected:
        raise SystemExit(f"Seed step failed ({response.status_code}): {response.text}")
    return response.json()


def signup(email: str, name: str, role: str, password: str) -> TestClient:
    client = TestClient(app)
    ok(client.post("/api/auth/register", json={
        "full_name": name, "email": email, "password": password, "role": role, "accept_terms": True}))
    return client


def apply(client: TestClient, profile: dict, **loan) -> dict:
    return ok(client.post("/api/borrower/applications", json={**profile, **loan}))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--reset", action="store_true", help="delete ALL existing data first")
    args = parser.parse_args()

    with get_session_factory()() as db:
        existing = db.execute(select(func.count(User.id))).scalar_one()
    if existing and not args.reset:
        print(f"The database already has {existing} user(s). Use --reset to wipe it and seed again.")
        return 1
    if args.reset:
        tables = ", ".join(f'"{t.name}"' for t in Base.metadata.sorted_tables)
        with get_engine().begin() as connection:
            connection.execute(text(f"TRUNCATE {tables} RESTART IDENTITY CASCADE"))

    configured = get_settings().seed_demo_password
    password = configured or (secrets.token_urlsafe(9) + "7a")
    generated = not configured

    with TestClient(app):  # runs start-up, which loads the risk model
        if app.state.risk_model is None:
            print("The risk model is not available. Train it first: python ml/train.py")
            return 1

        borrowers = {}
        for email, (name, profile) in BORROWERS.items():
            client = signup(email, name, "BORROWER", password)
            ok(client.put("/api/borrower/profile", json=profile))
            borrowers[email] = (client, profile)
        investors = {}
        for email, (name, profile) in INVESTORS.items():
            client = signup(email, name, "INVESTOR", password)
            ok(client.put("/api/investor/profile", json=profile))
            investors[email] = client

        asha, asha_profile = borrowers["demo.borrower@setora.example"]
        vikram, vikram_profile = borrowers["vikram.borrower@setora.example"]
        neha, neha_profile = borrowers["neha.borrower@setora.example"]

        def listed(client, loan):
            return ok(client.post(f"/api/borrower/applications/{loan['id']}/list"))

        # 1. Fully funded across three investors, with two simulated repayments.
        loan_1 = listed(asha, apply(asha, asha_profile, requested_amount_paise=1_50_000 * RS,
                                    term_months=36, purpose="home_improvement"))
        ok(asha.post(f"/api/matching/loans/{loan_1['id']}/run"))
        for amount in (12_000, 6_500):
            ok(asha.post(f"/api/borrower/applications/{loan_1['id']}/repayments",
                         json={"amount_paise": amount * RS}))

        # 2. A riskier, longer loan: only some investors accept its grade -> partially funded.
        loan_2 = listed(vikram, apply(vikram, vikram_profile, requested_amount_paise=2_00_000 * RS,
                                      term_months=60, purpose="car"))
        ok(vikram.post(f"/api/matching/loans/{loan_2['id']}/run"))

        # 3. Listed and waiting: nobody has run the engine for it yet.
        loan_3 = listed(asha, apply(asha, asha_profile, requested_amount_paise=80_000 * RS,
                                    term_months=36, purpose="medical"))

        # 4. Assessed, terms not yet accepted by the borrower.
        loan_4 = apply(neha, neha_profile, requested_amount_paise=60_000 * RS,
                       term_months=36, purpose="debt_consolidation")

        # 5. Stopped by an eligibility rule (requested amount above 50% of income).
        loan_5 = apply(neha, neha_profile, requested_amount_paise=4_50_000 * RS,
                       term_months=60, purpose="car")

        # 6. Assessed, but the estimated risk is above the listing limit.
        loan_6 = apply(vikram, vikram_profile, requested_amount_paise=2_40_000 * RS,
                       term_months=60, purpose="small_business")

        print("\nSeeded loans")
        print(f"{'reference':<12} {'borrower':<14} {'amount':>13} {'term':>5} {'grade':>5} {'PD':>7} {'rate':>7}  status")
        rows = [(asha, loan_1, "Asha"), (vikram, loan_2, "Vikram"), (asha, loan_3, "Asha"),
                (neha, loan_4, "Neha"), (neha, loan_5, "Neha"), (vikram, loan_6, "Vikram")]
        for client, loan, who in rows:
            d = ok(client.get(f"/api/borrower/applications/{loan['id']}"))
            a = d["assessment"]
            print(f"{d['reference']:<12} {who:<14} {format_inr(d['requested_amount_paise']):>13} "
                  f"{d['term_months']:>5} {(a['risk_grade'] if a else '-'):>5} "
                  f"{(format(a['probability_of_default'], '.1%') if a else '-'):>7} "
                  f"{(format(a['indicative_rate_bps'] / 100, '.2f') + '%' if a else '-'):>7}  "
                  f"{d['status']} ({d['funding_percentage']:.0f}% funded)")

        print("\nInvestors")
        for email, client in investors.items():
            p = ok(client.get("/api/investor/profile"))
            print(f"  {email:<34} {p['reference']}  available {format_inr(p['available_capital_paise']):>12}"
                  f"  allocated {format_inr(p['allocated_capital_paise']):>12}  accepts up to grade {p['max_risk_grade']}")

    print("\nDemo accounts (all simulated)")
    for email in list(BORROWERS) + list(INVESTORS):
        print(f"  {email}")
    if generated:
        print(f"\nGenerated password for every demo account: {password}")
        print("Set SEED_DEMO_PASSWORD in .env to choose your own.")
    else:
        print("\nPassword: the value of SEED_DEMO_PASSWORD in your .env")
    return 0


if __name__ == "__main__":
    sys.exit(main())
