"""Risk assessment workflow for a loan application.

    validate -> eligibility rules -> model inputs -> probability (model)
             -> grade (policy) -> indicative rate (policy) -> persist

The model, the grading and the pricing are three separate steps on purpose:
the model predicts risk, the policy decides what that means.
"""
from __future__ import annotations

from sqlalchemy.orm import Session

from app import risk_policy
from app.errors import AppError, conflict
from app.models import EmploymentStatus, LoanApplication, LoanStatus, RiskAssessment, utcnow
from app.services.risk_model import ModelUnavailable, PredictionError, RiskModel


def debt_to_income_pct(loan: LoanApplication) -> float:
    return 100 * (loan.monthly_debt_paise * 12) / loan.annual_income_paise


def loan_to_income(loan: LoanApplication) -> float:
    return loan.requested_amount_paise / loan.annual_income_paise


def model_inputs_for(loan: LoanApplication) -> dict:
    """Map application fields onto the columns the model was trained on."""
    employed = loan.employment_status in (
        EmploymentStatus.EMPLOYED.value,
        EmploymentStatus.SELF_EMPLOYED.value,
    )
    tenure = loan.employment_tenure_years
    return {
        "loan_to_income": loan_to_income(loan),
        "dti": debt_to_income_pct(loan),
        "term_months": float(loan.term_months),
        # The training data records tenure as 0-10 (10 = ten or more) and leaves it
        # empty for borrowers without an employer; we mirror that.
        "emp_length_years": float(min(tenure, 10)) if employed and tenure is not None else None,
        "delinq_2yrs": float(loan.delinquencies_2y),
        "revol_util": float(loan.credit_utilisation_pct),
        "total_acc": float(loan.total_credit_accounts),
        "longest_credit_length": float(loan.credit_history_years),
        "home_ownership": loan.housing_status,
        "purpose": loan.purpose,
    }


def pre_model_reasons(loan: LoanApplication) -> list[dict]:
    """Rule-based eligibility checks that run before the model is asked anything."""
    reasons: list[dict] = []
    dti = debt_to_income_pct(loan)
    if dti >= risk_policy.MAX_DEBT_TO_INCOME_PCT:
        reasons.append(
            {
                "code": "debt_to_income_too_high",
                "message": f"Existing debt repayments are {dti:.1f}% of income. Setora can only "
                f"assess applications below {risk_policy.MAX_DEBT_TO_INCOME_PCT:.0f}%, because the "
                "risk model has no experience above that level.",
            }
        )
    lti = loan_to_income(loan)
    if lti > risk_policy.MAX_LOAN_TO_INCOME:
        reasons.append(
            {
                "code": "loan_to_income_too_high",
                "message": f"The requested amount is {lti:.0%} of annual income. The limit is "
                f"{risk_policy.MAX_LOAN_TO_INCOME:.0%}.",
            }
        )
    if loan.total_credit_accounts < risk_policy.MIN_CREDIT_ACCOUNTS:
        reasons.append(
            {
                "code": "no_credit_history",
                "message": "The risk model was trained only on borrowers with at least one credit "
                "account, so it cannot assess an application without any credit history.",
            }
        )
    return reasons


def assess_loan(db: Session, loan: LoanApplication, model: RiskModel | None) -> LoanApplication:
    """Assess a SUBMITTED application. Commits on success.

    Raises AppError 503 (model unavailable) or 502 (invalid prediction); in both
    cases nothing is written and the application stays SUBMITTED so that the
    assessment can be retried. No default probability is ever substituted.
    """
    if loan.status != LoanStatus.SUBMITTED.value:
        raise conflict("already_assessed", "This application has already been assessed.")

    reasons = pre_model_reasons(loan)
    if reasons:
        loan.status = LoanStatus.INELIGIBLE.value
        loan.ineligibility_reasons = reasons
        db.commit()
        return loan

    if model is None:
        raise AppError(
            503,
            "risk_model_unavailable",
            "The risk model is not available right now, so this application has not been "
            "assessed. It has been saved and you can retry the assessment.",
        )
    try:
        prediction = model.predict(model_inputs_for(loan))
    except ModelUnavailable as exc:
        raise AppError(503, "risk_model_unavailable", f"The risk model is not available: {exc}") from exc
    except PredictionError as exc:
        raise AppError(
            502, "risk_prediction_invalid", f"The risk model could not assess this application: {exc}"
        ) from exc

    rate = risk_policy.price_for(prediction.probability)
    db.add(
        RiskAssessment(
            loan_id=loan.id,
            probability_of_default=round(prediction.probability, 6),
            risk_grade=risk_policy.grade_for(prediction.probability),
            base_rate_bps=rate.base_rate_bps,
            risk_premium_bps=rate.risk_premium_bps,
            indicative_rate_bps=rate.indicative_rate_bps,
            model_version=prediction.model_version,
            model_inputs=prediction.model_inputs,
            explanation=prediction.contributions,
            assessed_at=utcnow(),
        )
    )
    loan.status = LoanStatus.ASSESSED.value
    if prediction.probability >= risk_policy.MAX_LISTABLE_PD:
        loan.status = LoanStatus.INELIGIBLE.value
        loan.ineligibility_reasons = [
            {
                "code": "estimated_risk_too_high",
                "message": f"The estimated probability of default is {prediction.probability:.1%}. "
                f"Applications at or above {risk_policy.MAX_LISTABLE_PD:.0%} are not listed for matching.",
            }
        ]
    db.commit()
    db.refresh(loan)
    return loan
