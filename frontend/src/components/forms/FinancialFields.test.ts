import { describe, expect, it } from "vitest";
import { EMPTY_FINANCIALS, financialFormFrom, parseFinancials, type FinancialForm } from "./FinancialFields";

const VALID: FinancialForm = {
  annual_income: "9,00,000",
  employment_status: "EMPLOYED",
  employment_tenure_years: "4",
  housing_status: "RENT",
  monthly_debt: "8,000",
  credit_utilisation_pct: "35",
  total_credit_accounts: "6",
  credit_history_years: "8",
  delinquencies_2y: "0",
};

const errorsFor = (changes: Partial<FinancialForm>) => parseFinancials({ ...VALID, ...changes }).errors;

describe("parseFinancials", () => {
  it("turns a valid form into API values in paise", () => {
    const { values, errors } = parseFinancials(VALID);
    expect(errors).toEqual({});
    expect(values).toEqual({
      annual_income_paise: 90000000,
      employment_status: "EMPLOYED",
      employment_tenure_years: 4,
      housing_status: "RENT",
      monthly_debt_paise: 800000,
      credit_utilisation_pct: 35,
      total_credit_accounts: 6,
      credit_history_years: 8,
      delinquencies_2y: 0,
    });
  });

  it("reports every missing field of an empty form and returns no values", () => {
    const { values, errors } = parseFinancials(EMPTY_FINANCIALS);
    expect(values).toBeNull();
    expect(Object.keys(errors).sort()).toEqual([
      "annual_income",
      "credit_history_years",
      "credit_utilisation_pct",
      "delinquencies_2y",
      "employment_status",
      "housing_status",
      "monthly_debt",
      "total_credit_accounts",
    ]);
  });

  it("requires a positive income", () => {
    expect(errorsFor({ annual_income: "0" }).annual_income).toBeDefined();
    expect(errorsFor({ annual_income: "nine lakh" }).annual_income).toBeDefined();
    expect(errorsFor({ annual_income: "₹9,00,000" })).toEqual({});
  });

  it("accepts zero monthly debt but not a blank one", () => {
    expect(parseFinancials({ ...VALID, monthly_debt: "0" }).values?.monthly_debt_paise).toBe(0);
    expect(errorsFor({ monthly_debt: "" }).monthly_debt).toBeDefined();
  });

  it("asks for years in work only from people who are working", () => {
    expect(errorsFor({ employment_tenure_years: "" }).employment_tenure_years).toBeDefined();
    expect(errorsFor({ employment_status: "SELF_EMPLOYED", employment_tenure_years: "" }).employment_tenure_years).toBeDefined();
    expect(errorsFor({ employment_tenure_years: "61" }).employment_tenure_years).toBeDefined();
    expect(errorsFor({ employment_tenure_years: "0" })).toEqual({});
  });

  it("drops a leftover tenure when the person is not working", () => {
    for (const status of ["UNEMPLOYED", "STUDENT", "RETIRED"]) {
      const { values, errors } = parseFinancials({ ...VALID, employment_status: status, employment_tenure_years: "7" });
      expect(errors).toEqual({});
      expect(values?.employment_tenure_years).toBeNull();
    }
  });

  it("only accepts whole numbers inside each field's range", () => {
    expect(errorsFor({ credit_utilisation_pct: "101" }).credit_utilisation_pct).toBeDefined();
    expect(errorsFor({ credit_utilisation_pct: "35.5" }).credit_utilisation_pct).toBeDefined();
    expect(errorsFor({ credit_utilisation_pct: "-1" }).credit_utilisation_pct).toBeDefined();
    expect(errorsFor({ credit_utilisation_pct: "100" })).toEqual({});
    expect(errorsFor({ total_credit_accounts: "100" }).total_credit_accounts).toBeDefined();
    expect(errorsFor({ credit_history_years: "66" }).credit_history_years).toBeDefined();
    expect(errorsFor({ delinquencies_2y: "30" }).delinquencies_2y).toBeDefined();
    expect(errorsFor({ delinquencies_2y: "29" })).toEqual({});
  });

  it("tolerates spaces around whole numbers", () => {
    expect(parseFinancials({ ...VALID, total_credit_accounts: " 6 " }).values?.total_credit_accounts).toBe(6);
  });

  it("round-trips saved details back through the form", () => {
    const { values } = parseFinancials(VALID);
    expect(parseFinancials(financialFormFrom(values!)).values).toEqual(values);
  });
});
