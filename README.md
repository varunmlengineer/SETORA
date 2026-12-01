# Setora

**Hybrid Algorithmic P2P Credit & Liquidity Engine.** An academic peer-to-peer lending prototype. A borrower
applies for a loan, a trained model estimates the probability of default, a pricing rule turns that into an
indicative interest rate, a matching engine spreads the loan across investors' capital, and a hash of each key
event is anchored on a local blockchain so it can be checked later.

> **Everything is simulated.** No real money moves, nothing is lent or invested, and there is no payment
> gateway or KYC. Risk estimates are not guarantees of repayment. Setora makes no claim of regulatory approval
> and is not a production credit-scoring system.

| Part | What it does | Where |
|---|---|---|
| Credit-risk model | XGBoost trained on 163,987 historical loans, with a logistic-regression baseline | `ml/` (see [`ml/README.md`](ml/README.md)) |
| API | Auth, applications, assessment, pricing, matching, repayments, audit trail | `backend/` (FastAPI) |
| Audit contract | `LoanAuditRegistry.sol`: stores event hashes only | `blockchain/` (Hardhat) |
| Web app | Public site, borrower area, investor area | `frontend/` (Next.js) |

## Architecture

```mermaid
flowchart LR
  B[Browser] -->|pages and /api/*| N[Next.js :3000]
  N -->|/api/* rewrite| A[FastAPI :8000]
  A --> P[(PostgreSQL)]
  A --> M[Risk model<br/>ml/artifacts]
  A -->|audit worker| H[Hardhat node :8545<br/>LoanAuditRegistry]
```

- **One FastAPI application**, split into routers: auth, borrower, investor, matching, audit, meta.
- **PostgreSQL is the source of truth.** The chain only holds SHA-256 hashes of selected events.
- **The browser only talks to its own origin.** Next.js forwards `/api/*` to FastAPI, so the session lives in
  an HttpOnly, SameSite=Lax cookie that page scripts can never read.
- **No extra infrastructure**: no message broker, cache or microservices. The audit worker is a background
  task inside the API process.

## Requirements

- **Python 3.12 or 3.13** (tested on both)
- **Node.js 22**
- **PostgreSQL 16**: either Docker (the included `docker-compose.yml`) or a local install
- Optional: `make` (every command below is also given without it)

## Setup (once)

```bash
# 1. Configuration: writes .env with a random JWT secret and a random demo password
python scripts/setup_env.py

# 2. Database: PostgreSQL 16 in Docker, with the setora and setora_test databases
docker compose up -d --wait
#   ...or with a local PostgreSQL instead:
#   psql -U postgres -c "CREATE ROLE setora LOGIN PASSWORD 'setora'"
#   psql -U postgres -c "CREATE DATABASE setora OWNER setora"
#   psql -U postgres -c "CREATE DATABASE setora_test OWNER setora"

# 3. Python environment
python -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r backend/requirements.txt

# 4. Node dependencies
cd blockchain && npm ci && cd ..
cd frontend && npm ci && cd ..
```

With `make`: `make setup` does all four steps.

The database URLs in `.env` use `127.0.0.1`, not `localhost`. On machines where `localhost` resolves to IPv6
first, a connection to the Docker port (bound to IPv4 only) can stall for a long time before falling back.

## Running

Start the pieces in this order, each in its own terminal.

| Terminal | Command | With make |
|---|---|---|
| A: chain | `cd blockchain && npx hardhat node` | `make chain` |
| B: deploy, once per chain start | `cd blockchain && npm run deploy` | `make deploy` |
| B: database and demo data | `cd backend && alembic upgrade head && python -m scripts.seed` | `make seed` |
| B: API | `cd backend && uvicorn app.main:app --host 127.0.0.1 --port 8000` | `make api` |
| C: web | `cd frontend && npm run dev` | `make web` |

Then open **http://localhost:3000**. The API documentation is at http://127.0.0.1:8000/api/docs, and
http://127.0.0.1:8000/api/health shows whether the database, model, chain and audit worker are all up.

- **Start the API after deploying the contract**: the chain client is created at startup.
- **The Hardhat node starts empty every time.** After restarting it, run `npm run deploy` again, restart the
  API, and reseed with `python -m scripts.seed --reset` (`make reseed`) so the audit records match the new chain.
- **Without a chain** the app still works, and audit events simply stay `PENDING`. Nothing is shown as
  confirmed without a real transaction receipt.
- Don't run `npm run build` while `npm run dev` is running: both use `frontend/.next`, and the dev server
  breaks until it is restarted.

## Demo accounts

Created by the seed script. Every account uses the password in `.env` as `SEED_DEMO_PASSWORD`.

