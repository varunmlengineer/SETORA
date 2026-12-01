"use client";

import Link from "next/link";
import { useState, type FormEvent } from "react";
import { Button, Notice } from "@/components/ui";
import { Checkbox, PasswordField, TextField } from "@/components/ui/fields";
import { api, ApiError } from "@/lib/api";
import { profilePathFor } from "@/lib/auth";
import type { Role, User } from "@/lib/types";

const EMAIL = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

type Errors = Partial<Record<"full_name" | "email" | "password" | "confirm" | "accept_terms", string>>;

/** The same rules the API enforces, checked first in the browser for quicker feedback. */
export function validateRegistration(values: {
  full_name: string; email: string; password: string; confirm: string; accept_terms: boolean;
}): Errors {
  const errors: Errors = {};
  if (values.full_name.trim().length < 2) errors.full_name = "Enter your full name.";
  if (!EMAIL.test(values.email.trim())) errors.email = "Enter a valid email address.";
  if (values.password.length < 8) errors.password = "Use at least 8 characters.";
  else if (!/[A-Za-z]/.test(values.password) || !/\d/.test(values.password))
    errors.password = "Include at least one letter and one number.";
  if (values.confirm !== values.password) errors.confirm = "The two passwords do not match.";
  if (!values.accept_terms) errors.accept_terms = "Please accept the terms and privacy notice to continue.";
  return errors;
}

export function RegisterForm({ role }: { role: Role }) {
  const [values, setValues] = useState({ full_name: "", email: "", password: "", confirm: "", accept_terms: false });
  const [errors, setErrors] = useState<Errors>({});
  const [failure, setFailure] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const set = (key: keyof typeof values) => (e: React.ChangeEvent<HTMLInputElement>) =>
    setValues((v) => ({ ...v, [key]: e.target.type === "checkbox" ? e.target.checked : e.target.value }));

  async function submit(event: FormEvent) {
    event.preventDefault();
    const found = validateRegistration(values);
    setErrors(found);
    setFailure(null);
    if (Object.keys(found).length) return;

    setLoading(true);
    try {
      const { user } = await api<{ user: User }>("/api/auth/register", {
        method: "POST",
        body: {
          full_name: values.full_name.trim(),
          email: values.email.trim(),
          password: values.password,
          role, // fixed by the page, and enforced by the API from then on
          accept_terms: values.accept_terms,
        },
        redirectOn401: false,
      });
      window.location.assign(profilePathFor(user.role));
    } catch (caught) {
      const error = caught as ApiError;
      if (error.code === "email_already_registered") {
        setErrors({ email: "An account with this email already exists. Log in instead." });
      } else if (error.status === 422) {
        setErrors(error.fields as Errors);
        setFailure("Please check the highlighted fields.");
      } else {
        setFailure(error.message);
      }
      setLoading(false);
    }
  }

  return (
    <form onSubmit={submit} noValidate className="flex flex-col gap-6">
      {failure && <Notice tone="error" title="Could not create the account">{failure}</Notice>}
      <TextField label="Full name" name="full_name" autoComplete="name" value={values.full_name}
        onChange={set("full_name")} error={errors.full_name} />
      <TextField label="Email" type="email" name="email" autoComplete="email" value={values.email}
        onChange={set("email")} error={errors.email} />
      <PasswordField label="Password" name="password" autoComplete="new-password" value={values.password}
        onChange={set("password")} error={errors.password}
        hint="At least 8 characters, with a letter and a number." />
      <PasswordField label="Confirm password" name="confirm" autoComplete="new-password" value={values.confirm}
        onChange={set("confirm")} error={errors.confirm} />
      <Checkbox checked={values.accept_terms} onChange={set("accept_terms")} error={errors.accept_terms}>
        I have read and accept the{" "}
        <Link href="/terms" target="_blank" className="text-ivory underline decoration-line-strong underline-offset-4 hover:text-lime">
          terms and privacy notice
        </Link>
        . I understand that Setora is a simulation and involves no real money.
      </Checkbox>
      <Button type="submit" loading={loading} variant={role === "BORROWER" ? "ivory" : "primary"} className="mt-2 self-start px-8">
        {loading ? "Creating account" : "Create account"}
      </Button>
    </form>
  );
}
