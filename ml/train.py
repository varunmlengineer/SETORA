"""Train and evaluate the Setora credit-risk model.

Pipeline
  1. Load the dataset with pandas and inspect it.
  2. Drop unsuitable columns, build unit-free features (ml/features.py).
  3. Stratified 70 / 15 / 15 split (the dataset has no issue date, so a
     temporal split is not possible).
  4. Fit preprocessing on the training split only.
  5. Train a Logistic Regression baseline and an XGBoost classifier, both
     weighted for class imbalance.
  6. Recalibrate each model's probabilities on the validation split.
  7. Compare on validation, report the final numbers on the untouched test split.
  8. Save the selected model, its preprocessing and a model card.

Usage:  python ml/train.py
Every number in ml/artifacts/ is produced by this script; nothing is typed in by hand.
"""
from __future__ import annotations

import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import sklearn
import xgboost
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    average_precision_score,
    brier_score_loss,
    confusion_matrix,
    log_loss,
    precision_recall_curve,
    precision_recall_fscore_support,
    roc_auc_score,
)
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from xgboost import XGBClassifier

sys.path.insert(0, str(Path(__file__).resolve().parent))
from features import (  # noqa: E402
    CATEGORICAL_FEATURES,
    DROPPED_COLUMNS,
    MODEL_FEATURES,
    NUMERIC_FEATURES,
    TARGET,
    build_feature_frame,
)

ROOT = Path(__file__).resolve().parent
DATA_PATH = ROOT / "data" / "raw" / "loan.csv"
ARTIFACT_DIR = ROOT / "artifacts"
SEED = 42


# --------------------------------------------------------------------------- helpers
def logit(p: np.ndarray) -> np.ndarray:
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def fit_calibrator(raw_prob: np.ndarray, y: np.ndarray) -> LogisticRegression:
    """Platt-style recalibration on the log-odds of the raw model output.

    Class weighting inflates raw probabilities. Refitting an intercept and
    slope on held-out data brings them back to the observed default rate
    while keeping the ordering (and so ROC-AUC) unchanged.
    """
    calibrator = LogisticRegression(C=1e6, solver="lbfgs", max_iter=1000)
    calibrator.fit(logit(raw_prob).reshape(-1, 1), y)
    return calibrator


def calibrated(calibrator: LogisticRegression, raw_prob: np.ndarray) -> np.ndarray:
    return calibrator.predict_proba(logit(raw_prob).reshape(-1, 1))[:, 1]


def best_f1_threshold(y: np.ndarray, prob: np.ndarray) -> float:
    precision, recall, thresholds = precision_recall_curve(y, prob)
    f1 = 2 * precision[:-1] * recall[:-1] / np.clip(precision[:-1] + recall[:-1], 1e-12, None)
    return float(thresholds[int(np.argmax(f1))])


def calibration_table(y: np.ndarray, prob: np.ndarray, bins: int = 10) -> list[dict]:
    frame = pd.DataFrame({"y": y, "p": prob})
    frame["bin"] = pd.qcut(frame["p"], q=bins, labels=False, duplicates="drop")
    rows = []
    for bin_id, group in frame.groupby("bin"):
        rows.append(
            {
                "bin": int(bin_id) + 1,
                "count": int(len(group)),
                "mean_predicted": round(float(group["p"].mean()), 4),
                "observed_rate": round(float(group["y"].mean()), 4),
            }
        )
    return rows


