"use client";

import Link from "next/link";
import { Suspense, useState, type FormEvent } from "react";
import { useSearchParams } from "next/navigation";
import { Button, Notice } from "@/components/ui";
import { PasswordField, TextField } from "@/components/ui/fields";
import { api, ApiError } from "@/lib/api";
import { dashboardFor, profilePathFor } from "@/lib/auth";
import type { User } from "@/lib/types";

const EMAIL = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

function LoginForm() {
  const params = useSearchParams();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [errors, setErrors] = useState<{ email?: string; password?: string }>({});
  const [failure, setFailure] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function submit(event: FormEvent) {
    event.preventDefault();
    const found: typeof errors = {};
    if (!EMAIL.test(email.trim())) found.email = "Enter a valid email address.";
    if (!password) found.password = "Enter your password.";
    setErrors(found);
    setFailure(null);
    if (Object.keys(found).length) return;

    setLoading(true);
    try {
      const { user } = await api<{ user: User }>("/api/auth/login", {
        method: "POST",
        body: { email: email.trim(), password },
        redirectOn401: false,
      });
      // Only follow ?next= when it points inside this user's own area.
      const next = params.get("next");
      const area = user.role === "BORROWER" ? "/borrower/" : "/investor/";
      const target = next && next.startsWith(area)
        ? next
        : user.profile_completed ? dashboardFor(user.role) : profilePathFor(user.role);
      window.location.assign(target); // full load so the server sees the new session cookie
    } catch (caught) {
      const error = caught as ApiError;
      setFailure(
        error.code === "invalid_credentials"
          ? "The email or password is incorrect. Check both and try again."
          : error.message
      );
      setLoading(false);
    }
  }

  return (
    <form onSubmit={submit} noValidate className="flex flex-col gap-6">
      {failure && <Notice tone="error" title="Could not log in">{failure}</Notice>}
      <TextField label="Email address" type="email" name="email" autoComplete="email" value={email}
        onChange={(e) => setEmail(e.target.value)} error={errors.email} />
      <PasswordField label="Password" name="password" autoComplete="current-password" value={password}
        onChange={(e) => setPassword(e.target.value)} error={errors.password} />
      <Button type="submit" loading={loading} className="mt-2 self-start px-8">
        {loading ? "Logging in" : "Log in"}
      </Button>
    </form>
  );
}

export default function LoginPage() {
  return (
    <div className="w-full max-w-[460px]">
      <h1 className="display text-[clamp(40px,5.5vw,64px)] !leading-none">Welcome back.</h1>
      <p className="mb-10 mt-4 text-[17px] text-muted">Continue where your financial journey begins.</p>
      <Suspense>
        <LoginForm />
      </Suspense>
      <p className="mt-10 border-t border-line pt-6 text-[15.5px] text-muted">
        New to Setora?{" "}
        <Link href="/register" className="font-medium text-ivory underline decoration-line-strong underline-offset-4 hover:text-lime">
          Create an account
        </Link>
      </p>
    </div>
  );
}
