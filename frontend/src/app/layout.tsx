import type { Metadata, Viewport } from "next";
import "@fontsource-variable/archivo/wdth.css";
import "@fontsource/ibm-plex-mono/400.css";
import "@fontsource/ibm-plex-mono/500.css";
import "./globals.css";
import { AuthProvider } from "@/lib/auth";

export const metadata: Metadata = {
  title: { default: "Setora | Capital, connected. Risk, made transparent.", template: "%s | Setora" },
  description:
    "Setora is an academic peer-to-peer lending prototype connecting borrowers and investors through " +
    "explainable risk assessment, algorithmic capital allocation and verifiable audit records.",
};

export const viewport: Viewport = { themeColor: "#070807" };

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        <AuthProvider>{children}</AuthProvider>
      </body>
    </html>
  );
}