def evaluate(y: np.ndarray, prob: np.ndarray, threshold: float) -> dict:
    pred = (prob >= threshold).astype(int)
    precision, recall, f1, _ = precision_recall_fscore_support(
        y, pred, average="binary", zero_division=0
    )
    tn, fp, fn, tp = confusion_matrix(y, pred, labels=[0, 1]).ravel()
    return {
        "roc_auc": round(float(roc_auc_score(y, prob)), 4),
        "pr_auc": round(float(average_precision_score(y, prob)), 4),
        "brier": round(float(brier_score_loss(y, prob)), 4),
        "log_loss": round(float(log_loss(y, prob)), 4),
        "threshold": round(float(threshold), 4),
        "precision": round(float(precision), 4),
        "recall": round(float(recall), 4),
        "f1": round(float(f1), 4),
        "accuracy": round(float((pred == y).mean()), 4),
        "confusion_matrix": {"tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp)},
        "calibration": calibration_table(y, prob),
    }


def source_of(transformed_name: str) -> str:
    """Map a transformed column back to the model feature it came from."""
    name = transformed_name.split("__", 1)[1]
    if name.startswith("missingindicator_"):
        return name[len("missingindicator_"):]
    for feature in sorted(MODEL_FEATURES, key=len, reverse=True):
        if name == feature or name.startswith(feature + "_"):
            return feature
    raise ValueError(f"cannot map transformed feature {transformed_name!r}")


# --------------------------------------------------------------------------- main
def main() -> int:
    if not DATA_PATH.exists():
        print(f"Dataset not found at {DATA_PATH}. Run: python ml/download_data.py")
        return 1

    # 1. Load and inspect --------------------------------------------------------
    raw = pd.read_csv(DATA_PATH)
    data_sha = hashlib.sha256(DATA_PATH.read_bytes()).hexdigest()
    inspection = {
        "rows": int(raw.shape[0]),
        "columns": list(raw.columns),
        "dtypes": {c: str(t) for c, t in raw.dtypes.items()},
        "missing_values": {c: int(n) for c, n in raw.isna().sum().items() if n},
        "target_counts": {str(k): int(v) for k, v in raw[TARGET].value_counts().items()},
        "target_rate": round(float(raw[TARGET].mean()), 4),
        "sha256": data_sha,
    }
    print("== Dataset inspection ==")
    print(json.dumps(inspection, indent=2))

    # 2. Features ----------------------------------------------------------------
    X = build_feature_frame(raw)
    y = raw[TARGET].astype(int)
    keep = X["loan_to_income"].notna()  # rows with no usable income cannot form the ratio
    dropped_rows = int((~keep).sum())
    X, y = X[keep], y[keep]
    print(f"\nDropped {dropped_rows} rows without a usable annual income.")
    print(f"Dropped columns: {json.dumps(DROPPED_COLUMNS, indent=2)}")

    # 3. Split -------------------------------------------------------------------
    X_train, X_hold, y_train, y_hold = train_test_split(
        X, y, test_size=0.30, stratify=y, random_state=SEED
    )
    X_val, X_test, y_val, y_test = train_test_split(
        X_hold, y_hold, test_size=0.50, stratify=y_hold, random_state=SEED
    )
    split = {
        "strategy": "stratified random split (dataset has no issue date for a temporal split)",
        "train": int(len(X_train)),
        "validation": int(len(X_val)),
        "test": int(len(X_test)),
        "default_rate": {
            "train": round(float(y_train.mean()), 4),
            "validation": round(float(y_val.mean()), 4),
            "test": round(float(y_test.mean()), 4),
        },
    }
    print("\n== Split ==")
    print(json.dumps(split, indent=2))

    # 4. Preprocessing (fitted on the training split only) ---------------------------
    preprocessor = ColumnTransformer(
        transformers=[
            (
                "num",
                Pipeline(
                    [
                        ("impute", SimpleImputer(strategy="median", add_indicator=True)),
                        ("scale", StandardScaler()),
                    ]
                ),
                NUMERIC_FEATURES,
            ),
            (
                "cat",
                Pipeline(
                    [
                        ("impute", SimpleImputer(strategy="most_frequent")),
                        ("onehot", OneHotEncoder(handle_unknown="ignore", sparse_output=False)),
                    ]
                ),
                CATEGORICAL_FEATURES,
            ),
        ]
    )
    Xt_train = preprocessor.fit_transform(X_train)
    Xt_val = preprocessor.transform(X_val)
    Xt_test = preprocessor.transform(X_test)
    transformed_names = list(preprocessor.get_feature_names_out())
    transformed_features = [{"name": n, "source": source_of(n)} for n in transformed_names]

    y_train_a, y_val_a, y_test_a = y_train.to_numpy(), y_val.to_numpy(), y_test.to_numpy()
    negatives, positives = int((y_train_a == 0).sum()), int((y_train_a == 1).sum())

    # 5. Models ------------------------------------------------------------------
    logreg = LogisticRegression(class_weight="balanced", C=1.0, max_iter=2000, random_state=SEED)
    logreg.fit(Xt_train, y_train_a)

    xgb = XGBClassifier(
        n_estimators=1200,
        learning_rate=0.03,
        max_depth=4,
        min_child_weight=10,
        subsample=0.8,
        colsample_bytree=0.8,
        reg_lambda=2.0,
        scale_pos_weight=negatives / positives,
        tree_method="hist",
        eval_metric="auc",
        early_stopping_rounds=80,
        random_state=SEED,
        n_jobs=2,
    )
    xgb.fit(Xt_train, y_train_a, eval_set=[(Xt_val, y_val_a)], verbose=False)

    candidates = {"logistic_regression": logreg, "xgboost": xgb}
    results: dict[str, dict] = {}
    fitted: dict[str, dict] = {}
    for name, model in candidates.items():
        raw_val = model.predict_proba(Xt_val)[:, 1]
        raw_test = model.predict_proba(Xt_test)[:, 1]
        # 6. Recalibrate on validation
        calibrator = fit_calibrator(raw_val, y_val_a)
        p_val, p_test = calibrated(calibrator, raw_val), calibrated(calibrator, raw_test)
        threshold = best_f1_threshold(y_val_a, p_val)
        results[name] = {
            "validation": evaluate(y_val_a, p_val, threshold),
            "test": evaluate(y_test_a, p_test, threshold),
            "test_uncalibrated_brier": round(float(brier_score_loss(y_test_a, raw_test)), 4),
        }
        fitted[name] = {"model": model, "calibrator": calibrator, "threshold": threshold, "p_test": p_test}
        t = results[name]["test"]
        print(
            f"\n== {name} (test) ==\n"
            f"ROC-AUC {t['roc_auc']}  PR-AUC {t['pr_auc']}  Brier {t['brier']}\n"
            f"threshold {t['threshold']}: precision {t['precision']}  recall {t['recall']}  F1 {t['f1']}\n"
            f"confusion matrix {t['confusion_matrix']}"
        )

    # 7. Select on validation ROC-AUC (ties go to the simpler baseline) -----------------
    selected = max(
        candidates,
        key=lambda n: (results[n]["validation"]["roc_auc"], n == "logistic_regression"),
    )
    chosen = fitted[selected]
    print(f"\nSelected model: {selected}")

    # Global influence: mean absolute contribution per source feature on the test split.
    if selected == "xgboost":
        booster = xgb.get_booster()
        contribs = booster.predict(
            xgboost.DMatrix(Xt_test), pred_contribs=True, iteration_range=(0, xgb.best_iteration + 1)
        )[:, :-1]
        method = "mean |TreeSHAP contribution| (log-odds), XGBoost pred_contribs"
    else:
        contribs = Xt_test * logreg.coef_[0]
        method = "mean |coefficient x standardised value| (log-odds)"
    influence: dict[str, float] = {}
    for column, feature in enumerate(transformed_features):
        influence[feature["source"]] = influence.get(feature["source"], 0.0) + float(
            np.abs(contribs[:, column]).mean()
        )
    total = sum(influence.values())
    global_influence = [
        {"feature": f, "share": round(v / total, 4)}
        for f, v in sorted(influence.items(), key=lambda kv: kv[1], reverse=True)
    ]

    # Ranges seen in training: the backend refuses or clips inputs outside them.
    training_ranges = {
        f: {
            "min": round(float(X_train[f].min()), 4),
            "p01": round(float(X_train[f].quantile(0.01)), 4),
            "median": round(float(X_train[f].median()), 4),
            "p99": round(float(X_train[f].quantile(0.99)), 4),
            "max": round(float(X_train[f].max()), 4),
        }
        for f in NUMERIC_FEATURES
    }
    categories = {f: sorted(X_train[f].dropna().unique().tolist()) for f in CATEGORICAL_FEATURES}

    pd_distribution = {
        f"p{q:02d}": round(float(np.quantile(chosen["p_test"], q / 100)), 4)
        for q in (1, 5, 10, 25, 50, 75, 90, 95, 99)
    }

    trained_at = datetime.now(timezone.utc)
    version = f"setora-pd-{'xgb' if selected == 'xgboost' else 'logreg'}-{trained_at:%Y%m%d}-{data_sha[:6]}"
    model_card = {
        "model_version": version,
        "model_type": selected,
        "trained_at": trained_at.isoformat(timespec="seconds"),
        "dataset": {
            "name": "H2O.ai loan.csv (cleaned extract of LendingClub public loan statistics)",
            "url": "https://github.com/h2oai/app-consumer-loan/blob/master/data/loan.csv",
            **inspection,
            "rows_dropped_no_income": dropped_rows,
        },
        "target": "bad_loan (1 = loan labelled bad in the source extract)",
        "features": MODEL_FEATURES,
        "dropped_columns": DROPPED_COLUMNS,
        "split": split,
        "class_imbalance": {
            "train_negatives": negatives,
            "train_positives": positives,
            "handling": "class_weight='balanced' (logistic regression), scale_pos_weight (XGBoost); "
            "probabilities recalibrated on validation; threshold chosen on validation for best F1",
        },
        "calibration": "Platt-style logistic recalibration on log-odds, fitted on the validation split",
        "selection_rule": "highest validation ROC-AUC",
        "results": results,
        "xgboost_best_iteration": int(xgb.best_iteration),
        "global_influence": {"method": method, "features": global_influence},
        "predicted_pd_distribution_test": pd_distribution,
        "library_versions": {
            "scikit-learn": sklearn.__version__,
            "xgboost": xgboost.__version__,
            "pandas": pd.__version__,
            "numpy": np.__version__,
        },
        "limitations": [
            "Trained on historical US consumer loans; applying it to Indian borrowers is a demonstration, not a validated credit score.",
            "Only loans that the original lender approved are in the data (selection bias).",
            "Inputs in Setora are self-declared and unverified.",
            "Outputs are estimates of default probability, not guarantees of repayment.",
        ],
    }

    # 8. Save --------------------------------------------------------------------
    ARTIFACT_DIR.mkdir(parents=True, exist_ok=True)
    # XGBoost is stored in its own format, not pickled: a pickled booster carries the C++
    # random-generator state as text, which Windows and Linux/macOS builds write differently,
    # so a pickle made on one platform cannot be loaded on the other.
    model = bytes(chosen["model"].get_booster().save_raw("ubj")) if selected == "xgboost" else chosen["model"]
    artifact = {
        "model_version": version,
        "model_type": selected,
        "preprocessor": preprocessor,
        "model": model,
        "model_format": "xgboost-ubj" if selected == "xgboost" else "pickle",
        "calibrator": chosen["calibrator"],
        "best_iteration": int(xgb.best_iteration) if selected == "xgboost" else None,
        "feature_spec": {
            "numeric": NUMERIC_FEATURES,
            "categorical": CATEGORICAL_FEATURES,
            "categories": categories,
            "training_ranges": training_ranges,
        },
        "transformed_features": transformed_features,
        "decision_threshold": chosen["threshold"],
        "library_versions": model_card["library_versions"],
    }
    joblib.dump(artifact, ARTIFACT_DIR / "credit_risk_model.joblib", compress=3)
    (ARTIFACT_DIR / "model_card.json").write_text(json.dumps(model_card, indent=2) + "\n")
    write_report(model_card, ARTIFACT_DIR / "evaluation_report.md")
    print(f"\nSaved {ARTIFACT_DIR / 'credit_risk_model.joblib'}")
    print(f"Saved {ARTIFACT_DIR / 'model_card.json'}")
    print(f"Saved {ARTIFACT_DIR / 'evaluation_report.md'}")
    return 0


def write_report(card: dict, path: Path) -> None:
    lines = [
        "# Setora credit-risk model: evaluation report",
        "",
        f"Generated by `ml/train.py` on {card['trained_at']}. Model version `{card['model_version']}`.",
        "",
        "## Dataset",
        "",
        f"- Source: {card['dataset']['name']}",
        f"- Rows: {card['dataset']['rows']:,}; columns: {len(card['dataset']['columns'])}",
        f"- Target `bad_loan` rate: {card['dataset']['target_rate']:.2%} "
        f"({card['dataset']['target_counts'].get('1', 0):,} bad, {card['dataset']['target_counts'].get('0', 0):,} good)",
        f"- Missing values: {card['dataset']['missing_values']}",
        f"- Split: {card['split']['strategy']}; train {card['split']['train']:,}, "
        f"validation {card['split']['validation']:,}, test {card['split']['test']:,}",
        "",
        "## Test-set results",
        "",
        "| Model | ROC-AUC | PR-AUC | Brier | Threshold | Precision | Recall | F1 | Accuracy |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for name, res in card["results"].items():
        t = res["test"]
        mark = " (selected)" if name == card["model_type"] else ""
        lines.append(
            f"| {name}{mark} | {t['roc_auc']} | {t['pr_auc']} | {t['brier']} | {t['threshold']} | "
            f"{t['precision']} | {t['recall']} | {t['f1']} | {t['accuracy']} |"
        )
    lines += [
        "",
        "Accuracy is listed for completeness only. With roughly one bad loan in five, "
        "a model that predicts \"good\" for everyone would already score about 82% accuracy, "
        "so ROC-AUC, PR-AUC, recall and calibration are the numbers to read.",
        "",
    ]
    for name, res in card["results"].items():
        cm = res["test"]["confusion_matrix"]
        lines += [
            f"### Confusion matrix: {name} (test, threshold {res['test']['threshold']})",
            "",
            "| | Predicted good | Predicted bad |",
            "|---|---|---|",
            f"| Actually good | {cm['tn']:,} | {cm['fp']:,} |",
            f"| Actually bad | {cm['fn']:,} | {cm['tp']:,} |",
            "",
        ]
    selected = card["results"][card["model_type"]]["test"]
    lines += [
        f"## Calibration of the selected model ({card['model_type']}, test)",
        "",
        "Borrowers are sorted by predicted probability and cut into ten equal groups. "
        "A well-calibrated model has the two right-hand columns close to each other.",
        "",
        "| Group | Loans | Mean predicted PD | Observed bad rate |",
        "|---|---|---|---|",
    ]
    for row in selected["calibration"]:
        lines.append(
            f"| {row['bin']} | {row['count']:,} | {row['mean_predicted']:.2%} | {row['observed_rate']:.2%} |"
        )
    lines += [
        "",
        "## What drives the model",
        "",
        f"Method: {card['global_influence']['method']}. This describes what the model relies on; "
        "it is not evidence that a factor causes default.",
        "",
        "| Feature | Share of total influence |",
        "|---|---|",
    ]
    for row in card["global_influence"]["features"]:
        lines.append(f"| {row['feature']} | {row['share']:.1%} |")
    lines += ["", "## Limitations", ""] + [f"- {item}" for item in card["limitations"]] + [""]
    path.write_text("\n".join(lines))


if __name__ == "__main__":
    sys.exit(main())
