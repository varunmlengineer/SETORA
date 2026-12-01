"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { Logo } from "@/components/Logo";
import { dashboardFor, useAuth } from "@/lib/auth";

const NAV = [
  { href: "/", label: "Home" },
  { href: "/how-it-works", label: "How It Works" },
  { href: "/#borrowers", label: "For Borrowers" },
  { href: "/#investors", label: "For Investors" },
  { href: "/about", label: "About" },
];

export function SiteHeader() {
  const pathname = usePathname();
  const { user } = useAuth();
  const current = (href: string) => href === pathname;

  return (
    <header className="gutter sticky top-0 z-30 border-b border-forest bg-ink/95 backdrop-blur">
      <div className="wrap flex min-h-[80px] items-center justify-between gap-5">
        <div className="flex items-center gap-[18px]">
          <Link href="/" aria-label="Setora home" className="flex min-h-[44px] items-center">
            <Logo className="h-[clamp(26px,2.4vw,34px)] w-auto" />
          </Link>
          <span className="hidden items-center gap-[18px] xl:flex">
            <span className="h-[30px] w-px bg-lime" />
            <span className="font-mono text-[10.5px] leading-[1.5] tracking-[0.16em] text-[#A9B0A6]">
              ALGORITHMIC
              <br />
              P2P FINANCE
            </span>
          </span>
        </div>

        <nav aria-label="Primary" className="hidden items-center gap-[clamp(18px,2.4vw,36px)] whitespace-nowrap text-[15px] lg:flex">
          {NAV.map((item) => (
            <Link key={item.href} href={item.href} aria-current={current(item.href) ? "page" : undefined}
              className={`flex min-h-[44px] items-center border-y border-transparent hover:text-lime ${
                current(item.href) ? "border-b-lime" : ""}`}>
              {item.label}
            </Link>
          ))}
        </nav>

        <div className="flex items-center gap-3">
          {user ? (
            <Link href={dashboardFor(user.role)}
              className="inline-flex min-h-[44px] items-center whitespace-nowrap rounded-cut bg-lime px-5 text-[15px] font-semibold text-ink hover:bg-ivory">
              Go to dashboard
            </Link>
          ) : (
            <>
              <Link href="/login" className="hidden min-h-[44px] items-center whitespace-nowrap px-3.5 text-[15px] hover:text-lime lg:flex">
                Log In
              </Link>
              <Link href="/register"
                className="inline-flex min-h-[44px] items-center whitespace-nowrap rounded-cut bg-lime px-5 text-[15px] font-semibold text-ink hover:bg-ivory">
                Get Started
              </Link>
            </>
          )}
          <details className="group lg:hidden">
            <summary aria-label="Menu"
              className="flex h-11 w-11 cursor-pointer list-none items-center justify-center rounded-cut border border-line-strong [&::-webkit-details-marker]:hidden">
              <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" aria-hidden="true">
                <path d="M4 8h16M4 16h16" />
              </svg>
            </summary>
            <nav aria-label="Menu" className="gutter absolute inset-x-0 top-full flex flex-col border-y border-forest bg-ink pb-4 text-[17px]">
              {NAV.map((item) => (
                <Link key={item.href} href={item.href} className="flex min-h-[52px] items-center border-b border-forest">
                  {item.label}
                </Link>
              ))}
              {!user && (
                <Link href="/login" className="flex min-h-[52px] items-center">
                  Log In
                </Link>
              )}
            </nav>
          </details>
        </div>
      </div>
    </header>
  );
}