| Email | Role | Starting position |
|---|---|---|
| demo.borrower@setora.example | Borrower (Asha Raman) | A fully funded loan with two repayments, and an open loan |
| vikram.borrower@setora.example | Borrower | A partially funded grade E loan, and one not eligible by estimated risk |
| neha.borrower@setora.example | Borrower | One assessed but not yet listed, one not eligible by loan-to-income |
| demo.investor@setora.example | Investor (Meera Iyer) | ₹2,00,000 in total, up to grade D, ₹60,000 per loan |
| rohan.investor@setora.example | Investor | ₹1,20,000 in total, up to grade C, ₹50,000 per loan |
| kavya.investor@setora.example | Investor | ₹75,000 in total (all allocated), up to grade E, ₹40,000 per loan |

All three investors have automatic allocation switched on.

## Demo script (about 10 minutes)

Start from freshly seeded data (`python -m scripts.seed --reset`).

**Public site.** Open http://localhost:3000. Show the hero and the three pillars, then **How It Works**, whose
policy tables and model results are read live from the API.

**Borrower: Asha** (`demo.borrower@setora.example`)

1. **Dashboard**, then **Applications**. Open the **₹80,000 medical** loan, which is open for matching.
2. **Risk assessment**: grade C, a 15.7% estimated probability of default, and the indicative rate of 16.86%
   built as 9.00% base plus a 7.86% risk premium. "What moved this estimate" shows the model's own TreeSHAP
   contributions for this application.
3. **Run matching engine.** Meera has the most available capital, so she gives her ₹60,000 per-loan cap first;
   Rohan gives the remaining ₹20,000. The loan becomes fully funded, and the diagram shows each slice.
4. A **Funding completed** record appears in the loan's audit trail as Pending. The audit worker anchors it
   within a few seconds: reload the page and it shows Confirmed, with a block number and transaction hash.
5. Open the **₹1,50,000 home improvement** loan (fully funded). Under **Repayments**, use one instalment and
   record it. The balance chart and the history table update.
6. **Audit trail**, then **Inspect** any record, then **Verify this record**. The record is rebuilt from the
   database, hashed, and compared with the hash stored in the contract. Point out the note: a match proves the
   record is unchanged, not that the original claim was true.

**Borrower: Neha** (`neha.borrower@setora.example`). One application lists its eligibility reasons
(loan-to-income too high). The other is assessed but not listed: **List for matching** is the moment the
borrower accepts the indicative terms.

**Investor: Meera** (`demo.investor@setora.example`)

1. **Dashboard**: available versus allocated capital, allocations by grade, and her limits.
2. **Marketplace**: each open loan with its grade, rate and funding, plus Meera's own position in words. Switch
   to **Within my limits**. Open Vikram's **grade E** loan: "Grade E is riskier than your limit of D".
3. Open Neha's **₹60,000** loan, the one listed a moment ago and now within Meera's limits. **Join this loan**
   puts her ahead of automatic investors in the next run, and **Withdraw request to join** undoes it. The rule
   itself is listed at the bottom of the marketplace under "How the matching engine decides".
4. **Run matching for all open loans** reports what each loan received.
5. **Allocations** (holdings with a total), **History** (every allocation, newest first) and **Audit trail**
   (records for loans she holds a share of), then **Verify** one record.

**Access control.** While logged in as an investor, open `/borrower/dashboard`: you are sent to the investor
dashboard. Log out, then press Back: the protected page is not shown again.

## Tests

```bash
cd backend && python -m pytest          # 148 tests; the 2 marked `chain` skip unless the Hardhat node is running with the contract deployed
cd blockchain && npx hardhat test       # 22 contract tests
cd frontend && npm run typecheck && npm test    # TypeScript check and 25 unit tests
```

`make test` runs all three. The backend tests use the `setora_test` database and rebuild its schema from the
Alembic migrations, so the migrations are tested too. They run against real PostgreSQL because row locks and
constraints are part of what is being tested.

## How it works

### Risk grade and indicative rate

The model only estimates the probability of default (PD). Grades and rates are separate rules, defined once in
`backend/app/risk_policy.py` and served to the frontend by `GET /api/meta/policy`.

| Grade | A | B | C | D | E | F |
|---|---|---|---|---|---|---|
| Estimated PD | under 8% | 8% to under 12% | 12% to under 17% | 17% to under 24% | 24% to under 33% | 33% and above |

- **Indicative rate = base rate + risk premium**, where the base rate is 9.00% a year and the risk premium is
  PD × an assumed loss severity of 50%. The rate is capped at 30.00%.
- Interest is simple interest. Money is stored and calculated in whole paise (integers) throughout.
- **Loan limits**: ₹10,000 to ₹10,00,000 over 36 or 60 months, the only terms in the training data.
- **Eligibility**, checked before the model runs: existing debt repayments below 40% of income, loan amount at
  most 50% of yearly income, and at least one credit account. After assessment, a loan can only be listed if
  its estimated PD is below 40%.
