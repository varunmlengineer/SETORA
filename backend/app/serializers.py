"""Turn database rows into API responses, deciding who may see what."""
from __future__ import annotations

import uuid

from app import risk_policy
from app.models import (
    AuditEvent,
    BorrowerProfile,
    InvestorProfile,
    LoanApplication,
    Repayment,
    User,
)
from app.services.assessment import debt_to_income_pct, loan_to_income

FINANCIAL_FIELDS = (
    "annual_income_paise",
    "employment_status",
    "employment_tenure_years",
    "housing_status",
    "monthly_debt_paise",
    "credit_utilisation_pct",
    "total_credit_accounts",
    "credit_history_years",
    "delinquencies_2y",
)


def user_out(user: User, profile_completed: bool) -> dict:
    return {
        "id": user.id,
        "email": user.email,
        "full_name": user.full_name,
        "role": user.role,
        "profile_completed": profile_completed,
        "created_at": user.created_at,
    }


def financial_details(source: BorrowerProfile | LoanApplication) -> dict:
    return {field: getattr(source, field) for field in FINANCIAL_FIELDS}


def borrower_profile_out(profile: BorrowerProfile) -> dict:
    return {**financial_details(profile), "id": profile.id, "updated_at": profile.updated_at}


def investor_profile_out(profile: InvestorProfile) -> dict:
    return {
        "id": profile.id,
        "reference": profile.reference,
        "available_capital_paise": profile.available_capital_paise,
        "allocated_capital_paise": profile.allocated_capital_paise,
        "total_capital_paise": profile.available_capital_paise + profile.allocated_capital_paise,
        "max_risk_grade": profile.max_risk_grade,
        "max_allocation_per_loan_paise": profile.max_allocation_per_loan_paise,
        "auto_allocate": profile.auto_allocate,
        "updated_at": profile.updated_at,
    }


def assessment_out(loan: LoanApplication) -> dict | None:
    a = loan.assessment
    if a is None:
        return None
    return {
        "probability_of_default": a.probability_of_default,
        "risk_grade": a.risk_grade,
        "base_rate_bps": a.base_rate_bps,
        "risk_premium_bps": a.risk_premium_bps,
        "indicative_rate_bps": a.indicative_rate_bps,
        "model_version": a.model_version,
        "assessed_at": a.assessed_at,
        "explanation": a.explanation,
        "model_inputs": a.model_inputs,
    }


def loan_summary(loan: LoanApplication) -> dict:
    a = loan.assessment
    return {
        "id": loan.id,
        "reference": loan.reference,
        "status": loan.status,
        "requested_amount_paise": loan.requested_amount_paise,
        "term_months": loan.term_months,
        "purpose": loan.purpose,
        "funded_amount_paise": loan.funded_amount_paise,
        "remaining_amount_paise": loan.remaining_amount_paise,
        "funding_percentage": round(100 * loan.funded_amount_paise / loan.requested_amount_paise, 2),
        "risk_grade": a.risk_grade if a else None,
        "probability_of_default": a.probability_of_default if a else None,
        "indicative_rate_bps": a.indicative_rate_bps if a else None,
        "total_repayable_paise": loan.total_repayable_paise,
        "repaid_amount_paise": loan.repaid_amount_paise,
        "outstanding_paise": loan.outstanding_paise,
        "created_at": loan.created_at,
        "listed_at": loan.listed_at,
        "fully_funded_at": loan.fully_funded_at,
    }


def allocations_out(loan: LoanApplication, viewer_profile_id: uuid.UUID | None = None) -> list[dict]:
    """Allocations with pseudonymous investor references (never names or emails)."""
    return [
        {
            "id": a.id,
            "investor_reference": a.investor.reference,
            "amount_paise": a.amount_paise,
            "share_pct": round(100 * a.amount_paise / loan.requested_amount_paise, 2),
            "allocated_at": a.created_at,
            "is_you": viewer_profile_id is not None and a.investor_profile_id == viewer_profile_id,
        }
        for a in loan.allocations
    ]


def investors_count(loan: LoanApplication) -> int:
    return len({a.investor_profile_id for a in loan.allocations})


def loan_detail(loan: LoanApplication, assessment_error: dict | None = None) -> dict:
    return {
        **loan_summary(loan),
        "financial_details": financial_details(loan),
        "ineligibility_reasons": loan.ineligibility_reasons,
        "assessment": assessment_out(loan),
        "allocations": allocations_out(loan),
        "assessment_error": assessment_error,
    }


def borrower_snapshot(loan: LoanApplication) -> dict:
    return {
        "employment_status": loan.employment_status,
        "employment_tenure_years": loan.employment_tenure_years,
        "housing_status": loan.housing_status,
        "debt_to_income_pct": round(debt_to_income_pct(loan), 1),
        "loan_to_income_pct": round(100 * loan_to_income(loan), 1),
        "credit_utilisation_pct": loan.credit_utilisation_pct,
        "total_credit_accounts": loan.total_credit_accounts,
        "credit_history_years": loan.credit_history_years,
        "delinquencies_2y": loan.delinquencies_2y,
    }


def investor_position(
    loan: LoanApplication, profile: InvestorProfile, interested: bool
) -> dict:
    allocated = sum(a.amount_paise for a in loan.allocations if a.investor_profile_id == profile.id)
    cap_remaining = max(profile.max_allocation_per_loan_paise - allocated, 0)
    grade = loan.assessment.risk_grade if loan.assessment else None
    within = grade is not None and risk_policy.grade_within(grade, profile.max_risk_grade)
    reason = None
    if not within:
        reason = f"Grade {grade} is riskier than your limit of {profile.max_risk_grade}."
    elif cap_remaining == 0:
        reason = "You have reached your per-loan cap for this loan."
    elif profile.available_capital_paise == 0:
        reason = "You have no available capital."
    elif not profile.auto_allocate and not interested:
        reason = "Automatic allocation is off. Join this loan to take part."
    return {
        "interested": interested,
        "allocated_paise": allocated,
        "within_grade_limit": within,
        "cap_remaining_paise": cap_remaining,
        "eligible": reason is None,
        "ineligible_reason": reason,
    }


def repayment_out(repayment: Repayment, loan: LoanApplication) -> dict:
    return {
        "id": repayment.id,
        "loan_id": loan.id,
        "loan_reference": loan.reference,
        "amount_paise": repayment.amount_paise,
        "outstanding_after_paise": repayment.outstanding_after_paise,
        "recorded_at": repayment.created_at,
    }


def audit_event_out(event: AuditEvent, *, detail: bool = False) -> dict:
    out = {
        "id": event.id,
        "event_type": event.event_type,
        "loan_id": event.loan_id,
        "loan_reference": event.loan.reference,
        "occurred_at": event.occurred_at,
        "status": event.status,
        "tx_hash": event.tx_hash,
        "block_number": event.block_number,
        "contract_address": event.contract_address,
        "record_hash": event.record_hash_hex,
        "event_id": event.event_id_hex,
        "loan_ref": event.loan_ref_hex,
        "attempts": event.attempts,
        "last_error": event.last_error,
        "submitted_at": event.submitted_at,
        "confirmed_at": event.confirmed_at,
    }
    if detail:
        out["payload"] = event.payload
    return out
