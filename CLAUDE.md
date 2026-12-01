# Setora: handoff notes

Setora is an academic prototype: "Hybrid Algorithmic P2P Credit & Liquidity Engine". A borrower applies for a
simulated loan, a trained model estimates the probability of default, a pricing rule turns that into an
indicative rate, a matching engine allocates simulated investor capital, and a hash of each key event is
anchored on a local Hardhat chain.

The full brief is in `docs/spec/`. Read both files before changing behaviour:

- `docs/spec/01-master-project-prompt.txt`: scope, stack, modules, tests, limits
- `docs/spec/02-brand-landing-auth-spec.txt`: brand, exact landing copy, auth and routing rules
- `docs/spec/reference-*.jpg`: the visual references (neo-retro-futurist landing, lime/black brand board, logo)

## Rules from the brief that must keep holding

- Simulation only. No real money, no payment gateways, no KYC.
- Never claim RBI approval, regulatory compliance or production-grade credit scoring.
- No plaintext passwords. No secrets in source code (they live in `.env`).
- No PII, financial documents or full loan records on-chain. Only hashes.
- Never silently substitute a default probability or interest rate when the model is unavailable.
- A borrower cannot read another borrower's records; an investor cannot read another investor's. Enforced in
  the API, not just in the frontend.
- No fake Google login button. No microservices, Kafka, Kubernetes or Redis.
- Do not invent dataset statistics or model results. Numbers in the UI and docs come from `ml/artifacts/`.

## Where things stand

Every part of the brief is built and has been run end to end (Windows 11, Python 3.12, Node 22, PostgreSQL 16
in Docker).

| Part | State |
|---|---|
| `ml/` model training | Done. Model, model card and evaluation report are in `ml/artifacts/`. |
| `backend/` FastAPI | Done. 148 tests pass (146 without a chain, plus 2 against a live Hardhat node). |
| `blockchain/` contract | Done. 22 Hardhat tests pass. |
| `frontend/` | Done: public pages, auth, borrower area, investor area (all routes the navigation links to). `npm run build` passes. |
| Frontend unit tests | 25 vitest tests: `src/lib/money.test.ts`, `src/components/forms/FinancialFields.test.ts`. |
| Browser walkthrough | Done in Edge at 1440 px and 390 px: both journeys, route protection, on-chain verification. |
| Docs and packaging | Root `README.md` (setup, run order, demo script, API summary), `ml/README.md`, `docker-compose.yml`, `Makefile`. |

Possible next steps, none required by the brief: a frontend component test for the marketplace filter, and
a production-build (`npm run build && npm start`) run of the walkthrough.

## Running it

Built and tested with Python 3.12 and 3.13, Node 22 and PostgreSQL 16. `README.md` has the same steps for
humans, and the `Makefile` wraps each one (`make help`).

```bash
# 1. Database (once): Docker, or a local PostgreSQL
docker compose up -d --wait          # creates setora and setora_test
# or: psql -U postgres -c "CREATE ROLE setora LOGIN PASSWORD 'setora'"
#     psql -U postgres -c "CREATE DATABASE setora OWNER setora"
#     psql -U postgres -c "CREATE DATABASE setora_test OWNER setora"

# 2. Python environment and configuration (once)
python -m venv .venv && source .venv/bin/activate
pip install -r backend/requirements.txt
python scripts/setup_env.py          # writes .env with a random JWT secret and demo password

# 3. Audit chain (terminal A, then terminal B)
cd blockchain && npm install
npx hardhat node                     # terminal A, leave running on :8545
npm run deploy                       # terminal B, writes blockchain/deployments/localhost.json

# 4. API (terminal B). Start it after the deploy: the chain client is created at startup.
cd backend
alembic upgrade head
python -m scripts.seed               # demo data; add --reset to wipe and reseed
uvicorn app.main:app --host 127.0.0.1 --port 8000     # API docs at /api/docs

# 5. Frontend (terminal C)
cd frontend && npm install
npm run dev                          # http://localhost:3000
```

If the Hardhat node is restarted it starts from an empty chain: run `npm run deploy` again, restart the API,
and reseed with `python -m scripts.seed --reset` so the audit records match the new chain.

