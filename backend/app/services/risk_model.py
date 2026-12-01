"""Loads the trained credit-risk model and turns model inputs into a prediction.

This module only predicts. It knows nothing about grades or interest rates:
those are separate business policy (app/risk_policy.py).

If the model file is missing, unreadable or returns something that is not a
valid probability, a controlled error is raised. There is no fallback value.
"""
from __future__ import annotations

import json
import logging
import math
from dataclasses import dataclass
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

logger = logging.getLogger("setora.risk")


class ModelUnavailable(Exception):
    """The model artefact could not be loaded."""


class PredictionError(Exception):
    """The model was given unusable input or produced an invalid output."""


FEATURE_LABELS = {
    "loan_to_income": "Loan amount relative to annual income",
    "dti": "Existing debt repayments relative to income",
    "term_months": "Loan duration",
    "emp_length_years": "Time in current employment",
    "delinq_2yrs": "Late payments in the past two years",
    "revol_util": "Share of credit limit in use",
    "total_acc": "Number of credit accounts held",
    "longest_credit_length": "Length of credit history",
    "home_ownership": "Housing situation",
    "purpose": "Loan purpose",
}


@dataclass(frozen=True)
class Prediction:
    probability: float
    model_version: str
    model_inputs: dict          # the exact values the model saw, after range clipping
    contributions: list[dict]   # per-feature push on the estimate, largest first


def _logit(p: np.ndarray) -> np.ndarray:
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


