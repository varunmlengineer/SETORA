# Setora credit-risk model

The model estimates the **probability of default (PD)** for a loan application. It does nothing else:
the risk grade and the indicative interest rate are worked out from that probability by separate,
rule-based code in `backend/app/risk_policy.py`.

Every number in this file comes from `artifacts/evaluation_report.md` and `artifacts/model_card.json`,
which `train.py` writes. Nothing is typed in by hand.

| File | What it is |
|---|---|
| `download_data.py` | Fetches the dataset and checks its SHA-256 |
| `features.py` | Which columns the model sees and how they are built |
| `train.py` | Split, preprocessing, both models, calibration, evaluation, artefacts |
| `data/raw/loan.csv` | The dataset (included, so a fresh clone can train without a download) |
| `artifacts/credit_risk_model.joblib` | Fitted preprocessing, model, calibrator and input spec in one file |
| `artifacts/model_card.json` | Machine-readable results, read by the API (`GET /api/meta/model`) |
| `artifacts/evaluation_report.md` | The same results as a readable report |

## Dataset

H2O.ai's `loan.csv` (from [github.com/h2oai/app-consumer-loan](https://github.com/h2oai/app-consumer-loan)),
a cleaned extract of LendingClub's public loan statistics.

- 163,987 rows, 15 columns.
- Target `bad_loan`: 18.30% bad (30,016 bad, 133,971 good).
- SHA-256 `ba16b5e37be7aff0063fa68e606a9ae27d12a7be2b6b0171b6bb37a5bece0260`. The model version string ends
  with the first six characters (`ba16b5`), so a model can always be traced to the exact data it saw.

Missing values in the raw file: `emp_length` 5,804, `revol_util` 193, `delinq_2yrs`, `total_acc` and
`longest_credit_length` 29 each, `annual_inc` 4.

## Features

Ten inputs, defined in `features.py`:

| Model column | Built from | Setora form field |
|---|---|---|
| `loan_to_income` | `loan_amnt / annual_inc` | Amount requested / annual income |
| `dti` | as given (monthly debt / monthly income, %) | Existing monthly debt repayments x 12 / annual income |
| `term_months` | `term` | Duration (36 or 60 months) |
| `emp_length_years` | `emp_length` (0 to 10, 10 = ten or more) | Years in current work, capped at 10; empty if not working |
| `delinq_2yrs` | as given | Late payments in the past two years |
| `revol_util` | as given (%) | Credit card limit in use (%) |
| `total_acc` | as given | Credit accounts ever held |
| `longest_credit_length` | as given (years) | Years since first credit account |
| `home_ownership` | MORTGAGE, OWN, RENT, OTHER (NONE and ANY folded into OTHER) | Housing situation |
| `purpose` | as given | Loan purpose |

The mapping from the form to these columns is `model_inputs_for` in `backend/app/services/assessment.py`.

### Why these and not others

- **Money only enters as ratios.** The data is in US dollars and Setora works in rupees. Ratios have no unit,
  so no exchange rate is baked into the model. `loan_amnt` and `annual_inc` are used only through
  `loan_to_income`.
- **`int_rate` is dropped.** It is the original lender's own price for the loan, which is the output of
  someone else's risk model. Setora derives its rate from the predicted probability, so feeding the old rate
  in would be circular.
- **`addr_state` and `verification_status` are dropped.** A US state has no meaning for a Setora borrower,
  and verification status is the original lender's internal process flag.

### Inputs outside the training range

The artefact stores the range of every numeric feature in the training split. When an application falls
outside it, the backend clips the value to the nearest edge and records which features were clipped. The
assessment page lists them ("Inputs limited to the model's training range"). A categorical value the model
has never seen is refused with an error; no probability is made up.

## Training

`python ml/train.py` runs these steps:

1. **Split.** Stratified 70 / 15 / 15 into train (114,788), validation (24,597) and test (24,598). The data
   has no issue date, so a temporal split is not possible.
2. **Preprocessing,** fitted on the training split only. Numeric columns: median imputation with an extra
   "was missing" indicator column, then standard scaling. Categorical columns: most-frequent imputation, then
   one-hot encoding.
3. **Class imbalance.** About one loan in five is bad. Logistic regression uses `class_weight="balanced"`;
   XGBoost uses `scale_pos_weight` = negatives / positives in the training split.
