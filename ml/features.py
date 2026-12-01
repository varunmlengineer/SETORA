"""Feature definitions for the Setora credit-risk model.

This module is the training-side source of truth for which columns the model
sees. The trained artefact carries the same list (``feature_spec``), and the
backend builds its prediction input from that spec, so the two cannot drift
silently: if a column is missing or renamed the backend refuses to predict.

Design decisions (see ml/README.md for the reasoning):

* Money enters the model only as ratios (loan-to-income, debt-to-income).
  The dataset is in US dollars and Setora works in Indian rupees; ratios are
  unit-free, so no exchange rate is baked into the model.
* ``int_rate`` is dropped. It is the original lender's own price for the loan,
  i.e. the output of somebody else's risk model. Setora derives its rate from
  the predicted probability, so using it would be circular.
* ``addr_state`` (US state) and ``verification_status`` (an internal process
  flag of the original lender) have no equivalent in Setora and are dropped.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

TARGET = "bad_loan"

NUMERIC_FEATURES = [
    "loan_to_income",          # requested amount / annual income
    "dti",                     # monthly debt payments / monthly income, in percent
    "term_months",             # 36 or 60
    "emp_length_years",        # 0-10 (10 means ten or more); missing if not employed
    "delinq_2yrs",             # payments 30+ days late in the past two years
    "revol_util",              # revolving credit utilisation, in percent
    "total_acc",               # number of credit accounts ever held
    "longest_credit_length",   # years since the oldest credit account
]
CATEGORICAL_FEATURES = ["home_ownership", "purpose"]
MODEL_FEATURES = NUMERIC_FEATURES + CATEGORICAL_FEATURES

DROPPED_COLUMNS = {
    "int_rate": "original lender's own risk-based price (circular for Setora's pricing)",
    "addr_state": "US state of residence; not transferable to the Setora context",
    "verification_status": "original lender's internal process flag; no Setora equivalent",
    "loan_amnt": "USD level; used only through the unit-free loan_to_income ratio",
    "annual_inc": "USD level; used only through the unit-free loan_to_income ratio",
}

HOME_OWNERSHIP_LEVELS = ["MORTGAGE", "OWN", "RENT", "OTHER"]


def build_feature_frame(raw: pd.DataFrame) -> pd.DataFrame:
    """Turn the raw dataset columns into the model's input columns."""
    out = pd.DataFrame(index=raw.index)
    income = raw["annual_inc"].where(raw["annual_inc"] > 0)
    out["loan_to_income"] = raw["loan_amnt"] / income
    out["dti"] = raw["dti"]
    out["term_months"] = raw["term"].astype(str).str.extract(r"(\d+)")[0].astype(float)
    out["emp_length_years"] = raw["emp_length"]
    out["delinq_2yrs"] = raw["delinq_2yrs"]
    out["revol_util"] = raw["revol_util"]
    out["total_acc"] = raw["total_acc"]
    out["longest_credit_length"] = raw["longest_credit_length"]
    # NONE / ANY are a handful of rows; fold them into OTHER.
    home = raw["home_ownership"].astype(str).str.upper()
    out["home_ownership"] = np.where(home.isin(HOME_OWNERSHIP_LEVELS), home, "OTHER")
    out["purpose"] = raw["purpose"].astype(str)
    return out[MODEL_FEATURES]