class RiskModel:
    def __init__(self, artifact: dict, card: dict | None = None):
        required = {"model_version", "model_type", "preprocessor", "model", "calibrator",
                    "feature_spec", "transformed_features"}
        missing = required - set(artifact)
        if missing:
            raise ModelUnavailable(f"model artefact is missing keys: {sorted(missing)}")
        self.artifact = artifact
        self.card = card or {}
        self.version: str = artifact["model_version"]
        self.model_type: str = artifact["model_type"]
        spec = artifact["feature_spec"]
        self.numeric: list[str] = spec["numeric"]
        self.categorical: list[str] = spec["categorical"]
        self.categories: dict[str, list[str]] = spec["categories"]
        self.ranges: dict[str, dict] = spec["training_ranges"]
        self.columns = self.numeric + self.categorical
        self.booster = self._load_booster(artifact) if self.model_type == "xgboost" else None

    @staticmethod
    def _load_booster(artifact: dict):
        """The XGBoost model, rebuilt from XGBoost's own format.

        ml/train.py stores the booster as `save_raw("ubj")` bytes. A pickled XGBoost
        object is not portable: it carries the C++ random-generator state as text, and
        the Windows (MSVC) and Linux/macOS builds write that text differently, so a
        pickle made on one cannot be loaded on the other. Older artefacts that still
        hold a pickled XGBClassifier are accepted too.
        """
        import xgboost

        model = artifact["model"]
        try:
            if isinstance(model, (bytes, bytearray)):
                booster = xgboost.Booster()
                booster.load_model(bytearray(model))
                return booster
            return model.get_booster()
        except Exception as exc:
            raise ModelUnavailable(f"XGBoost model could not be loaded: {exc}") from exc

    def _iterations(self) -> dict:
        """Use the trees up to the early-stopping point, exactly as in training."""
        best = self.artifact.get("best_iteration")
        return {"iteration_range": (0, best + 1)} if best is not None else {}

    # ------------------------------------------------------------------ loading
    @classmethod
    def load(cls, artifact_path: Path, card_path: Path | None = None) -> RiskModel:
        if not Path(artifact_path).exists():
            raise ModelUnavailable(
                f"model file not found at {artifact_path}. Train it with: python ml/train.py"
            )
        try:
            artifact = joblib.load(artifact_path)
        except Exception as exc:  # corrupt file, incompatible library version, ...
            raise ModelUnavailable(f"model file could not be loaded: {exc}") from exc
        card = None
        if card_path and Path(card_path).exists():
            card = json.loads(Path(card_path).read_text())
        model = cls(artifact, card)
        logger.info("Loaded risk model %s (%s)", model.version, model.model_type)
        return model

    # ------------------------------------------------------------------ prediction
    def _prepare(self, features: dict) -> tuple[pd.DataFrame, dict]:
        unknown = set(features) - set(self.columns)
        absent = set(self.columns) - set(features)
        if unknown or absent:
            raise PredictionError(
                f"model input mismatch: missing {sorted(absent)}, unexpected {sorted(unknown)}"
            )
        row: dict = {}
        clipped: list[str] = []
        for name in self.numeric:
            value = features[name]
            if value is None:
                row[name] = np.nan
                continue
            value = float(value)
            if not math.isfinite(value):
                raise PredictionError(f"{name} is not a finite number")
            low, high = self.ranges[name]["min"], self.ranges[name]["max"]
            if value < low or value > high:
                value = min(max(value, low), high)
                clipped.append(name)
            row[name] = value
        for name in self.categorical:
            value = features[name]
            if value not in self.categories[name]:
                raise PredictionError(f"{name}={value!r} is not a category the model knows")
            row[name] = value
        frame = pd.DataFrame([row], columns=self.columns)
        recorded = {k: (None if isinstance(v, float) and math.isnan(v) else v) for k, v in row.items()}
        recorded["clipped_to_training_range"] = clipped
        return frame, recorded

    def predict(self, features: dict) -> Prediction:
        frame, recorded = self._prepare(features)
        try:
            transformed = self.artifact["preprocessor"].transform(frame)
            if self.booster is not None:
                import xgboost

                raw = self.booster.predict(xgboost.DMatrix(transformed), **self._iterations())
            else:
                raw = self.artifact["model"].predict_proba(transformed)[:, 1]
            probability = float(
                self.artifact["calibrator"].predict_proba(_logit(raw).reshape(-1, 1))[0, 1]
            )
            contributions = self._contributions(transformed)
        except PredictionError:
            raise
        except Exception as exc:
            raise PredictionError(f"model failed to produce a prediction: {exc}") from exc
        if not math.isfinite(probability) or not 0.0 < probability < 1.0:
            raise PredictionError(f"model returned an invalid probability: {probability!r}")
        return Prediction(probability, self.version, recorded, contributions)

    def _contributions(self, transformed: np.ndarray) -> list[dict]:
        """How much each input pushed this estimate up or down (in log-odds).

        XGBoost: exact TreeSHAP values computed by XGBoost itself.
        Logistic regression: coefficient x standardised value.
        These describe the model's arithmetic. They are not causes.
        """
        if self.booster is not None:
            import xgboost

            values = self.booster.predict(
                xgboost.DMatrix(transformed), pred_contribs=True, **self._iterations()
            )[0, :-1]
        else:
            values = transformed[0] * self.artifact["model"].coef_[0]
        totals: dict[str, float] = {}
        for value, meta in zip(values, self.artifact["transformed_features"], strict=True):
            totals[meta["source"]] = totals.get(meta["source"], 0.0) + float(value)
        ranked = sorted(totals.items(), key=lambda item: abs(item[1]), reverse=True)
        return [
            {
                "feature": feature,
                "label": FEATURE_LABELS.get(feature, feature),
                "contribution": round(value, 4),
                "direction": "raises" if value > 0 else "lowers",
            }
            for feature, value in ranked
        ]

    # ------------------------------------------------------------------ description
    def describe(self) -> dict:
        """Public summary for the model-card endpoint. All numbers come from training."""
        card = self.card
        selected = (card.get("results") or {}).get(self.model_type, {})
        baseline = (card.get("results") or {}).get("logistic_regression", {})
        dataset = card.get("dataset") or {}
        return {
            "model_version": self.version,
            "model_type": self.model_type,
            "trained_at": card.get("trained_at"),
            "dataset": {
                "name": dataset.get("name"),
                "url": dataset.get("url"),
                "rows": dataset.get("rows"),
                "target_rate": dataset.get("target_rate"),
            },
            "split": card.get("split"),
            "features": [{"name": f, "label": FEATURE_LABELS.get(f, f)} for f in self.columns],
            "test_metrics": selected.get("test"),
            "baseline_test_metrics": baseline.get("test"),
            "global_influence": card.get("global_influence"),
            "explanation_method": (
                "TreeSHAP contributions computed by XGBoost"
                if self.model_type == "xgboost"
                else "Coefficient x standardised value"
            ),
            "limitations": card.get("limitations", []),
        }