- **No made-up numbers**: if the model cannot be loaded or returns something invalid, the application stays
  `SUBMITTED` with a clear message and can be re-assessed. No default probability or rate is ever substituted.

### The model

XGBoost, selected over a logistic-regression baseline on validation ROC-AUC. Results on the held-out test
split (24,598 loans):

| Model | ROC-AUC | PR-AUC | Brier | Precision | Recall | F1 |
|---|---|---|---|---|---|---|
| Logistic regression (baseline) | 0.6738 | 0.3172 | 0.1404 | 0.2734 | 0.6123 | 0.3780 |
| **XGBoost (in use)** | **0.6801** | **0.3246** | **0.1397** | **0.2797** | **0.6094** | **0.3834** |

This is a modest signal, and the app says so. The probabilities are well calibrated: across ten groups of test
loans, the mean predicted PD and the observed default rate stay close. Dataset, features, training choices and
limitations are in [`ml/README.md`](ml/README.md); the generated report is `ml/artifacts/evaluation_report.md`.

### Loan lifecycle

`SUBMITTED` → `ASSESSED` → (borrower lists it) `AVAILABLE_FOR_MATCHING` → `PARTIALLY_FUNDED` → `FULLY_FUNDED`,
plus `INELIGIBLE` and `CANCELLED`. A loan only becomes fully funded once the full amount is committed in the
same database transaction. Repayments can be recorded once a loan is fully funded, and never exceed the
outstanding balance.

### Matching rule

Deterministic and greedy. It does not optimise returns and makes no claim to find the best allocation.

1. A loan can be matched while it is open for matching or partially funded.
2. An investor is eligible when they have available capital, the loan's grade is within their maximum accepted
   grade, they are below their per-loan cap for this loan, and they either have automatic allocation switched
   on or asked to join this loan.
3. **Order**: investors who asked to join this loan go first, earliest request first. Automatic investors
   follow, largest available capital first. Ties go to the older investor profile, then the profile id.
4. Each investor in that order contributes the smallest of: what the loan still needs, their available
   capital, and what is left of their per-loan cap.
5. The engine stops when the loan is fully funded or the list ends.

Loan and investor rows are locked with `SELECT ... FOR UPDATE` while a loan is matched, so two concurrent runs
cannot over-fund a loan or spend the same capital twice. `backend/tests/test_matching_api.py` includes a
concurrency test that fails without the locks. The engine can be run by the borrower who owns the loan, or by
any investor with a completed profile.

### Audit trail

Three event types are anchored: `LoanCreated`, `FundingCompleted` and `RepaymentRecorded`.

1. The business change and its audit record are written in **one database transaction** (an outbox).
2. A background worker inside the API takes pending records, computes the SHA-256 of the record's canonical
   JSON, and calls `LoanAuditRegistry` on the local Hardhat chain.
3. A record becomes `CONFIRMED` only after the transaction receipt has been read back and contains the
   expected event. Statuses: `PENDING`, `SUBMITTED`, `CONFIRMED`, `FAILED`, with retries in between.
4. **Verification** rebuilds the record from the database, hashes it again, and compares it with the hash read
   from the contract.

The contract stores no names, amounts or documents: only event ids, hashed loan references and record hashes.
It has owner-controlled writer authorisation, rejects zero values, and refuses an event id that was already
used by any event type. A successful verification shows that a record is unchanged since it was anchored. It
does not prove that the original claim or payment was truthful.

### Authentication and access control

- Passwords are hashed with **Argon2id**, and need 8 or more characters with a letter and a number.
- A **JWT** in an HttpOnly, SameSite=Lax cookie named `setora_session`. Logging out puts the token's id on a
  denylist, so the token is refused even before it expires.
- The **role is always read from the database**, never from the request, so a borrower cannot become an
  investor by editing a request.
- **The API enforces every rule.** A borrower cannot read another borrower's records and an investor cannot
  read another investor's (they get `404`, which does not reveal whether the record exists). An investor sees
  a loan's audit trail only once they hold a share of it.
- The Next.js middleware checks the session against `GET /api/auth/me` before sending a protected page.
  Logged-out visitors go to `/login`, users in the wrong area go to their own dashboard, and protected pages
  are sent with `Cache-Control: no-store` so the Back button cannot show them after logout.

All API errors have the same shape: `{ "error": { "code", "message", "details" } }`.

## API summary

All amounts are in paise. The full, interactive reference is at `/api/docs`.

