import type { Metadata } from "next";
import { ButtonLink } from "@/components/ui";

export const metadata: Metadata = { title: "About" };

const IDEAS = [
  ["Capital should be connected intelligently.", "A loan request is spread across several investors by a rule anyone can read, instead of a decision nobody can see."],
  ["Risk should be assessed transparently.", "Every assessment shows the estimate, the grade it falls into, how the rate was built and which inputs moved the estimate."],
  ["Financial allocation should be explainable.", "Each allocation can be traced to a matching run, and key events leave a record whose integrity can be checked."],
];

const NOT = [
  "No real money is transferred, invested, lent or repaid. Every amount is a simulation.",
  "There are no payment gateways, bank connections or settlement of any kind.",
  "Setora is not approved or regulated by the RBI or any other authority, and does not claim compliance with lending regulations.",
  "The risk model is a teaching model trained on historical US loans. It is not a production credit score.",
  "Model outputs are estimates. They are never guarantees of repayment or of investment performance.",
  "The blockchain is a local test network used only for audit hashes. No personal or financial data is stored on it.",
];

const PARTS = [
  ["Risk assessment", "A gradient-boosted model, compared against a logistic regression baseline, estimates the probability of default from ten unit-free inputs. Its results on unseen loans are published on the How It Works page."],
  ["Matching engine", "A deterministic greedy rule allocates investor capital in whole paise inside one database transaction, so a loan can never be overfunded and no rupee is used twice."],
  ["Audit trail", "Hashes of three kinds of event are written to a small contract by a background worker. An event is only shown as confirmed after its receipt has been read back."],
];

export default function AboutPage() {
  return (
    <>
      <section className="gutter pb-[clamp(56px,7vw,104px)] pt-[clamp(56px,7vw,104px)]">
        <div className="wrap flex flex-col gap-[clamp(32px,4vw,56px)]">
          <h1 className="display max-w-[12em] text-[clamp(40px,6vw,88px)] !leading-[0.98]">
            Every point has a story. Every connection has a purpose.
          </h1>
          <div className="grid gap-x-[clamp(32px,5vw,80px)] gap-y-6 border-t border-line pt-[clamp(28px,3.5vw,48px)] md:grid-cols-2">
            <p className="lede !text-ivory">
              A borrower has an ambition. An investor has capital. Between them lies an opportunity waiting to
              take shape.
            </p>
            <div className="lede flex flex-col gap-5">
              <p>
                We believe finance is fundamentally about connections — connecting those who seek capital with
                those who have it, through decisions that can be understood and records that can be verified.
              </p>
              <p>
                Inspired by the idea of independent points forming a greater network, Setora brings together risk
                intelligence, algorithmic allocation, and transparency.
              </p>
              <p className="!text-ivory">
                Because progress is not simply about moving capital. It&apos;s about connecting it with purpose.
              </p>
            </div>
          </div>
        </div>
      </section>

      <section className="gutter border-y border-forest bg-charcoal py-[clamp(56px,7vw,104px)]">
        <div className="wrap flex flex-col gap-[clamp(32px,4vw,56px)]">
          <h2 className="display text-[clamp(28px,3.6vw,52px)]">What the project stands for</h2>
          <div className="grid gap-x-[clamp(28px,3.5vw,56px)] gap-y-10 md:grid-cols-3">
            {IDEAS.map(([title, body]) => (
              <div key={title} className="flex flex-col gap-4 border-t border-line-strong pt-6">
                <h3 className="display text-[clamp(20px,1.8vw,25px)] !leading-[1.15] !tracking-normal">{title}</h3>
                <p className="text-[16.5px] leading-[1.6] text-muted">{body}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      <section className="gutter py-[clamp(56px,7vw,104px)]">
        <div className="wrap grid gap-x-[clamp(40px,6vw,96px)] gap-y-12 lg:grid-cols-2">
          <div className="flex flex-col gap-6">
            <h2 className="display text-[clamp(28px,3.6vw,52px)]">What Setora is</h2>
            <p className="lede">
              An academic Software Engineering project by a university Computer Science team: a working
              prototype of a peer-to-peer lending platform, built to show how risk estimation, capital
              allocation and audit records can fit together in one explainable system.
            </p>
            <ul className="flex list-none flex-col p-0">
              {PARTS.map(([name, body]) => (
                <li key={name} className="flex flex-col gap-1.5 border-t border-line py-5">
                  <span className="text-[18px] font-semibold">{name}</span>
                  <span className="text-[16px] leading-[1.6] text-muted">{body}</span>
                </li>
              ))}
            </ul>
          </div>
          <div className="flex flex-col gap-6">
            <h2 className="display text-[clamp(28px,3.6vw,52px)]">What it is not</h2>
            <p className="lede">The limits matter as much as the features, so here they are in plain words.</p>
            <ul className="flex list-none flex-col p-0 text-[16px] leading-[1.6]">
              {NOT.map((item) => (
                <li key={item} className="flex gap-3.5 border-t border-line py-4 text-muted">
                  <span className="mt-[10px] h-1.5 w-1.5 flex-none bg-orange" />
                  {item}
                </li>
              ))}
            </ul>
          </div>
        </div>
      </section>

      <section className="gutter bg-ivory py-[clamp(56px,7vw,104px)] text-ink">
        <div className="wrap flex flex-wrap items-end justify-between gap-x-16 gap-y-8">
          <p className="display max-w-[16em] text-[clamp(28px,3.6vw,52px)]">
            Clarity is not an extra feature. It is the foundation.
          </p>
          <ButtonLink href="/how-it-works" className="!bg-ink !text-ivory hover:!bg-forest">
            See how it works
          </ButtonLink>
        </div>
      </section>
    </>
  );
}
