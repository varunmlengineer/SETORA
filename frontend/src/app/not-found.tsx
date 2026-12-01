import { ButtonLink } from "@/components/ui";
import { Logo } from "@/components/Logo";

export default function NotFound() {
  return (
    <main className="gutter flex min-h-screen flex-col items-start justify-center gap-8 py-20">
      <Logo className="h-8 w-auto" />
      <h1 className="display text-[clamp(40px,7vw,88px)]">This page is not on the map.</h1>
      <p className="lede max-w-[46ch]">The address may be mistyped, or the page may have moved.</p>
      <ButtonLink href="/">Back to the home page</ButtonLink>
    </main>
  );
}
