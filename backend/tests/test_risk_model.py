"""The trained model artefact: loading, predicting, explaining, failing safely."""
from __future__ import annotations

import pytest

from app.config import get_settings
from app.main import app
from app.services.risk_model import FEATURE_LABELS, ModelUnavailable, PredictionError, RiskModel

SAFE = {
    "loan_to_income": 0.08, "dti": 6.0, "term_months": 36.0, "emp_length_years": 10.0,
    "delinq_2yrs": 0.0, "revol_util": 15.0, "total_acc": 25.0, "longest_credit_length": 20.0,
    "home_ownership": "MORTGAGE", "purpose": "credit_card",
}
RISKY = {
    "loan_to_income": 0.45, "dti": 34.0, "term_months": 60.0, "emp_length_years": None,
    "delinq_2yrs": 4.0, "revol_util": 95.0, "total_acc": 6.0, "longest_credit_length": 3.0,
    "home_ownership": "RENT", "purpose": "small_business",
}


@pytest.fixture
def model() -> RiskModel:
    return app.state.risk_model


def test_model_is_loaded_with_its_card(model):
    assert model is not None and model.version.startswith("setora-pd-")
    assert set(model.columns) == set(FEATURE_LABELS)
    metrics = model.describe()["test_metrics"]
    for key in ("roc_auc", "precision", "recall", "f1", "confusion_matrix", "calibration"):
        assert key in metrics
    assert 0.5 < metrics["roc_auc"] < 1.0      # better than chance; not claiming more than that


def test_prediction_is_a_valid_probability_with_an_explanation(model):
    prediction = model.predict(SAFE)
    assert 0.0 < prediction.probability < 1.0
    assert prediction.model_version == model.version
    assert {c["feature"] for c in prediction.contributions} == set(model.columns)
    sizes = [abs(c["contribution"]) for c in prediction.contributions]
    assert sizes == sorted(sizes, reverse=True)
    assert all(c["direction"] in ("raises", "lowers") for c in prediction.contributions)


def test_riskier_profile_gets_a_higher_estimate(model):
    assert model.predict(RISKY).probability > model.predict(SAFE).probability + 0.10


def test_same_input_gives_the_same_output(model):
    assert model.predict(SAFE).probability == model.predict(SAFE).probability


def test_out_of_range_values_are_clipped_and_recorded(model):
    prediction = model.predict({**SAFE, "revol_util": 400.0})
    assert "revol_util" in prediction.model_inputs["clipped_to_training_range"]
    assert prediction.model_inputs["revol_util"] == model.ranges["revol_util"]["max"]


def test_unknown_category_is_refused(model):
    with pytest.raises(PredictionError):
        model.predict({**SAFE, "purpose": "space_tourism"})


def test_missing_or_extra_columns_are_refused(model):
    incomplete = {k: v for k, v in SAFE.items() if k != "dti"}
    with pytest.raises(PredictionError):
        model.predict(incomplete)
    with pytest.raises(PredictionError):
        model.predict({**SAFE, "favourite_colour": "green"})


def test_missing_model_file_raises_a_controlled_error(tmp_path):
    with pytest.raises(ModelUnavailable):
        RiskModel.load(tmp_path / "nope.joblib")


def test_corrupt_model_file_raises_a_controlled_error(tmp_path):
    broken = tmp_path / "broken.joblib"
    broken.write_bytes(b"this is not a model")
    with pytest.raises(ModelUnavailable):
        RiskModel.load(broken)


def test_backend_columns_match_the_trained_artefact():
    """The contract between ml/ and backend/: same column names, or no prediction."""
    import joblib

    artefact = joblib.load(get_settings().model_artifact_path)
    spec = artefact["feature_spec"]
    assert set(spec["numeric"] + spec["categorical"]) == set(SAFE)
