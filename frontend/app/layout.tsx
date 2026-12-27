import type { Metadata, Viewport } from "next";
import { SITE_URL } from "@/lib/site";
import { VisitCounter } from "@/components/VisitCounter";
import "./globals.css";

export const metadata: Metadata = {
  metadataBase: new URL(SITE_URL),
  // "./" resolves to the current path, so every page names its own address without its query.
  alternates: { canonical: "./" },
  openGraph: { type: "website", siteName: "Backtest Autopsy", url: "./", locale: "en" },
  twitter: { card: "summary_large_image" },
  title: { default: "Backtest Autopsy · Don't trust the backtest. Audit it.", template: "%s · Backtest Autopsy" },
  description: "Independent quantitative validation, risk diagnostics, and robustness testing for algorithmic trading strategies.",
};

export const viewport: Viewport = { width: "device-width", initialScale: 1 };

// Dark is the default; a saved choice wins. Applied before first paint to avoid a flash of the wrong theme.
const themeScript = `document.documentElement.classList.add('js');try{var t=localStorage.getItem('ba-theme');document.documentElement.dataset.theme=(t==='light'||t==='dark')?t:'dark'}catch(e){document.documentElement.dataset.theme='dark'}`;

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en" data-theme="dark" suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: themeScript }} />
      </head>
      <body className="min-h-screen text-[14px] leading-relaxed">{children}<VisitCounter /></body>
    </html>
  );
}
