"use client";

import Link from "next/link";
import { LoanRows } from "@/components/loans/LoanRows";
import { Arrow, ButtonLink, EmptyState, Loading, Notice, PageHeader, Section, Stat, StatRow } from "@/components/ui";
import { useAuth } from "@/lib/auth";
import { formatINR } from "@/lib/money";
import type { LoanSummary, Page } from "@/lib/types";
import { useApi } from "@/lib/useApi";

/** What the borrower should do next for a loan, if anything. */
function nextStep(loan: LoanSummary): string | null {
  if (loan.status === "SUBMITTED") return "Assessment is pending. Open the application to retry it.";
  if (loan.status === "ASSESSED") return "Review the indicative terms and list the loan for matching.";
  if (loan.status === "AVAILABLE_FOR_MATCHING") return "Listed. Run the matching engine to look for investor capital.";
  if (loan.status === "PARTIALLY_FUNDED") return "Partly funded. Run matching again when more capital is available.";
  if (loan.status === "FULLY_FUNDED" && (loan.outstanding_paise ?? 0) > 0) return "Fully funded. Record simulated repayments as they are made.";
  return null;
}

export default function BorrowerDashboard() {
  const { user } = useAuth();
  const { data, error, loading } = useApi<Page<LoanSummary>>("/api/borrower/applications");
  const loans = data?.items ?? [];
  const active = loans.filter((loan) => !["INELIGIBLE", "CANCELLED"].includes(loan.status));
  const todo = loans.map((loan) => ({ loan, step: nextStep(loan) })).filter((item) => item.step);
  const sum = (pick: (loan: LoanSummary) => number) => loans.reduce((total, loan) => total + pick(loan), 0);

  return (
    <>
      <PageHeader
        title={user ? `Hello, ${user.full_name.split(" ")[0]}.` : "Hello."}
        intro="Your loan applications, their risk assessments and their funding, in one place."
        actions={user?.profile_completed && <ButtonLink href="/borrower/applications/new">Apply for a loan</ButtonLink>}
      />
      {user && !user.profile_completed && (
        <Notice tone="warning" title="Complete your borrower profile" className="mb-10">
          A few financial details are needed before you can apply.{" "}
          <Link href="/borrower/profile" className="font-medium text-ivory underline underline-offset-4 hover:text-lime">
            Complete profile
          </Link>
        </Notice>
      )}
      {error && <Notice tone="error" title="Could not load your applications">{error.message}</Notice>}
      {loading && !data && <Loading />}
      {data && (
        <div className="flex flex-col gap-12">
          <StatRow>
            <Stat label="Applications" value={loans.length} hint={`${active.length} active`} />
            <Stat label="Requested in total" value={formatINR(sum((l) => (active.includes(l) ? l.requested_amount_paise : 0)))} />
            <Stat label="Funded so far" value={formatINR(sum((l) => l.funded_amount_paise))} />
            <Stat label="Outstanding to repay" value={formatINR(sum((l) => l.outstanding_paise ?? 0))} />
          </StatRow>

          {todo.length > 0 && (
            <Section title="Next steps">
              <ul className="m-0 flex list-none flex-col border-b border-line p-0">
                {todo.map(({ loan, step }) => (
                  <li key={loan.id} className="border-t border-line">
                    <Link href={`/borrower/applications/${loan.id}`}
                      className="group flex min-h-[60px] items-center justify-between gap-5 py-3.5">
                      <span className="flex min-w-0 flex-wrap items-baseline gap-x-4 gap-y-1">
                        <span className="font-mono text-[13.5px] text-lime">{loan.reference}</span>
                        <span className="text-[15.5px] text-ivory group-hover:text-lime">{step}</span>
                      </span>
                      <Arrow className="h-5 w-5 flex-none text-dim group-hover:text-lime" />
                    </Link>
                  </li>
                ))}
              </ul>
            </Section>
          )}

          <Section title="Your loans" aside={loans.length > 0 && <Link href="/borrower/applications" className="hover:text-lime">All applications</Link>}>
            {loans.length === 0 ? (
              <EmptyState title="No applications yet"
                action={user?.profile_completed
                  ? <ButtonLink href="/borrower/applications/new">Apply for a loan</ButtonLink>
                  : <ButtonLink href="/borrower/profile">Complete your profile</ButtonLink>}>
                Apply for a simulated loan to see a risk assessment, an indicative rate and how investor capital
                is matched to it.
              </EmptyState>
            ) : (
              <LoanRows loans={loans.slice(0, 5)} hrefFor={(loan) => `/borrower/applications/${loan.id}`} />
            )}
          </Section>
        </div>
      )}
    </>
  );
}
