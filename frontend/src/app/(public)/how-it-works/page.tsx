import type { Metadata } from "next";
import { CalibrationChart } from "@/components/charts";
import { ButtonLink, Notice } from "@/components/ui";
import { formatINR, formatPct, formatRate } from "@/lib/money";
import type { Metrics, ModelCard, Policy } from "@/lib/types";

export const metadata: Metadata = { title: "How It Works" };
export const dynamic = "force-dynamic"; // the numbers on this page come from the running API

const BACKEND = process.env.BACKEND_URL || "http://127.0.0.1:8000";

async function load<T>(path: string): Promise<T | null> {
  try {
    const response = await fetch(`${BACKEND}${path}`, { cache: "no-store" });
    return response.ok ? ((await response.json()) as T) : null;
  } catch {
    return null;
  }
}

const H2 = "display text-[clamp(26px,3vw,40px)]";
const BODY = "max-w-[62ch] text-[16.5px] leading-[1.65] text-muted";

function Step({ number, name, children }: { number: number; name: string; children: React.ReactNode }) {
  return (
    <section className="relative grid gap-x-[clamp(32px,5vw,80px)] gap-y-6 border-t border-line-strong py-[clamp(40px,5vw,72px)] lg:grid-cols-[260px_1fr]">
      <span aria-hidden="true" className="absolute -top-[7px] left-0 h-[13px] w-[13px] rounded-full bg-lime" />
      <div className="flex flex-col items-start">
        <span className="font-mono text-[12.5px] text-lime">Step 0{number}</span>
        <h2 className={`${H2} mt-2`}>{name}</h2>
      </div>
      <div className="flex min-w-0 flex-col gap-6">{children}</div>
    </section>
  );
}

