"use client";

import { LoanRows } from "@/components/loans/LoanRows";
import { ButtonLink, EmptyState, Loading, Notice, PageHeader } from "@/components/ui";
import type { LoanSummary, Page } from "@/lib/types";
import { useApi } from "@/lib/useApi";

export default function ApplicationsPage() {
  const { data, error, loading } = useApi<Page<LoanSummary>>("/api/borrower/applications");
  return (
    <>
      <PageHeader title="Applications" intro="Every loan application you have submitted, newest first."
        actions={<ButtonLink href="/borrower/applications/new">Apply for a loan</ButtonLink>} />
      {error && <Notice tone="error" title="Could not load your applications">{error.message}</Notice>}
      {loading && !data && <Loading />}
      {data && (data.items.length === 0 ? (
        <EmptyState title="No applications yet" action={<ButtonLink href="/borrower/applications/new">Apply for a loan</ButtonLink>}>
          Your first application will be assessed straight away and shown here.
        </EmptyState>
      ) : (
        <LoanRows loans={data.items} hrefFor={(loan) => `/borrower/applications/${loan.id}`} />
      ))}
    </>
  );
}
