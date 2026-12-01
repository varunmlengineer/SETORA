"use client";

import { MoneyField, NumberField, SelectField } from "@/components/ui/fields";
import { EMPLOYMENT_LABEL, HOUSING_LABEL } from "@/lib/format";
import { parseRupees, rupeesInput } from "@/lib/money";
import type { FinancialDetails } from "@/lib/types";

/** Form state: everything is kept as the text the person typed. */
export interface FinancialForm {
  annual_income: string;
  employment_status: string;
  employment_tenure_years: string;
  housing_status: string;
  monthly_debt: string;
  credit_utilisation_pct: string;
  total_credit_accounts: string;
  credit_history_years: string;
  delinquencies_2y: string;
}

export const EMPTY_FINANCIALS: FinancialForm = {
  annual_income: "",
  employment_status: "",
  employment_tenure_years: "",
  housing_status: "",
  monthly_debt: "",
  credit_utilisation_pct: "",
  total_credit_accounts: "",
  credit_history_years: "",
  delinquencies_2y: "",
};

export function financialFormFrom(details: FinancialDetails): FinancialForm {
  return {
    annual_income: rupeesInput(details.annual_income_paise),
    employment_status: details.employment_status,
    employment_tenure_years: details.employment_tenure_years === null ? "" : String(details.employment_tenure_years),
    housing_status: details.housing_status,
    monthly_debt: rupeesInput(details.monthly_debt_paise),
    credit_utilisation_pct: String(details.credit_utilisation_pct),
    total_credit_accounts: String(details.total_credit_accounts),
    credit_history_years: String(details.credit_history_years),
    delinquencies_2y: String(details.delinquencies_2y),
  };
}

const isWorking = (status: string) => status === "EMPLOYED" || status === "SELF_EMPLOYED";

function wholeNumber(text: string, min: number, max: number): number | null {
  if (!/^\d+$/.test(text.trim())) return null;
  const value = Number(text);
  return value >= min && value <= max ? value : null;
}

/** Turn the typed text into API values, or say exactly which fields need fixing. */
export function parseFinancials(form: FinancialForm): {
  values: FinancialDetails | null;
  errors: Partial<Record<keyof FinancialForm, string>>;
} {
  const errors: Partial<Record<keyof FinancialForm, string>> = {};
  const income = parseRupees(form.annual_income);
  if (income === null || income <= 0) errors.annual_income = "Enter your yearly income in rupees, for example 9,00,000.";
  if (!form.employment_status) errors.employment_status = "Choose your employment status.";
  let tenure: number | null = null;
  if (isWorking(form.employment_status)) {
    tenure = wholeNumber(form.employment_tenure_years, 0, 60);
    if (tenure === null) errors.employment_tenure_years = "Enter whole years between 0 and 60.";
  }
  if (!form.housing_status) errors.housing_status = "Choose your housing situation.";
  const debt = parseRupees(form.monthly_debt);
  if (debt === null) errors.monthly_debt = "Enter an amount in rupees. Use 0 if you have none.";
  const utilisation = wholeNumber(form.credit_utilisation_pct, 0, 100);
  if (utilisation === null) errors.credit_utilisation_pct = "Enter a whole number from 0 to 100.";
  const accounts = wholeNumber(form.total_credit_accounts, 0, 99);
  if (accounts === null) errors.total_credit_accounts = "Enter a whole number from 0 to 99.";
  const history = wholeNumber(form.credit_history_years, 0, 65);
  if (history === null) errors.credit_history_years = "Enter whole years between 0 and 65.";
  const late = wholeNumber(form.delinquencies_2y, 0, 29);
  if (late === null) errors.delinquencies_2y = "Enter a whole number from 0 to 29.";

  if (Object.keys(errors).length) return { values: null, errors };
  return {
    values: {
      annual_income_paise: income as number,
      employment_status: form.employment_status,
      employment_tenure_years: tenure,
      housing_status: form.housing_status,
      monthly_debt_paise: debt as number,
      credit_utilisation_pct: utilisation as number,
      total_credit_accounts: accounts as number,
      credit_history_years: history as number,
      delinquencies_2y: late as number,
    },
    errors,
  };
}

const options = (labels: Record<string, string>) =>
  Object.entries(labels).map(([value, label]) => ({ value, label }));

export function FinancialFields({
  form,
  onChange,
  errors,
}: {
  form: FinancialForm;
  onChange: (form: FinancialForm) => void;
  errors: Partial<Record<keyof FinancialForm, string>>;
}) {
  const set = (key: keyof FinancialForm) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) =>
    onChange({ ...form, [key]: e.target.value });

  return (
    <div className="grid gap-x-8 gap-y-7 md:grid-cols-2">
      <MoneyField label="Annual income" value={form.annual_income} onChange={set("annual_income")}
        error={errors.annual_income} hint="Before tax, for the whole year." placeholder="9,00,000" />
      <MoneyField label="Existing monthly debt repayments" value={form.monthly_debt} onChange={set("monthly_debt")}
        error={errors.monthly_debt} placeholder="8,000"
        hint="EMIs and minimum card payments. Leave out rent and any home-loan EMI." />
      <SelectField label="Employment status" value={form.employment_status} onChange={set("employment_status")}
        error={errors.employment_status} options={options(EMPLOYMENT_LABEL)} placeholder="Choose one" />
      {isWorking(form.employment_status) && (
        <NumberField label="Years in your current work" value={form.employment_tenure_years}
          onChange={set("employment_tenure_years")} error={errors.employment_tenure_years} suffix="years"
          hint="Enter 0 if less than a year." />
      )}
      <SelectField label="Housing situation" value={form.housing_status} onChange={set("housing_status")}
        error={errors.housing_status} options={options(HOUSING_LABEL)} placeholder="Choose one" />
      <NumberField label="Credit card limit in use" value={form.credit_utilisation_pct}
        onChange={set("credit_utilisation_pct")} error={errors.credit_utilisation_pct} suffix="%"
        hint="Owing ₹30,000 on a combined limit of ₹1,00,000 is 30. Enter 0 if you have no cards." />
      <NumberField label="Credit accounts you have ever held" value={form.total_credit_accounts}
        onChange={set("total_credit_accounts")} error={errors.total_credit_accounts} suffix="accounts"
        hint="Cards and loans, open or closed." />
      <NumberField label="Years since your first credit account" value={form.credit_history_years}
        onChange={set("credit_history_years")} error={errors.credit_history_years} suffix="years" />
      <NumberField label="Late payments in the past two years" value={form.delinquencies_2y}
        onChange={set("delinquencies_2y")} error={errors.delinquencies_2y} suffix="times"
        hint="Payments that were 30 days or more overdue." />
    </div>
  );
}