4. **Two models.**
   - Baseline: logistic regression (`C=1.0`).
   - XGBoost: depth 4, learning rate 0.03, up to 1,200 trees with early stopping on validation AUC
     (stopped at tree 594), `min_child_weight=10`, row and column subsampling 0.8, `reg_lambda=2.0`.
5. **Calibration.** Class weighting pushes predicted probabilities upwards, so each model's output is
   recalibrated with a logistic fit on its log-odds, using the validation split. After this the predicted
   PD can be read as a probability, which the pricing rule needs.
6. **Threshold.** The yes/no threshold used for precision, recall and the confusion matrix is the one that
   gives the best F1 on validation. Setora itself never uses this threshold: it uses the probability.
7. **Selection.** The model with the higher validation ROC-AUC is kept (XGBoost, 0.6796 against 0.6726).
   The test split is used once, for the numbers below.

## Results on the test split

| Model | ROC-AUC | PR-AUC | Brier | Precision | Recall | F1 |
|---|---|---|---|---|---|---|
| Logistic regression (baseline) | 0.6738 | 0.3172 | 0.1404 | 0.2734 | 0.6123 | 0.378 |
| **XGBoost (selected)** | **0.6801** | **0.3246** | **0.1397** | **0.2797** | **0.6094** | **0.3834** |

Confusion matrix of the selected model at threshold 0.1855:

| | Predicted good | Predicted bad |
|---|---|---|
| Actually good | 13,029 | 7,066 |
| Actually bad | 1,759 | 2,744 |

Accuracy (0.6412) is in the report for completeness only. A model that called every loan good would score
about 82% accuracy on this data, so it says little.

**How to read this.** A ROC-AUC of 0.68 means the model ranks a random bad loan above a random good loan
about 68% of the time. That is a modest signal, and XGBoost is only slightly better than the linear
baseline. Calibration is good: across ten equal
groups of test loans the mean predicted PD and the observed bad rate stay close (5.90% against 6.02% in the
lowest group, 39.82% against 39.67% in the highest). The full table is in `artifacts/evaluation_report.md`.

## Explanations

Each assessment stores the model's own TreeSHAP contributions (XGBoost `pred_contribs`) for that
application, in log-odds, and the borrower and investor pages draw them as a bar chart. Across the test set
the largest average contributions come from term (16.8% of total influence), loan-to-income (15.2%), credit
utilisation (14.7%) and purpose (14.6%).

These values describe what the model relies on. They are not evidence that a factor causes default.

## Reproducing the model

```bash
python ml/download_data.py   # optional: re-fetches loan.csv and checks the SHA-256
python ml/train.py           # rewrites everything in ml/artifacts/
```

The artefact is a joblib file, so it is tied to the library versions it was saved with: scikit-learn 1.9.1,
XGBoost 3.4.1, pandas 3.1.1 and NumPy 2.5.4, all pinned in `backend/requirements.txt`. If `joblib` cannot
load it under other versions, retrain. A retrained model gets a new version string, and every assessment
records the version that produced it.

**The XGBoost model inside it is not pickled.** It is stored with XGBoost's own `save_raw("ubj")` and rebuilt
with `Booster.load_model`. A pickled XGBoost model carries the C++ random-generator state as text, which the
Windows build and the Linux/macOS builds write differently, so a pickle made on one cannot be loaded on the
other (XGBoost reports "input stream corrupted"). The included model was trained on Linux and converted this
way on Linux. Checked on Windows against the original on 2,000 rows of the dataset, its probabilities match
to within float32 rounding (at most 6e-8) and its TreeSHAP values are identical.

**Retraining on a different platform does not give bit-identical numbers.** The logistic-regression baseline
reproduces exactly. XGBoost does not: a retrain on Windows gave a test ROC-AUC of 0.6812 instead of 0.6801, with
early stopping at tree 551 instead of 594. The app reads every number it shows from `model_card.json`, so the
pages stay consistent after a retrain. Only the figures quoted in this file and in the root `README.md` would
need updating.

## Limitations

- The data is historical US consumer lending. Applying it to Indian borrowers is a demonstration, not a
  validated credit score.
- Only loans the original lender approved are in the data, so the model has never seen the applicants who
  were turned away (selection bias).
- Setora's inputs are self-declared and unverified.
- A PD is an estimate for loans like this one, not a statement about a particular person, and not a
  guarantee of repayment or of investment performance.
