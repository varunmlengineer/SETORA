import type { Metadata } from "next";
import Link from "next/link";
import { RegisterForm } from "@/components/forms/RegisterForm";

export const metadata: Metadata = { title: "Create your borrower account" };

export default function RegisterBorrowerPage() {
  return (
    <div className="w-full max-w-[480px]">
      <h1 className="display text-[clamp(32px,4.4vw,52px)] !leading-none">Create your borrower account</h1>
      <p className="mb-10 mt-4 text-[16.5px] leading-relaxed text-muted">Next you will add a few financial details, then you can apply for a simulated loan.</p>
      <RegisterForm role="BORROWER" />
      <p className="mt-10 flex flex-wrap gap-x-6 gap-y-2 border-t border-line pt-6 text-[15.5px] text-muted">
        <Link href="/login" className="font-medium text-ivory underline decoration-line-strong underline-offset-4 hover:text-lime">
          Log in to an existing account
        </Link>
        <Link href="/register/investor" className="underline decoration-line-strong underline-offset-4 hover:text-lime">
          Register as an investor instead
        </Link>
      </p>
    </div>
  );
}