function MetricsTable({ selected, baseline, selectedName }: { selected: Metrics; baseline: Metrics | null; selectedName: string }) {
  const rows: [string, (m: Metrics) => string, string][] = [
    ["ROC-AUC", (m) => m.roc_auc.toFixed(3), "How well the model ranks risky above safe loans. 0.5 is chance, 1.0 is perfect."],
    ["Precision", (m) => formatPct(m.precision), "Of the loans flagged as likely to default, the share that did."],
    ["Recall", (m) => formatPct(m.recall), "Of the loans that defaulted, the share the model flagged."],
    ["F1-score", (m) => m.f1.toFixed(3), "Balance of precision and recall."],
    ["Brier score", (m) => m.brier.toFixed(4), "Error of the probabilities themselves. Lower is better."],
  ];
  return (
    <div className="relative overflow-x-auto">
      <table className="table min-w-[560px]">
        <thead>
          <tr>
            <th>Measure (held-out test set)</th>
            <th className="text-right">{selectedName}</th>
            {baseline && <th className="text-right">Logistic regression baseline</th>}
            <th>What it means</th>
          </tr>
        </thead>
        <tbody>
          {rows.map(([name, value, meaning]) => (
            <tr key={name}>
              <td className="font-medium">{name}</td>
              <td className="num text-right">{value(selected)}</td>
              {baseline && <td className="num text-right text-muted">{value(baseline)}</td>}
              <td className="text-[14.5px] text-muted">{meaning}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export default async function HowItWorksPage() {
  const [policy, model] = await Promise.all([load<Policy>("/api/meta/policy"), load<ModelCard>("/api/meta/model")]);
  const metrics = model?.test_metrics ?? null;
  const modelName = model?.model_type === "xgboost" ? "XGBoost (in use)" : "Logistic regression (in use)";
  const baseline = model?.model_type === "xgboost" ? model.baseline_test_metrics : null;

  return (
    <div className="gutter pb-[clamp(72px,9vw,128px)] pt-[clamp(56px,7vw,104px)]">
      <div className="wrap">
        <header className="mb-[clamp(48px,6vw,88px)] flex flex-col gap-7">
          <h1 className="display max-w-[14em] text-[clamp(40px,6vw,88px)] !leading-[0.98]">From application to allocation.</h1>
          <p className="lede max-w-[58ch]">
            Four steps take a loan request from a form to a funded, traceable record. This page shows the actual
            rules and numbers the platform uses, read live from the running system.
          </p>
          {(!policy || !model) && (
            <Notice tone="warning" title="Live values are unavailable right now">
              The Setora API could not be reached, so the grade bands, pricing figures and model results are not
              shown. The explanations below still apply.
            </Notice>
          )}
        </header>

        <Step number={1} name="Apply">
          <p className={BODY}>
            Borrowers submit a loan application with the relevant financial information: the amount, duration and
            purpose of the loan, income, employment, existing debt repayments and a few facts about their credit
            history. These are exactly the inputs the risk model was trained on. Nothing else is collected.
          </p>
          {policy && (
            <ul className="grid list-none gap-x-10 gap-y-0 p-0 text-[15.5px] sm:grid-cols-2">
              {[
                ["Loan amount", `${formatINR(policy.loan_limits.min_amount_paise)} to ${formatINR(policy.loan_limits.max_amount_paise)}`],
                ["Duration", policy.loan_limits.terms_months.map((t) => `${t} months`).join(" or ")],
                ["Debt repayments to income", `below ${policy.eligibility.max_debt_to_income_pct}%`],
                ["Loan amount to annual income", `at most ${formatPct(policy.eligibility.max_loan_to_income, 0)}`],
              ].map(([key, value]) => (
                <li key={key} className="flex justify-between gap-6 border-b border-line py-3">
                  <span className="text-muted">{key}</span>
                  <span className="text-right">{value}</span>
                </li>
              ))}
            </ul>
          )}
          <p className={BODY}>
            Applications outside these limits are marked not eligible before the model is asked anything, because
            the model has no experience of such cases and would only be guessing.
          </p>
        </Step>

        <Step number={2} name="Assess">
          <p className={BODY}>
            The system estimates default risk and generates an indicative risk grade and interest rate. Three
            separate parts do this: a model estimates the probability of default, a fixed table turns that
            probability into a grade, and a formula turns it into a rate.
          </p>
          {policy && (
            <>
              <div className="relative overflow-x-auto">
                <table className="table min-w-[420px]">
                  <thead>
                    <tr>
                      <th>Risk grade</th>
                      <th>Estimated probability of default</th>
                      <th className="text-right">Indicative rate</th>
                    </tr>
                  </thead>
                  <tbody>
                    {policy.grades.map((band) => {
                      const rate = (pd: number) =>
                        Math.min(policy.pricing.base_rate_bps + Math.round(pd * policy.pricing.loss_severity_bps), policy.pricing.max_rate_bps);
                      return (
                        <tr key={band.grade}>
                          <td className="display text-[20px]">{band.grade}</td>
                          <td className="num">
                            {band.pd_to >= 1
                              ? `${formatPct(band.pd_from, 0)} and above`
                              : `${formatPct(band.pd_from, 0)} to under ${formatPct(band.pd_to, 0)}`}
                          </td>
                          <td className="num text-right text-muted">
                            {band.pd_to >= 1
                              ? `${formatRate(rate(band.pd_from))} to ${formatRate(policy.pricing.max_rate_bps)}`
                              : `${formatRate(rate(band.pd_from))} to ${formatRate(rate(band.pd_to))}`}
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
              <div className="border border-line bg-charcoal p-6">
                <p className="display text-[clamp(18px,1.8vw,24px)] !leading-[1.25] !tracking-normal">
                  Indicative interest rate = base rate + risk premium
                </p>
                <p className="mt-3 max-w-[62ch] text-[15.5px] leading-[1.65] text-muted">
                  The base rate is {formatRate(policy.pricing.base_rate_bps)} a year. The risk premium is the
                  estimated probability of default multiplied by an assumed loss severity of{" "}
                  {formatRate(policy.pricing.loss_severity_bps)}. The total is capped at{" "}
                  {formatRate(policy.pricing.max_rate_bps)}. Loans with an estimate of{" "}
                  {formatPct(policy.eligibility.max_listable_pd, 0)} or more are not listed.
                </p>
              </div>
            </>
          )}
          <p className={BODY}>
            A grade is a band of estimates, not a verdict. No grade means a loan is safe, and none is a promise
            that a loan will be repaid.
          </p>
        </Step>

        <Step number={3} name="Match">
          <p className={BODY}>
            Eligible investor capital is allocated across loan requests using a deterministic matching algorithm.
            The same inputs always give the same allocation, and a loan is only called funded once the full
            amount has been committed.
          </p>
          {policy && (
            <ol className="flex list-none flex-col p-0 text-[15.5px] leading-[1.6]">
              {policy.matching_rule.map((rule, index) => (
                <li key={rule} className="flex gap-5 border-b border-line py-3.5">
                  <span className="num w-5 flex-none text-dim">{index + 1}</span>
                  <span className="text-muted">{rule}</span>
                </li>
              ))}
            </ol>
          )}
        </Step>

        <Step number={4} name="Track">
          <p className={BODY}>
            Funding progress and selected lifecycle events can be inspected through the platform&apos;s audit
            records. Three events are anchored: a loan being created, its funding being completed, and each
            repayment being recorded. For each one, a hash of a small record is written to a contract on a local
            test blockchain. No names, emails or financial details ever go on-chain.
          </p>
          <ul className="grid list-none gap-0 p-0 text-[15.5px] sm:grid-cols-2 sm:gap-x-10">
            {[
              ["Pending", "Saved in the database, waiting to be sent."],
              ["Submitted to chain", "Sent, waiting for the transaction to be mined."],
              ["Confirmed", "A receipt with the expected event was read back."],
              ["Failed", "Rejected repeatedly; nothing was anchored."],
            ].map(([status, meaning]) => (
              <li key={status} className="flex flex-col gap-1 border-b border-line py-3">
                <span className="font-medium">{status}</span>
                <span className="text-muted">{meaning}</span>
              </li>
            ))}
          </ul>
          <p className={BODY}>
            Verifying a record recomputes its hash from the database and compares it with the hash on-chain. A
            match shows the record has not changed since it was anchored. It does not prove that the original
            claim or payment was truthful.
          </p>
        </Step>

        {/* ------------------------------------------------------------------ model card */}
        <section className="border-t border-line-strong pt-[clamp(40px,5vw,72px)]">
          <div className="flex flex-col gap-6">
            <h2 className={H2}>How good is the risk model?</h2>
            <p className={BODY}>
              Good enough to demonstrate the idea, and no better than that. These results come from loans the
              model never saw during training. They are produced by the training script, not typed in.
            </p>
          </div>
          {model && metrics ? (
            <div className="mt-10 flex flex-col gap-12">
              <ul className="grid list-none gap-x-10 p-0 text-[15.5px] sm:grid-cols-2">
                {[
                  ["Model version", <span key="v" className="font-mono text-[13.5px]">{model.model_version}</span>],
                  ["Training data", model.dataset.name ?? "–"],
                  ["Loans in the dataset", model.dataset.rows?.toLocaleString("en-IN") ?? "–"],
                  ["Share labelled bad", formatPct(model.dataset.target_rate)],
                  ["Held-out test loans", model.split?.test.toLocaleString("en-IN") ?? "–"],
                  ["Explanation method", model.explanation_method],
                ].map(([key, value]) => (
                  <li key={key as string} className="flex justify-between gap-6 border-b border-line py-3">
                    <span className="flex-none text-muted">{key}</span>
                    <span className="min-w-0 text-right">{value}</span>
                  </li>
                ))}
              </ul>

              <MetricsTable selected={metrics} baseline={baseline} selectedName={modelName} />

              <div className="grid gap-x-[clamp(32px,5vw,80px)] gap-y-10 lg:grid-cols-[1fr_340px]">
                <div>
                  <h3 className="mb-1 text-[18px] font-semibold">Are the probabilities honest?</h3>
                  <p className="mb-5 max-w-[60ch] text-[15px] leading-[1.6] text-muted">
                    If the model says 20%, about one loan in five in that group should default. The closer the
                    two lines, the better calibrated the model is.
                  </p>
                  <CalibrationChart rows={metrics.calibration} />
                </div>
                <div>
                  <h3 className="mb-1 text-[18px] font-semibold">Confusion matrix</h3>
                  <p className="mb-5 text-[15px] leading-[1.6] text-muted">
                    Test loans, with &quot;likely to default&quot; meaning an estimate of {formatPct(metrics.threshold)} or more.
                  </p>
                  <table className="table">
                    <thead>
                      <tr>
                        <th />
                        <th className="text-right">Predicted good</th>
                        <th className="text-right">Predicted bad</th>
                      </tr>
                    </thead>
                    <tbody>
                      <tr>
                        <td className="text-muted">Actually good</td>
                        <td className="num text-right">{metrics.confusion_matrix.tn.toLocaleString("en-IN")}</td>
                        <td className="num text-right">{metrics.confusion_matrix.fp.toLocaleString("en-IN")}</td>
                      </tr>
                      <tr>
                        <td className="text-muted">Actually bad</td>
                        <td className="num text-right">{metrics.confusion_matrix.fn.toLocaleString("en-IN")}</td>
                        <td className="num text-right">{metrics.confusion_matrix.tp.toLocaleString("en-IN")}</td>
                      </tr>
                    </tbody>
                  </table>
                </div>
              </div>

              <div>
                <h3 className="mb-4 text-[18px] font-semibold">Limits you should know about</h3>
                <ul className="flex max-w-[70ch] list-none flex-col p-0 text-[15.5px] leading-[1.6] text-muted">
                  {model.limitations.map((item) => (
                    <li key={item} className="flex gap-3.5 border-b border-line py-3">
                      <span className="mt-[9px] h-1.5 w-1.5 flex-none bg-orange" />
                      {item}
                    </li>
                  ))}
                </ul>
              </div>
            </div>
          ) : (
            <p className="mt-8 text-muted">Model results are shown here when the API is running.</p>
          )}
        </section>

        <div className="mt-[clamp(56px,7vw,104px)] flex flex-wrap gap-3.5">
          <ButtonLink href="/register/investor">Explore as an Investor</ButtonLink>
          <ButtonLink href="/register/borrower" variant="outline">Apply for a Loan</ButtonLink>
        </div>
      </div>
    </div>
  );
}
