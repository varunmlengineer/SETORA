import Link from "next/link";
import { Logo } from "@/components/Logo";

/** Focused layout for login and registration: the form, the logo, and one quiet orbit. */
export default function AuthLayout({ children }: { children: React.ReactNode }) {
  return (
    <div className="relative flex min-h-screen flex-col overflow-hidden">
      <svg viewBox="0 0 600 600" fill="none" aria-hidden="true"
        className="pointer-events-none absolute -right-[180px] -top-[160px] hidden h-[640px] w-[640px] md:block">
        <circle cx="300" cy="300" r="292" stroke="#232D27" strokeDasharray="2 7" />
        <circle cx="300" cy="300" r="222" stroke="#3B4A40" />
        <circle cx="300" cy="300" r="150" stroke="#232D27" />
        <circle cx="143" cy="457" r="5.5" fill="#D7FF78" />
        <circle cx="143" cy="457" r="12" stroke="#D7FF78" opacity="0.45" />
        <circle cx="94" cy="507" r="3.2" fill="#F4F2EA" />
        <path d="M143 457L94 507" stroke="#F4F2EA" strokeWidth="0.8" opacity="0.4" />
      </svg>
      <header className="gutter relative flex min-h-[80px] items-center justify-between">
        <Link href="/" aria-label="Setora home" className="flex min-h-[44px] items-center">
          <Logo className="h-[30px] w-auto" />
        </Link>
        <Link href="/" className="flex min-h-[44px] items-center text-[15px] text-muted hover:text-lime">
          Back to home
        </Link>
      </header>
      <main className="gutter relative flex flex-1 flex-col justify-center pb-16 pt-6">{children}</main>
      <footer className="gutter relative pb-6 text-[13.5px] leading-relaxed text-dim">
        Academic prototype. Everything on Setora is simulated; no real money is involved.
      </footer>
    </div>
  );
}