Without a chain the app still works: audit events simply stay `PENDING`. Nothing is marked confirmed without a
real receipt.

The trained model is included, so there is no need to retrain. To reproduce it: `python ml/train.py`
(the dataset is in `ml/data/raw/loan.csv`; `python ml/download_data.py` fetches it again and checks its SHA-256).
If `joblib` cannot load the artefact under a different Python or library version, retrain.

Database URLs use `127.0.0.1`, never `localhost`: where `localhost` resolves to IPv6 first, connections to the
Docker port (bound to IPv4 only) stall for minutes. Do not run `npm run build` while `npm run dev` is running;
both write `frontend/.next` and the dev server then returns 500 until restarted on a clean `.next`.

### Tests

```bash
cd backend && TEST_DATABASE_URL=postgresql+psycopg://setora:setora@127.0.0.1:5432/setora_test python -m pytest
cd blockchain && npx hardhat test
cd frontend && npm run typecheck && npm test      # 25 vitest unit tests
```

The two tests marked `chain` in `backend/tests/test_chain_live.py` skip themselves unless the Hardhat node is
running with the contract deployed.

### Demo accounts (created by the seed script)

Every account uses the password in `.env` as `SEED_DEMO_PASSWORD`.

| Email | Role | Notes |
|---|---|---|
| demo.borrower@setora.example | Borrower (Asha Raman) | One fully funded loan with repayments, one open loan |
| vikram.borrower@setora.example | Borrower | One partially funded loan, one not eligible by estimated risk |
| neha.borrower@setora.example | Borrower | One assessed but unlisted, one not eligible by loan-to-income |
| demo.investor@setora.example | Investor (Meera Iyer) | Starts with Rs 2,00,000; up to grade D; Rs 60,000 per loan |
| rohan.investor@setora.example | Investor | Starts with Rs 1,20,000; up to grade C; Rs 50,000 per loan |
| kavya.investor@setora.example | Investor | Starts with Rs 75,000; up to grade E; Rs 40,000 per loan |

## Layout

```
ml/          features.py, download_data.py, train.py, data/raw/loan.csv, artifacts/
backend/     app/ (config, models, schemas, serializers, security, risk_policy, routers/, services/)
             alembic/ (one migration), scripts/seed.py, tests/
blockchain/  contracts/LoanAuditRegistry.sol, test/, scripts/deploy.js, hardhat.config.js
frontend/    Next.js App Router: src/app, src/components, src/lib, src/middleware.ts
scripts/     setup_env.py, db/init-test-db.sql (creates setora_test in the Docker container)
docs/spec/   the original brief and reference images
design/      the earlier design-canvas screens (reference only; the app is the source of truth)
```

## Decisions already made (keep them consistent)

**Policy lives in one file**, `backend/app/risk_policy.py`, and the frontend reads it from
`GET /api/meta/policy` instead of repeating numbers.

- Grades by probability of default: A under 8%, B under 12%, C under 17%, D under 24%, E under 33%, F above.
- Indicative rate = 9% base + probability of default x 50% assumed loss severity, capped at 30%.
- Loans of Rs 10,000 to Rs 10,00,000 over 36 or 60 months (the only terms in the training data).
- Eligibility: debt-to-income under 40%, loan-to-income at most 0.50, at least one credit account, and an
  estimated probability of default under 40% to be listed.

**Model**: XGBoost against a logistic-regression baseline on H2O's `loan.csv` (a LendingClub extract, 163,987
rows, 18.3% bad loans). Stratified 70/15/15 split because the data has no dates. Test ROC-AUC 0.680 versus
0.674 for the baseline. The explanation shown to users is the model's own TreeSHAP contributions. Full numbers:
`ml/artifacts/evaluation_report.md`.

**The XGBoost booster is stored in XGBoost's own format** (`save_raw("ubj")` bytes in the artefact's `model`
key, `model_format: "xgboost-ubj"`), never pickled. A pickled booster carries the C++ random-generator state as
text, and the Windows (MSVC) and Linux/macOS builds write it differently, so a pickle made on one cannot be
loaded on the other ("input stream corrupted"). The original Linux-made artefact was converted on Linux with
`save_raw`; its predictions on 2,000 real rows match the original within float32 rounding (max 6e-8), and its
TreeSHAP values are identical. `RiskModel` still accepts an old pickled `XGBClassifier`.

