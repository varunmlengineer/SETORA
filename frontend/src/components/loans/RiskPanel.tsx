"use client";

import { FactorChart } from "@/components/charts";
import { GradeBadge } from "@/components/ui/badges";
import { formatDateTime } from "@/lib/format";
import { formatPct, formatRate } from "@/lib/money";
import type { Policy, RiskAssessment } from "@/lib/types";

/** Where this estimate sits on the A to F scale. */
function GradeScale({ assessment, policy }: { assessment: RiskAssessment; policy: Policy }) {
  return (
    <div>
      <div className="grid grid-cols-6 gap-0.5" role="img"
        aria-label={`Grade ${assessment.risk_grade} on a scale from A to F`}>
        {policy.grades.map((band) => {
          const current = band.grade === assessment.risk_grade;
          return (
            <div key={band.grade}
              className={`flex h-9 items-center justify-center text-[14px] font-semibold ${
                current ? "bg-ivory text-ink" : "bg-forest text-dim"}`}>
              {band.grade}
            </div>
          );
        })}
      </div>
      <div className="num mt-1.5 grid grid-cols-6 gap-0.5 text-center text-[11.5px] text-dim">
        {policy.grades.map((band) => (
          <span key={band.grade}>{band.pd_to >= 1 ? `${Math.round(band.pd_from * 100)}%+` : `<${Math.round(band.pd_to * 100)}%`}</span>
        ))}
      </div>
    </div>
  );
}

/** Base rate + risk premium, drawn to scale. */
function RateBreakdown({ assessment }: { assessment: RiskAssessment }) {
  const total = assessment.indicative_rate_bps;
  const base = (100 * assessment.base_rate_bps) / total;
  return (
    <div>
      <div className="flex h-7 gap-0.5" role="img"
        aria-label={`Base rate ${formatRate(assessment.base_rate_bps)} plus risk premium ${formatRate(assessment.risk_premium_bps)}`}>
        <div className="flex items-center rounded-[4px] bg-ivory px-2.5 text-[13px] font-semibold text-ink" style={{ width: `${base}%` }}>
          {formatRate(assessment.base_rate_bps)}
        </div>
        <div className="flex min-w-0 flex-1 items-center rounded-[4px] bg-lime px-2.5 text-[13px] font-semibold text-ink">
          {assessment.risk_premium_bps / total > 0.16 ? formatRate(assessment.risk_premium_bps) : ""}
        </div>
      </div>
      <dl className="mt-4 flex flex-col text-[15px]">
        <div className="flex items-center justify-between gap-4 border-b border-line py-2.5">
          <dt className="flex items-center gap-2.5 text-muted"><span className="h-2.5 w-2.5 bg-ivory" />Base rate</dt>
          <dd className="num">{formatRate(assessment.base_rate_bps)}</dd>
        </div>
        <div className="flex items-center justify-between gap-4 border-b border-line py-2.5">
          <dt className="flex items-center gap-2.5 text-muted"><span className="h-2.5 w-2.5 bg-lime" />Risk premium</dt>
          <dd className="num">+ {formatRate(assessment.risk_premium_bps)}</dd>
        </div>
        <div className="flex items-center justify-between gap-4 py-2.5 font-semibold">
          <dt>Indicative interest rate</dt>
          <dd className="num">{formatRate(assessment.indicative_rate_bps)} a year</dd>
        </div>
      </dl>
    </div>
  );
}

export function RiskPanel({ assessment, policy }: { assessment: RiskAssessment; policy: Policy | null }) {
  const clipped = (assessment.model_inputs.clipped_to_training_range as string[] | undefined) ?? [];
  return (
    <div className="flex flex-col gap-10">
      <div className="grid gap-x-12 gap-y-10 lg:grid-cols-2">
        <div className="flex flex-col gap-6">
          <div className="flex items-center gap-5">
            <GradeBadge grade={assessment.risk_grade} size="lg" />
            <div>
              <p className="text-[14px] text-dim">Estimated probability of default</p>
              <p className="text-[clamp(30px,3.2vw,40px)] font-semibold leading-tight">
                {formatPct(assessment.probability_of_default)}
              </p>
            </div>
          </div>
          {policy && <GradeScale assessment={assessment} policy={policy} />}
          <p className="max-w-[52ch] text-[14.5px] leading-relaxed text-muted">
            The model&apos;s estimate that a loan like this is not repaid in full. It is an estimate from
            historical data, not a prediction about this borrower and not a guarantee either way.
          </p>
        </div>
        <div>
          <h3 className="mb-4 text-[17px] font-semibold">How the indicative rate is built</h3>
          <RateBreakdown assessment={assessment} />
          {policy && (
            <p className="mt-3 max-w-[52ch] text-[14.5px] leading-relaxed text-muted">
              Risk premium = estimated probability of default × an assumed loss severity of{" "}
              {formatRate(policy.pricing.loss_severity_bps)}. The rate is capped at {formatRate(policy.pricing.max_rate_bps)}.
            </p>
          )}
        </div>
      </div>

      <div>
        <h3 className="mb-1 text-[17px] font-semibold">What moved this estimate</h3>
        <p className="mb-5 max-w-[70ch] text-[14.5px] leading-relaxed text-muted">
          Each bar shows how much one input pushed the estimate above or below the model&apos;s average, largest
          first. These are the model&apos;s own contribution values (TreeSHAP). They describe what the model
          relied on; they are not proof of what causes default.
        </p>
        <FactorChart contributions={assessment.explanation} />
      </div>

      <p className="meta flex flex-wrap gap-x-8 gap-y-1 border-t border-line pt-4">
        <span>Model {assessment.model_version}</span>
        <span>Assessed {formatDateTime(assessment.assessed_at)}</span>
        {clipped.length > 0 && <span>Inputs limited to the model&apos;s training range: {clipped.join(", ")}</span>}
      </p>
    </div>
  );
}
