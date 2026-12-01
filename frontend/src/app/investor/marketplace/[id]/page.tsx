"use client";

import { useParams } from "next/navigation";
import { useState } from "react";
import { AuditTable } from "@/components/audit/AuditTable";
import { FundingPanel } from "@/components/loans/FundingPanel";
import { LoanLifecycle } from "@/components/loans/LoanLifecycle";
import { MatchingResultNotice } from "@/components/loans/MatchingNotice";
import { RiskPanel } from "@/components/loans/RiskPanel";
import { Button, Facts, Loading, Notice, PageHeader, Section } from "@/components/ui";
import { LoanStatusBadge } from "@/components/ui/badges";
import { api, ApiError } from "@/lib/api";
import { EMPLOYMENT_LABEL, formatDateTime, HOUSING_LABEL, humanise } from "@/lib/format";
import { formatINR } from "@/lib/money";
import type { AuditEvent, MarketplaceLoanDetail, MatchingResult, Page, Policy } from "@/lib/types";
import { useApi } from "@/lib/useApi";

type Action = "join" | "leave" | "match";

const MATCHABLE = ["AVAILABLE_FOR_MATCHING", "PARTIALLY_FUNDED"];

export default function MarketplaceLoanPage() {
  const { id } = useParams<{ id: string }>();
  const base = `/api/investor/marketplace/${id}`;
  const { data: loan, error, loading, reload } = useApi<MarketplaceLoanDetail>(base);
  const { data: policy } = useApi<Policy>("/api/meta/policy");
  // The API only shows a loan's audit trail to investors who hold a share of it.
  const holds = (loan?.my.allocated_paise ?? 0) > 0;
  const { data: audit, reload: reloadAudit } = useApi<Page<AuditEvent>>(holds ? `/api/audit/loans/${id}` : null);

  const [busy, setBusy] = useState<Action | null>(null);
  const [failure, setFailure] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [matchResult, setMatchResult] = useState<MatchingResult | null>(null);

  async function run(action: Action) {
    setBusy(action);
    setFailure(null);
    setMessage(null);
    setMatchResult(null);
    try {
      if (action === "match") {
        setMatchResult(await api<MatchingResult>(`/api/matching/loans/${id}/run`, { method: "POST" }));
      } else {
        const done = await api<{ message: string }>(`${base}/interest`, { method: action === "join" ? "POST" : "DELETE" });
        setMessage(done.message);
      }
      await reload();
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
        <PageHeader title="Loan" back={{ href: "/investor/marketplace", label: "Marketplace" }} />
        <Notice tone="error" title={error.status === 404 ? "Loan not found" : "Could not load this loan"}>
          {error.status === 404
            ? "It is no longer open for matching and you hold no share of it, or it does not exist."
            : error.message}
        </Notice>
      </>
    );
  }
  if (loading && !loan) return <Loading label="Loading loan" />;
  if (!loan) return null;

  const { my, borrower } = loan;
  const open = MATCHABLE.includes(loan.status);
  const canJoin = open && !my.interested && my.within_grade_limit && my.cap_remaining_paise > 0;

  let standing: { title: string; body: string };
  if (!open) {
    standing = {
      title: loan.status === "FULLY_FUNDED" ? "This loan is fully funded" : "This loan is closed to matching",
      body: "Nothing more can be allocated to it. Your share stays recorded below and under Allocations.",
    };
  } else if (my.eligible) {
    standing = {
      title: "You are eligible for the next matching run",
      body: my.interested
        ? "You asked to join, so you go ahead of investors who rely on automatic allocation."
        : "Automatic allocation includes you. Automatic investors are ordered by available capital, largest first.",
    };
  } else {
    standing = { title: "You are not eligible for the next matching run", body: my.ineligible_reason ?? "" };
  }

  return (
    <>
      <PageHeader
        back={{ href: "/investor/marketplace", label: "Marketplace" }}
        title={`${formatINR(loan.requested_amount_paise)} for ${humanise(loan.purpose).toLowerCase()}`}
        intro={
          <span className="flex flex-wrap items-center gap-x-4 gap-y-2">
            <LoanStatusBadge status={loan.status} />
            <span className="font-mono text-[14px]">{loan.reference}</span>
            <span>{loan.term_months} months</span>
            {loan.listed_at && <span>Listed {formatDateTime(loan.listed_at)}</span>}
          </span>
        }
      />

      <div className="flex flex-col gap-12">
        <LoanLifecycle status={loan.status} />
        {failure && <Notice tone="error" title="That did not work">{failure}</Notice>}

        <Section title="Your position">
          <div className="grid gap-x-14 gap-y-8 lg:grid-cols-2">
            <Facts rows={[
              ["Allocated to you", <span key="a" className={`num ${holds ? "font-semibold text-lime" : ""}`}>{formatINR(my.allocated_paise)}</span>],
              ["Share of this loan", holds ? `${((100 * my.allocated_paise) / loan.requested_amount_paise).toFixed(1)}%` : "–"],
              ["Room left under your per-loan cap", <span key="c" className="num">{formatINR(my.cap_remaining_paise)}</span>],
              ["Grade within your limit", my.within_grade_limit ? "Yes" : "No"],
              ["Asked to join", my.interested ? "Yes" : "No"],
            ]} />
            <div className="flex flex-col gap-5">
              <div>
                <p className="text-[17px] font-semibold">{standing.title}</p>
                <p className="mt-1.5 max-w-[56ch] text-[15px] leading-relaxed text-muted">{standing.body}</p>
              </div>
              {message && <Notice tone="success" title={message} />}
              {matchResult && <MatchingResultNotice result={matchResult} />}
              {open && (
                <div className="flex flex-wrap gap-3">
                  {my.interested ? (
                    <Button variant="outline" loading={busy === "leave"} onClick={() => run("leave")}>Withdraw request to join</Button>
                  ) : canJoin && (
                    <Button variant="outline" loading={busy === "join"} onClick={() => run("join")}>Join this loan</Button>
                  )}
                  <Button loading={busy === "match"} onClick={() => run("match")}>Run matching engine</Button>
                </div>
              )}
              {open && (
                <p className="max-w-[56ch] text-[14px] leading-relaxed text-dim">
                  Running the engine allocates capital from every eligible investor, not only you: those who asked to
                  join first, then automatic investors by available capital.
                </p>
              )}
            </div>
          </div>
        </Section>

        <Section title="Risk assessment">
          <RiskPanel assessment={loan.assessment} policy={policy} />
        </Section>

        <Section title="Borrower snapshot" aside="Anonymous: no name, contact details or documents">
          <div className="grid gap-x-14 lg:grid-cols-2">
            <Facts rows={[
              ["Employment", `${EMPLOYMENT_LABEL[borrower.employment_status] ?? humanise(borrower.employment_status)}${
                borrower.employment_tenure_years !== null ? `, ${borrower.employment_tenure_years} years` : ""}`],
              ["Housing", HOUSING_LABEL[borrower.housing_status] ?? humanise(borrower.housing_status)],
              ["Existing debt repayments to income", `${borrower.debt_to_income_pct}%`],
              ["Loan amount to yearly income", `${borrower.loan_to_income_pct}%`],
            ]} />
            <Facts rows={[
              ["Credit limit in use", `${borrower.credit_utilisation_pct}%`],
              ["Credit accounts", borrower.total_credit_accounts],
              ["Credit history", `${borrower.credit_history_years} years`],
              ["Missed payments, last 2 years", borrower.delinquencies_2y],
            ]} />
          </div>
        </Section>

        <Section title="Funding">
          <FundingPanel loan={loan} allocations={loan.allocations} />
        </Section>

        {holds && (
          <Section title="Audit trail" aside="Hashes of this loan's key events on the local audit chain">
            {audit ? <AuditTable events={audit.items} basePath="/investor/audit" showLoan={false} /> : <Loading label="Loading audit records" />}
          </Section>
        )}
      </div>
    </>
  );
}
