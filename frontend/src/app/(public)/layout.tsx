import { SiteFooter } from "@/components/site/SiteFooter";
import { SiteHeader } from "@/components/site/SiteHeader";

export default function PublicLayout({ children }: { children: React.ReactNode }) {
  return (
    <div className="overflow-x-clip">
      <SiteHeader />
      <main id="top">{children}</main>
      <SiteFooter />
    </div>
  );
}