**Money** is whole paise everywhere (integers), simple interest, integer rounding.

**Loan lifecycle**: SUBMITTED, ASSESSED, then the borrower lists it: AVAILABLE_FOR_MATCHING, PARTIALLY_FUNDED,
FULLY_FUNDED. Also INELIGIBLE and CANCELLED. If the model is unavailable the loan stays SUBMITTED and can be
re-assessed; no probability is made up.

**Matching rule**: an investor is eligible when they have capital, the loan's grade is within their limit,
they have room under their per-loan cap, and they either have automatic allocation on or asked to join the
loan. Investors who asked to join go first (earliest request first), then automatic investors by available
capital, largest first. Greedy and fractional. Loan and investor rows are locked with `SELECT ... FOR UPDATE`;
`tests/test_matching_api.py` has a concurrency test that fails without the locks.

**Audit trail**: the business change and its audit event are written in one database transaction (an outbox).
A background worker inside the API submits the SHA-256 of the canonical JSON record to `LoanAuditRegistry`
and records the receipt. Statuses: PENDING, SUBMITTED, CONFIRMED, FAILED. Verification recomputes the hash and
compares it with the on-chain one. It proves the record is unchanged, not that the original claim was true.

**Auth**: Argon2id password hashes; a JWT in an HttpOnly, SameSite=Lax cookie named `setora_session`; logout
adds the token id to a denylist; the role is always read from the database. The Next.js middleware checks the
session by calling `GET /api/auth/me`, and the API enforces the same rules on every request.

**API errors** have one shape: `{ "error": { "code", "message", "details" } }`.

## Frontend conventions

- Next.js 15 App Router, React 19, TypeScript, Tailwind 3, Recharts 3. `/api/*` is rewritten to FastAPI
  (`next.config.mjs`), so the browser only ever talks to its own origin and the session cookie just works.
- Data loading in client components: `useApi<T>(path | null)` from `src/lib/useApi.ts`; mutations with
  `api<T>(path, { method, body })` from `src/lib/api.ts`, which throws `ApiError` (`.status`, `.code`,
  `.message`, `.fields` for 422 responses). Types for every response are in `src/lib/types.ts`.
- Formatting: `formatINR`, `compactINR`, `parseRupees`, `rupeesInput`, `formatPct`, `formatRate` in
  `src/lib/money.ts`; dates, labels and `shortHash` in `src/lib/format.ts`.
- Building blocks: `src/components/ui/index.tsx` (`Button`, `ButtonLink`, `Notice`, `PageHeader`, `Section`,
  `Stat`, `StatRow`, `EmptyState`, `Loading`, `Meter`, `Facts`), `ui/badges.tsx`, `ui/fields.tsx`,
  `charts.tsx`, `loans/*` (`RiskPanel`, `FundingPanel`, `LoanLifecycle`, `RepaymentPanel`, `LoanRows`),
  `audit/*`, `app/AppShell.tsx`, `app/InvestorGate.tsx`. The borrower pages show how they fit together.
- Look: near-black `ink #070807` surfaces with lime `#D7FF78` as the one loud colour, mint `#56D6B0` as the
  second data colour, ivory `#F4F2EA` text. Archivo (wide, weight 600) for display, IBM Plex Mono for
  references and hashes, both self-hosted. Hairline dividers rather than cards; the asymmetric
  `rounded-cut` corner is the signature shape. Tokens are in `tailwind.config.ts` and `src/app/globals.css`.
- Copy is plain and sentence case. Status is never shown by colour alone. Charts keep a table beside them.
  Confirmations are inline, never `window.confirm`.
- Wide tables go in `<div className="relative overflow-x-auto">`. The `relative` matters: without it, the
  absolutely positioned `sr-only` labels inside (grade badges, header cells) escape the scroll box and make
  the whole page scroll sideways on phones.
- Matching results are shown with `MatchingResultNotice` / `MatchingBatchNotice` (`components/loans/MatchingNotice.tsx`).
