"use client";

import { useEffect, useState, type FormEvent } from "react";
import {
  EMPTY_FINANCIALS, FinancialFields, financialFormFrom, parseFinancials, type FinancialForm,
} from "@/components/forms/FinancialFields";
import { Button, ButtonLink, Loading, Notice, PageHeader, Section } from "@/components/ui";
import { Choice, MoneyField, SelectField } from "@/components/ui/fields";
import { api, ApiError } from "@/lib/api";
import { humanise } from "@/lib/format";
import { formatINR, formatPct, parseRupees } from "@/lib/money";
import type { FinancialDetails, LoanDetail, Policy } from "@/lib/types";
import { useApi } from "@/lib/useApi";

/** One of the two eligibility ratios, with its limit, updated as the form is filled in. */
function RatioCheck({ label, value, limit, format }: { label: string; value: number | null; limit: number; format: (n: number) => string }) {
  const over = value !== null && value > limit;
  return (
    <div className="flex items-baseline justify-between gap-4 border-b border-line py-3">
      <span className="text-muted">{label}</span>
      <span className="text-right">
        <span className={`num font-medium ${over ? "text-orange" : "text-ivory"}`}>{value === null ? "–" : format(value)}</span>
        <span className="block text-[13px] text-dim">{over ? "Above the limit of " : "Limit "}{format(limit)}</span>
      </span>
    </div>
  );
}

export default function NewApplicationPage() {
  const { data: policy } = useApi<Policy>("/api/meta/policy");
  const [amount, setAmount] = useState("");
  const [term, setTerm] = useState("36");
  const [purpose, setPurpose] = useState("");
  const [form, setForm] = useState<FinancialForm>(EMPTY_FINANCIALS);
  const [hasProfile, setHasProfile] = useState<boolean | null>(null);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [failure, setFailure] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    api<FinancialDetails>("/api/borrower/profile")
      .then((profile) => { setForm(financialFormFrom(profile)); setHasProfile(true); })
      .catch(() => setHasProfile(false));
  }, []);

  const amountPaise = parseRupees(amount);
  const income = parseRupees(form.annual_income);
  const debt = parseRupees(form.monthly_debt);
  const loanToIncome = amountPaise && income ? amountPaise / income : null;
  const debtToIncome = debt !== null && income ? (100 * debt * 12) / income : null;

  async function submit(event: FormEvent) {
    event.preventDefault();
    setFailure(null);
    const parsed = parseFinancials(form);
    const found: Record<string, string> = { ...parsed.errors };
    const limits = policy?.loan_limits;
    if (amountPaise === null || amountPaise <= 0) found.amount = "Enter the amount in rupees, for example 1,00,000.";
    else if (limits && (amountPaise < limits.min_amount_paise || amountPaise > limits.max_amount_paise))
      found.amount = `Enter an amount between ${formatINR(limits.min_amount_paise)} and ${formatINR(limits.max_amount_paise)}.`;
    if (!purpose) found.purpose = "Choose what the loan is for.";
    setErrors(found);
    if (Object.keys(found).length || !parsed.values) return;

    setSaving(true);
    try {
      const loan = await api<LoanDetail>("/api/borrower/applications", {
        method: "POST",
        body: { ...parsed.values, requested_amount_paise: amountPaise, term_months: Number(term), purpose },
      });
      window.location.assign(`/borrower/applications/${loan.id}`);
    } catch (caught) {
      const error = caught as ApiError;
      if (error.status === 422) {
        const fields = error.fields;
        setErrors({ ...fields, amount: fields.requested_amount_paise, purpose: fields.purpose });
        setFailure("Please check the highlighted fields.");
      } else setFailure(error.message);
      setSaving(false);
    }
  }

  if (hasProfile === null) return <Loading />;
  if (!hasProfile) {
    return (
      <>
        <PageHeader title="Apply for a loan" back={{ href: "/borrower/applications", label: "Applications" }} />
        <Notice tone="warning" title="Complete your borrower profile first">
          The application starts from the financial details in your profile.
        </Notice>
        <ButtonLink href="/borrower/profile" className="mt-6">Complete profile</ButtonLink>
      </>
    );
  }

  return (
    <>
      <PageHeader title="Apply for a loan" back={{ href: "/borrower/applications", label: "Applications" }}
        intro="The application is assessed as soon as you submit it. Nothing is listed for funding until you have seen the indicative terms and accepted them." />
      <form onSubmit={submit} noValidate className="grid gap-x-14 gap-y-12 xl:grid-cols-[minmax(0,1fr)_300px]">
        <div className="flex min-w-0 flex-col gap-12">
          {failure && <Notice tone="error" title="The application was not submitted">{failure}</Notice>}
          <Section title="The loan">
            <div className="grid gap-x-8 gap-y-7 md:grid-cols-2">
              <MoneyField label="Amount you want to borrow" value={amount} onChange={(e) => setAmount(e.target.value)}
                error={errors.amount} placeholder="1,00,000"
                hint={policy ? `Between ${formatINR(policy.loan_limits.min_amount_paise)} and ${formatINR(policy.loan_limits.max_amount_paise)}.` : undefined} />
              <SelectField label="What the loan is for" value={purpose} onChange={(e) => setPurpose(e.target.value)}
                error={errors.purpose} placeholder="Choose one"
                options={(policy?.loan_purposes ?? []).map((p) => ({ value: p, label: humanise(p) }))} />
              <Choice label="Loan duration" value={term} onChange={setTerm}
                options={(policy?.loan_limits.terms_months ?? [36, 60]).map((t) => ({ value: String(t), label: `${t} months` }))}
                hint="Only these two durations exist in the data the risk model learned from." />
            </div>
          </Section>
          <Section title="Your financial details" aside="Copied from your profile">
            <p className="-mt-2 mb-7 max-w-[64ch] text-[15px] leading-relaxed text-muted">
              Check these are still right. Changes made here apply to this application only.
            </p>
            <FinancialFields form={form} onChange={setForm} errors={errors} />
          </Section>
          <div className="flex flex-wrap items-center gap-4">
            <Button type="submit" loading={saving} variant="ivory" className="px-8">
              {saving ? "Submitting and assessing" : "Submit application"}
            </Button>
            <ButtonLink href="/borrower/applications" variant="outline">Cancel</ButtonLink>
          </div>
        </div>

        <aside className="xl:sticky xl:top-10 xl:self-start">
          <div className="border border-line bg-charcoal p-6">
            <h2 className="text-[17px] font-semibold">Eligibility check</h2>
            <p className="mt-1 text-[14px] leading-relaxed text-muted">
              Two ratios decide whether the model can assess an application at all.
            </p>
            <div className="mt-3 text-[15px]">
              <RatioCheck label="Loan to annual income" value={loanToIncome}
                limit={policy?.eligibility.max_loan_to_income ?? 0.5} format={(n) => formatPct(n, 0)} />
              <RatioCheck label="Debt repayments to income" value={debtToIncome}
                limit={policy?.eligibility.max_debt_to_income_pct ?? 40} format={(n) => `${n.toFixed(1)}%`} />
            </div>
            <p className="mt-4 text-[13.5px] leading-relaxed text-dim">
              At least one credit account is also needed. You can still submit above a limit; the application
              will be recorded as not eligible, with the reason.
            </p>
          </div>
        </aside>
      </form>
    </>
  );
}
