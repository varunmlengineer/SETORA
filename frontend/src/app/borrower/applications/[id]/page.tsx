"use client";

import { useParams } from "next/navigation";
import { useState } from "react";
import { AuditTable } from "@/components/audit/AuditTable";
import { FundingPanel } from "@/components/loans/FundingPanel";
import { LoanLifecycle } from "@/components/loans/LoanLifecycle";
import { MatchingResultNotice } from "@/components/loans/MatchingNotice";
import { RepaymentPanel } from "@/components/loans/RepaymentPanel";
import { RiskPanel } from "@/components/loans/RiskPanel";
import { Button, Facts, Loading, Notice, PageHeader, Section } from "@/components/ui";
import { LoanStatusBadge } from "@/components/ui/badges";
import { api, ApiError } from "@/lib/api";
import { EMPLOYMENT_LABEL, formatDateTime, HOUSING_LABEL, humanise } from "@/lib/format";
import { formatINR, formatRate } from "@/lib/money";
import type { AuditEvent, LoanDetail, MatchingResult, Page, Policy, Repayment } from "@/lib/types";
import { useApi } from "@/lib/useApi";

type Action = "assess" | "list" | "cancel" | "match";

export default function ApplicationPage() {
  const { id } = useParams<{ id: string }>();
  const base = `/api/borrower/applications/${id}`;
  const { data: loan, error, loading, setData: setLoan, reload } = useApi<LoanDetail>(base);
  const { data: policy } = useApi<Policy>("/api/meta/policy");
  const funded = loan?.status === "FULLY_FUNDED";
  const { data: repayments, reload: reloadRepayments } = useApi<Page<Repayment>>(funded ? `${base}/repayments` : null);
  const { data: audit, reload: reloadAudit } = useApi<Page<AuditEvent>>(loan ? `/api/audit/loans/${id}` : null);

  const [busy, setBusy] = useState<Action | null>(null);
  const [failure, setFailure] = useState<string | null>(null);
  const [matchResult, setMatchResult] = useState<MatchingResult | null>(null);
  const [confirmingCancel, setConfirmingCancel] = useState(false);

  async function run(action: Action) {
    setBusy(action);
    setFailure(null);
    setMatchResult(null);
    try {
      if (action === "match") {
        setMatchResult(await api<MatchingResult>(`/api/matching/loans/${id}/run`, { method: "POST" }));
        await reload();
      } else {
        setLoan(await api<LoanDetail>(`${base}/${action}`, { method: "POST" }));
      }
      setConfirmingCancel(false);
      void reloadAudit();
    } catch (caught) {
      setFailure((caught as ApiError).message);
    } finally {
      setBusy(null);
    }
  }

  if (error) {
    return (
      <>
        <PageHeader title="Application" back={{ href: "/borrower/applications", label: "Applications" }} />
        <Notice tone="error" title={error.status === 404 ? "Application not found" : "Could not load this application"}>
          {error.status === 404 ? "It does not exist, or it belongs to another account." : error.message}
        </Notice>
      </>
    );
  }
  if (loading && !loan) return <Loading label="Loading application" />;
  if (!loan) return null;

  const details = loan.financial_details;
  const canMatch = loan.status === "AVAILABLE_FOR_MATCHING" || loan.status === "PARTIALLY_FUNDED";
  const canCancel =
    ["SUBMITTED", "ASSESSED", "AVAILABLE_FOR_MATCHING"].includes(loan.status) && loan.funded_amount_paise === 0;
  const listed = ["AVAILABLE_FOR_MATCHING", "PARTIALLY_FUNDED", "FULLY_FUNDED"].includes(loan.status);

  return (
    <>
      <PageHeader
        back={{ href: "/borrower/applications", label: "Applications" }}
        title={`${formatINR(loan.requested_amount_paise)} for ${humanise(loan.purpose).toLowerCase()}`}
        intro={
          <span className="flex flex-wrap items-center gap-x-4 gap-y-2">
            <LoanStatusBadge status={loan.status} />
            <span className="font-mono text-[14px]">{loan.reference}</span>
            <span>{loan.term_months} months</span>
            <span>Applied {formatDateTime(loan.created_at)}</span>
          </span>
        }
      />

      <div className="flex flex-col gap-12">
        <LoanLifecycle status={loan.status} />
        {failure && <Notice tone="error" title="That did not work">{failure}</Notice>}

        {loan.status === "SUBMITTED" && (
          <Notice tone="warning" title="This application has not been assessed yet">
            <p>
              {loan.assessment_error?.message ??
                "The risk model was not available when you applied. No probability or rate has been assumed in its place."}
            </p>
            <Button className="mt-4" loading={busy === "assess"} onClick={() => run("assess")}>Retry assessment</Button>
          </Notice>
        )}

        {loan.status === "ASSESSED" && loan.assessment && (
          <div className="flex flex-wrap items-center justify-between gap-x-10 gap-y-5 border border-lime bg-charcoal p-6">
            <div className="max-w-[62ch]">
              <h2 className="text-[19px] font-semibold">Your indicative terms are ready</h2>
              <p className="mt-1.5 text-[15.5px] leading-relaxed text-muted">
                Grade {loan.assessment.risk_grade} at {formatRate(loan.assessment.indicative_rate_bps)} a year, with{" "}
                {formatINR(loan.total_repayable_paise)} repayable over {loan.term_months} months. Listing the loan
                accepts these terms and makes it visible to investors, without your name or contact details.
              </p>
            </div>
            <Button loading={busy === "list"} onClick={() => run("list")}>List for matching</Button>
          </div>
        )}

        {loan.status === "INELIGIBLE" && (
          <Notice tone="warning" title="This application is not eligible for matching">
            <ul className="m-0 mt-1 flex list-disc flex-col gap-1.5 pl-5">
              {(loan.ineligibility_reasons ?? []).map((reason) => <li key={reason.code}>{reason.message}</li>)}
            </ul>
            <p className="mt-3">You can submit a new application with a different amount or duration at any time.</p>
          </Notice>
        )}

        {loan.status === "CANCELLED" && (
          <Notice tone="info" title="You cancelled this application">It is kept here as a record and cannot be reopened.</Notice>
        )}

        {loan.assessment && (
          <Section title="Risk assessment">
            <RiskPanel assessment={loan.assessment} policy={policy} />
          </Section>
        )}

        {listed && (
          <Section title="Funding">
            <div className="flex flex-col gap-8">
              {canMatch && (
                <div className="flex flex-wrap items-center justify-between gap-x-10 gap-y-4 border border-line bg-charcoal p-6">
                  <p className="max-w-[60ch] text-[15px] leading-relaxed text-muted">
                    The matching engine allocates eligible investor capital to this loan: investors who asked to join
                    first, then automatic investors by available capital.
                  </p>
                  <Button loading={busy === "match"} onClick={() => run("match")}>Run matching engine</Button>
                </div>
              )}
              {matchResult && <MatchingResultNotice result={matchResult} />}
              <FundingPanel loan={loan} allocations={loan.allocations} />
            </div>
          </Section>
        )}

        {funded && (
          <Section title="Repayments">
            <RepaymentPanel loan={loan} repayments={repayments?.items ?? []}
              onRecorded={() => { void reload(); void reloadRepayments(); void reloadAudit(); }} />
          </Section>
        )}

        <Section title="Audit trail" aside="Hashes of this loan's key events on the local audit chain">
          {audit ? <AuditTable events={audit.items} basePath="/borrower/audit" showLoan={false} /> : <Loading label="Loading audit records" />}
        </Section>

        <Section title="What you told us" aside="Fixed at the time you applied">
          <div className="grid gap-x-14 lg:grid-cols-2">
            <Facts rows={[
              ["Amount requested", formatINR(loan.requested_amount_paise)],
              ["Duration", `${loan.term_months} months`],
              ["Purpose", humanise(loan.purpose)],
              ["Annual income", formatINR(details.annual_income_paise)],
              ["Monthly debt repayments", formatINR(details.monthly_debt_paise)],
            ]} />
            <Facts rows={[
              ["Employment", `${EMPLOYMENT_LABEL[details.employment_status] ?? humanise(details.employment_status)}${
                details.employment_tenure_years !== null ? `, ${details.employment_tenure_years} years` : ""}`],
              ["Housing", HOUSING_LABEL[details.housing_status] ?? humanise(details.housing_status)],
              ["Credit limit in use", `${details.credit_utilisation_pct}%`],
              ["Credit accounts", details.total_credit_accounts],
              ["Credit history", `${details.credit_history_years} years`],
              ["Missed payments, last 2 years", details.delinquencies_2y],
            ]} />
          </div>
        </Section>

        {canCancel && (
          <div className="border-t border-line pt-7">
            {confirmingCancel ? (
              <div role="group" aria-label="Confirm cancellation" className="flex flex-wrap items-center gap-4">
                <p className="text-[15.5px] text-ivory">Cancel this application? It cannot be reopened.</p>
                <Button variant="danger" loading={busy === "cancel"} onClick={() => run("cancel")}>Cancel application</Button>
                <Button variant="outline" onClick={() => setConfirmingCancel(false)}>Keep it</Button>
              </div>
            ) : (
              <Button variant="outline" onClick={() => setConfirmingCancel(true)}>Cancel application</Button>
            )}
          </div>
        )}
      </div>
    </>
  );
}
