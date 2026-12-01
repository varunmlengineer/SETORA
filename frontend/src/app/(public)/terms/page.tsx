import type { Metadata } from "next";

export const metadata: Metadata = { title: "Terms and privacy notice" };

const TERMS = [
  ["This is a simulation", "Setora is an academic demonstration. Nothing you do here creates a loan, an investment, a debt or any other financial or legal obligation. No money is ever moved."],
  ["Use made-up figures if you prefer", "The platform never checks the financial details you enter. You are welcome to use invented numbers. Please do not enter anything you would not want your course team to see."],
  ["No financial advice", "Risk grades, probabilities and interest rates are produced by a teaching model and a fixed formula. They are illustrations, not advice, offers or guarantees."],
  ["Fair use", "Use your own account, do not try to access other people's records, and do not attempt to disrupt the service."],
  ["No warranty", "The prototype is provided as it is, for learning. It may be reset, changed or switched off at any time, and stored data may be deleted."],
];

const PRIVACY = [
  ["What is stored", "Your name, your email address, a one-way hash of your password (never the password itself), the financial details you declare, and the applications, allocations and simulated repayments you create."],
  ["What it is used for", "Only to run the demonstration: to log you in, assess applications, match capital and show you your own records."],
  ["Who can see it", "You see your own records. Investors see a loan's amount, risk information and anonymous ratios, never the borrower's name, email or income. Borrowers see investors only as reference codes. Whoever operates this installation can access its database."],
  ["What goes on the blockchain", "Only hashes of three kinds of event, on a local test network. No names, emails, amounts or documents are written on-chain."],
  ["Cookies", "One essential cookie keeps you logged in. It cannot be read by scripts on the page and is not used for tracking. There are no analytics or advertising cookies."],
  ["Deleting your data", "Ask whoever runs this installation of Setora (for a course project, your project team) to remove your account. Resetting the demo database removes everything."],
];

function Block({ title, items }: { title: string; items: string[][] }) {
  return (
    <section className="border-t border-line-strong pt-8">
      <h2 className="display mb-6 text-[clamp(24px,2.6vw,34px)]">{title}</h2>
      <dl className="flex flex-col">
        {items.map(([name, body]) => (
          <div key={name} className="grid gap-x-10 gap-y-1.5 border-b border-line py-5 md:grid-cols-[240px_1fr]">
            <dt className="text-[17px] font-semibold">{name}</dt>
            <dd className="m-0 max-w-[64ch] text-[16px] leading-[1.65] text-muted">{body}</dd>
          </div>
        ))}
      </dl>
    </section>
  );
}

export default function TermsPage() {
  return (
    <div className="gutter pb-[clamp(72px,9vw,128px)] pt-[clamp(56px,7vw,104px)]">
      <div className="wrap flex max-w-[980px] flex-col gap-[clamp(40px,5vw,64px)]">
        <header className="flex flex-col gap-6">
          <h1 className="display text-[clamp(36px,5vw,68px)] !leading-none">Terms and privacy notice</h1>
          <p className="lede max-w-[60ch]">
            Short and plain, because this is a prototype. By creating an account you agree to the terms below
            and to your data being handled as the privacy notice describes.
          </p>
        </header>
        <Block title="Terms of use" items={TERMS} />
        <Block title="Privacy notice" items={PRIVACY} />
      </div>
    </div>
  );
}