| Method | Path | Who | Purpose |
|---|---|---|---|
| GET | `/api/health` | anyone | Database, model, chain and worker status |
| GET | `/api/meta/policy` | anyone | Grades, pricing, eligibility and matching rules |
| GET | `/api/meta/model` | anyone | Model card with test results |
| POST | `/api/auth/register` | anyone | Create a borrower or investor account |
| POST | `/api/auth/login` | anyone | Log in (sets the session cookie) |
| POST | `/api/auth/logout` | user | Log out and revoke the session |
| GET | `/api/auth/me` | user | The logged-in user |
| GET, PUT | `/api/borrower/profile` | borrower | Own financial profile |
| GET, POST | `/api/borrower/applications` | borrower | List own applications, or apply (assessed straight away) |
| GET | `/api/borrower/applications/{id}` | borrower | One own application with assessment and allocations |
| GET | `/api/borrower/applications/{id}/risk-assessment` | borrower | The assessment alone |
| POST | `/api/borrower/applications/{id}/assess` | borrower | Retry an assessment that could not run |
| POST | `/api/borrower/applications/{id}/list` | borrower | Accept the terms and list the loan |
| POST | `/api/borrower/applications/{id}/cancel` | borrower | Cancel an unfunded application |
| GET, POST | `/api/borrower/applications/{id}/repayments` | borrower | Repayment history, or record a simulated repayment |
| GET | `/api/borrower/repayments` | borrower | Repayments across all own loans |
| GET, PUT | `/api/investor/profile` | investor | Simulated capital and limits |
| PATCH | `/api/investor/capital` | investor | Change available capital only |
| GET | `/api/investor/marketplace` | investor | Open loans with the investor's own position |
| GET | `/api/investor/marketplace/{id}` | investor | Loan detail, anonymous borrower snapshot, allocations |
| POST, DELETE | `/api/investor/marketplace/{id}/interest` | investor | Ask to join a loan, or withdraw the request |
| GET | `/api/investor/allocations` | investor | Holdings per loan, with a total |
| GET | `/api/investor/history` | investor | Every allocation event, newest first |
| POST | `/api/matching/loans/{id}/run` | owning borrower, investor | Run the engine for one loan |
| POST | `/api/matching/run` | investor | Run the engine for every open loan |
| GET | `/api/matching/loans/{id}` | owning borrower, investor | Funding progress and breakdown |
| GET | `/api/audit/events` | user | Audit records for the user's own loans |
| GET | `/api/audit/loans/{id}` | user | Audit history of one loan |
| GET | `/api/audit/events/{id}` | user | One audit record, including what was hashed |
| POST | `/api/audit/events/{id}/verify` | user | Recompute the hash and compare it with the chain |

## Limitations

- **Simulation only**: no real money, lending, investment, payments or settlement.
- **The model** was trained on historical US consumer loans. Applying it to Indian borrowers is a
  demonstration, not a validated credit score. Only approved loans are in its training data (selection bias),
  its ROC-AUC of 0.68 is modest, and its inputs here are self-declared and unverified.
- **The matching rule** is a simple greedy rule. It does not optimise anything.
- **The audit chain** is a local Hardhat node that resets when restarted. Verification proves a record has not
  changed, not that it was true.
- **No administration panel, password recovery or email.** Demo data comes from the seed script.
- **Single process**: the audit worker runs inside the API. That is fine for a prototype, but a real
  deployment would need more thought.

## Troubleshooting

| Symptom | Fix |
|---|---|
| `/api/health` shows `"risk_model": false` | Check the API log. If `joblib` cannot load the artefact under your library versions, use the pinned `backend/requirements.txt`, or retrain with `python ml/train.py`. |
| Audit records stay `PENDING` | Is the Hardhat node running, and was `npm run deploy` run before the API started? Check `"audit_chain"` in `/api/health`. |
| Verification says the chain could not be reached, or records fail after a chain restart | The node was restarted and is empty. Deploy again, restart the API, then `python -m scripts.seed --reset`. |
| The API or tests hang when connecting to the database | Use `127.0.0.1` rather than `localhost` in `DATABASE_URL` and `TEST_DATABASE_URL`. |
| Every page returns 500 in dev mode | A production build overwrote `frontend/.next`. Stop `npm run dev`, delete `frontend/.next`, and start it again. |

## Project layout

```
ml/          features.py, download_data.py, train.py, data/raw/loan.csv, artifacts/ (model, card, report)
backend/     app/ (config, models, schemas, security, risk_policy, routers/, services/),
             alembic/ (migration), scripts/seed.py, tests/
blockchain/  contracts/LoanAuditRegistry.sol, test/, scripts/deploy.js
frontend/    Next.js App Router: src/app (pages), src/components, src/lib, src/middleware.ts
scripts/     setup_env.py, db/init-test-db.sql
docs/spec/   the original brief and visual references
design/      early design-canvas screens (reference only)
```
