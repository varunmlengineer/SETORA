import type { Metadata } from "next";
import Link from "next/link";
import { LogoMark } from "@/components/Logo";
import { Arrow } from "@/components/ui";

export const metadata: Metadata = { title: "Get started" };

const ROLES = [
  {
    href: "/register/borrower",
    title: "I want to borrow",
    body: "Explore a structured borrowing experience with transparent risk assessment and funding visibility.",
    cta: "Continue as Borrower",
    emphasis: "ivory" as const,
    button: "bg-ivory",
    border: "hover:border-ivory",
  },
  {
    href: "/register/investor",
    title: "I want to invest",
    body: "Explore loan opportunities and understand how investor capital can be allocated.",
    cta: "Continue as Investor",
    emphasis: "lime" as const,
    button: "bg-lime",
    border: "hover:border-lime",
  },
];

export default function RoleSelectionPage() {
  return (
    <div className="w-full max-w-[980px]">
      <h1 className="display text-[clamp(36px,5vw,60px)] !leading-none">How would you like to use Setora?</h1>
      <p className="mb-10 mt-4 max-w-[52ch] text-[17px] text-muted">
        Choose one. Borrower and investor accounts are separate, and the choice cannot be changed later.
      </p>
      <div className="grid gap-5 md:grid-cols-2">
        {ROLES.map((role) => (
          <Link key={role.href} href={role.href}
            className={`group flex flex-col items-start gap-5 rounded-[36px_0_36px_0] border border-line-strong bg-charcoal p-[clamp(24px,3.5vw,44px)] transition-colors ${role.border}`}>
            <LogoMark emphasis={role.emphasis} className="h-[48px] w-[53px]" />
            <h2 className="display text-[clamp(26px,2.8vw,36px)]">{role.title}</h2>
            <p className="max-w-[34ch] text-[16.5px] leading-[1.6] text-muted">{role.body}</p>
            <span className={`mt-auto inline-flex min-h-[52px] items-center gap-3 rounded-cut px-6 font-semibold text-ink ${role.button}`}>
              {role.cta}
              <Arrow />
            </span>
          </Link>
        ))}
      </div>
      <p className="mt-10 border-t border-line pt-6 text-[15.5px] text-muted">
        Already have an account?{" "}
        <Link href="/login" className="font-medium text-ivory underline decoration-line-strong underline-offset-4 hover:text-lime">
          Log in
        </Link>
      </p>
    </div>
  );
}
