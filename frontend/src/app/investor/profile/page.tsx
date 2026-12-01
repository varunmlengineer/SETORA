"use client";

import { useEffect, useState, type FormEvent } from "react";
import { Button, Facts, Loading, Notice, PageHeader, Section } from "@/components/ui";
import { Choice, MoneyField, SelectField } from "@/components/ui/fields";
import { api, ApiError } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { formatINR, formatPct, parseRupees, rupeesInput } from "@/lib/money";
import type { Grade, InvestorProfile, Policy } from "@/lib/types";
import { useApi } from "@/lib/useApi";

type Errors = Partial<Record<"capital" | "grade" | "cap", string>>;

export default function InvestorProfilePage() {
  const { user, refresh } = useAuth();
  const { data: policy } = useApi<Policy>("/api/meta/policy");
  const [profile, setProfile] = useState<InvestorProfile | null>(null);
  const [exists, setExists] = useState<boolean | null>(null);
  const [capital, setCapital] = useState("");
  const [grade, setGrade] = useState("");
  const [cap, setCap] = useState("");
  const [auto, setAuto] = useState<"on" | "off">("on");
  const [errors, setErrors] = useState<Errors>({});
  const [failure, setFailure] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);
  const [saving, setSaving] = useState(false);

  function show(loaded: InvestorProfile) {
    setProfile(loaded);
    setCapital(rupeesInput(loaded.available_capital_paise));
    setGrade(loaded.max_risk_grade);
    setCap(rupeesInput(loaded.max_allocation_per_loan_paise));
    setAuto(loaded.auto_allocate ? "on" : "off");
  }

  useEffect(() => {
    api<InvestorProfile>("/api/investor/profile")
      .then((loaded) => { show(loaded); setExists(true); })
      .catch((error: ApiError) => { if (error.status === 404) setExists(false); else setFailure(error.message); });
  }, []);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setSaved(false);
    setFailure(null);
    const limits = policy?.investor_limits;
    const capitalPaise = parseRupees(capital);
    const capPaise = parseRupees(cap);
    const found: Errors = {};
    if (capitalPaise === null || capitalPaise < 0) found.capital = "Enter an amount in rupees, for example 2,00,000.";
    else if (limits && capitalPaise > limits.max_simulated_capital_paise)
      found.capital = `Enter at most ${formatINR(limits.max_simulated_capital_paise)}.`;
    if (!grade) found.grade = "Choose the riskiest grade you accept.";
    if (capPaise === null || capPaise <= 0) found.cap = "Enter an amount in rupees, for example 50,000.";
    else if (limits && capPaise < limits.min_allocation_cap_paise)
      found.cap = `Enter at least ${formatINR(limits.min_allocation_cap_paise)}.`;
    else if (limits && capPaise > limits.max_simulated_capital_paise)
      found.cap = `Enter at most ${formatINR(limits.max_simulated_capital_paise)}.`;
    setErrors(found);
    if (Object.keys(found).length) return;

    setSaving(true);
    try {
      const updated = await api<InvestorProfile>("/api/investor/profile", {
        method: "PUT",
        body: {
          available_capital_paise: capitalPaise,
          max_risk_grade: grade,
          max_allocation_per_loan_paise: capPaise,
          auto_allocate: auto === "on",
        },
      });
      if (!exists) {
        await refresh();
        window.location.assign("/investor/dashboard"); // first time: on to the dashboard
        return;
      }
      show(updated);
      setSaved(true);
    } catch (caught) {
      const error = caught as ApiError;
      if (error.status === 422) {
        const fields = error.fields;
        setErrors({ capital: fields.available_capital_paise, grade: fields.max_risk_grade, cap: fields.max_allocation_per_loan_paise });
        setFailure("Please check the highlighted fields.");
      } else setFailure(error.message);
    } finally {
      setSaving(false);
    }
  }

  const firstTime = exists === false;
  const gradeOptions = (policy?.grades ?? []).map((g) => ({
    value: g.grade as string,
    label: `${g.grade} and safer (estimated default below ${formatPct(g.pd_to, 0)})`,
  }));
  if (gradeOptions.length) gradeOptions[gradeOptions.length - 1].label = "F and safer (every listed loan)";

  return (
    <>
      <PageHeader
        title={firstTime ? "Set up your investor profile" : "Investor profile"}
        intro={
          firstTime
            ? `Welcome${user ? `, ${user.full_name.split(" ")[0]}` : ""}. Set the simulated capital you want to work with and the limits the matching engine must respect.`
            : "Your simulated capital and the limits the matching engine respects when it allocates it."
        }
      />
      {exists === null && !failure ? (
        <Loading label="Loading your profile" />
      ) : (
        <div className="grid gap-x-14 gap-y-12 xl:grid-cols-[minmax(0,1fr)_320px]">
          <form onSubmit={submit} noValidate className="flex min-w-0 max-w-[720px] flex-col gap-10">
            {failure && <Notice tone="error" title="Could not save your profile">{failure}</Notice>}
            {saved && <Notice tone="success" title="Profile saved" />}
            <Section title="Capital">
              <div className="grid gap-x-8 gap-y-7 md:grid-cols-2">
                <MoneyField label="Available simulated capital" value={capital} onChange={(e) => setCapital(e.target.value)}
                  error={errors.capital} placeholder="2,00,000"
                  hint="A pretend figure for the simulation. No money is deposited or held." />
              </div>
            </Section>
            <Section title="Limits">
              <div className="grid gap-x-8 gap-y-7 md:grid-cols-2">
                <SelectField label="Riskiest grade you accept" value={grade} onChange={(e) => setGrade(e.target.value as Grade)}
                  error={errors.grade} placeholder="Choose a grade" options={gradeOptions}
                  hint="Loans with a riskier grade are never allocated to you." />
                <MoneyField label="Most to put into any one loan" value={cap} onChange={(e) => setCap(e.target.value)}
                  error={errors.cap} placeholder="50,000"
                  hint="Spreads your capital across loans instead of concentrating it." />
                <div className="md:col-span-2">
                  <Choice label="Automatic allocation" value={auto} onChange={setAuto}
                    options={[{ value: "on", label: "On" }, { value: "off", label: "Off" }]}
                    hint={auto === "on"
                      ? "The engine includes you in every loan that fits your limits."
                      : "You take part only in loans you ask to join from the marketplace."} />
                </div>
              </div>
            </Section>
            <Button type="submit" loading={saving} variant="ivory" className="self-start px-8">
              {firstTime ? "Save and continue" : "Save changes"}
            </Button>
          </form>

          {profile && (
            <aside className="xl:sticky xl:top-10 xl:self-start">
              <div className="border border-line bg-charcoal p-6">
                <h2 className="text-[17px] font-semibold">Capital position</h2>
                <div className="mt-2">
                  <Facts rows={[
                    ["Available", formatINR(profile.available_capital_paise)],
                    ["Allocated to loans", formatINR(profile.allocated_capital_paise)],
                    ["Total", formatINR(profile.total_capital_paise)],
                  ]} />
                </div>
                <p className="mt-4 text-[13.5px] leading-relaxed text-dim">
                  Changing available capital does not touch capital that is already allocated.
                </p>
              </div>
            </aside>
          )}
        </div>
      )}
    </>
  );
}
