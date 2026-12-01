import Link from "next/link";
import { Logo } from "@/components/Logo";

export const DISCLAIMER =
  "Setora is an academic research and demonstration prototype. All loan applications, risk estimates, " +
  "interest rates, allocations and funding activities are simulated. The platform does not facilitate " +
  "actual lending, investment, payments or financial settlement. Risk estimates are not guarantees of repayment.";

const EXPLORE = [
  { href: "/", label: "Home" },
  { href: "/about", label: "About" },
  { href: "/how-it-works", label: "How It Works" },
  { href: "/terms", label: "Terms and privacy" },
];
const START = [
  { href: "/register/borrower", label: "Borrower registration" },
  { href: "/register/investor", label: "Investor registration" },
  { href: "/login", label: "Log In" },
];

function Column({ title, links }: { title: string; links: { href: string; label: string }[] }) {
  return (
    <div className="flex flex-col items-start">
      <span className="meta mb-1.5">{title}</span>
      {links.map((link) => (
        <Link key={link.href} href={link.href} className="flex min-h-[44px] items-center hover:text-lime">
          {link.label}
        </Link>
      ))}
    </div>
  );
}

export function SiteFooter() {
  return (
    <footer className="gutter border-t border-forest pb-8 pt-[clamp(48px,6vw,80px)]">
      <div className="wrap flex flex-col gap-[clamp(36px,4vw,56px)]">
        <div className="flex flex-wrap justify-between gap-x-[clamp(40px,6vw,96px)] gap-y-10">
          <div className="flex flex-[1_1_300px] flex-col items-start gap-[22px]">
            <Logo className="h-[34px] w-auto" />
            <p className="display text-[20px] !leading-[1.2] !tracking-normal">
              Capital, connected.
              <br />
              Risk, made transparent.
            </p>
          </div>
          <nav aria-label="Footer" className="flex flex-wrap gap-x-[clamp(40px,6vw,96px)] gap-y-8 text-[15.5px]">
            <Column title="Explore" links={EXPLORE} />
            <Column title="Get started" links={START} />
          </nav>
        </div>
        <div className="flex flex-wrap items-start gap-x-10 gap-y-3 border-t border-line pt-7">
          <span className="flex items-center gap-2.5 font-mono text-[12.5px] leading-[1.75] text-orange">
            <span className="h-2 w-2 flex-none rounded-full bg-orange" />
            Disclaimer
          </span>
          <p className="max-w-[62em] flex-[1_1_480px] text-[14.5px] leading-[1.6] text-muted">{DISCLAIMER}</p>
        </div>
        <div className="meta flex flex-wrap justify-between gap-x-6 gap-y-2 !text-[12px]">
          <span>Hybrid Algorithmic P2P Credit &amp; Liquidity Engine</span>
          <span>Academic prototype</span>
        </div>
      </div>
    </footer>
  );
}
