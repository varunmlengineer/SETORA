"""Public information: health check, business policy, model card."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from sqlalchemy import text
from sqlalchemy.orm import Session

from app import risk_policy
from app.database import get_db
from app.errors import unavailable
from app.models import LOAN_PURPOSES, EmploymentStatus, HousingStatus
from app.schemas import Health

router = APIRouter(prefix="/api", tags=["System"])

DISCLAIMER = (
    "Setora is an academic research and demonstration prototype. All loan applications, risk "
    "estimates, interest rates, allocations and funding activities are simulated. The platform "
    "does not facilitate actual lending, investment, payments or financial settlement. Risk "
    "estimates are not guarantees of repayment."
)


@router.get("/health", response_model=Health, summary="Health check")
def health(request: Request, db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
        database = True
    except Exception:
        database = False
    model = request.app.state.risk_model
    chain = request.app.state.chain
    chain_state = "not_configured" if chain is None else ("connected" if chain.is_available() else "unreachable")
    return {
        "status": "ok" if database and model is not None else "degraded",
        "database": database,
        "risk_model": model is not None,
        "risk_model_version": model.version if model else None,
        "audit_chain": chain_state,
        "audit_worker": request.app.state.audit_worker_running,
    }


@router.get("/meta/policy", summary="Risk grades, pricing, eligibility and matching rules")
def policy():
    """The single source of these numbers. The frontend displays them; it never defines its own."""
    return {
        **risk_policy.policy_document(),
        "loan_purposes": list(LOAN_PURPOSES),
        "employment_statuses": [e.value for e in EmploymentStatus],
        "housing_statuses": [h.value for h in HousingStatus],
        "disclaimer": DISCLAIMER,
    }


@router.get("/meta/model", summary="Model card of the credit-risk model in use")
def model_card(request: Request):
    """Version, training data and held-out test results, exactly as produced by ml/train.py."""
    model = request.app.state.risk_model
    if model is None:
        raise unavailable("risk_model_unavailable", "The risk model is not loaded.")
    return model.describe()
