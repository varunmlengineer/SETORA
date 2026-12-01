"use client";

import { useEffect, useState, type FormEvent } from "react";
import {
  EMPTY_FINANCIALS, FinancialFields, financialFormFrom, parseFinancials, type FinancialForm,
} from "@/components/forms/FinancialFields";
import { Button, Loading, Notice, PageHeader } from "@/components/ui";
import { api, ApiError } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import type { FinancialDetails } from "@/lib/types";

export default function BorrowerProfilePage() {
  const { user, refresh } = useAuth();
  const [form, setForm] = useState<FinancialForm>(EMPTY_FINANCIALS);
  const [errors, setErrors] = useState<Partial<Record<keyof FinancialForm, string>>>({});
  const [exists, setExists] = useState<boolean | null>(null);
  const [failure, setFailure] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    api<FinancialDetails>("/api/borrower/profile")
      .then((profile) => { setForm(financialFormFrom(profile)); setExists(true); })
      .catch((error: ApiError) => { if (error.status === 404) setExists(false); else setFailure(error.message); });
  }, []);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setSaved(false);
    setFailure(null);
    const parsed = parseFinancials(form);
    setErrors(parsed.errors);
    if (!parsed.values) return;
    setSaving(true);
    try {
      await api("/api/borrower/profile", { method: "PUT", body: parsed.values });
      if (!exists) {
        await refresh();
        window.location.assign("/borrower/dashboard"); // first time: on to the dashboard
        return;
      }
      setSaved(true);
    } catch (caught) {
      setFailure((caught as ApiError).message);
    } finally {
      setSaving(false);
    }
  }

  const firstTime = exists === false;
  return (
    <>
      <PageHeader
        title={firstTime ? "Complete your borrower profile" : "Borrower profile"}
        intro={
          firstTime
            ? `Welcome${user ? `, ${user.full_name.split(" ")[0]}` : ""}. These details are what the risk model uses. They are self-declared and never verified, so made-up figures are fine for a demonstration.`
            : "These figures are copied into each new application, where you can still adjust them."
        }
      />
      {exists === null && !failure ? (
        <Loading label="Loading your profile" />
      ) : (
        <form onSubmit={submit} noValidate className="flex max-w-[860px] flex-col gap-9">
          {failure && <Notice tone="error" title="Could not save your profile">{failure}</Notice>}
          {saved && <Notice tone="success" title="Profile saved" />}
          <FinancialFields form={form} onChange={setForm} errors={errors} />
          <Button type="submit" loading={saving} variant="ivory" className="self-start px-8">
            {firstTime ? "Save and continue" : "Save changes"}
          </Button>
        </form>
      )}
    </>
  );
}
