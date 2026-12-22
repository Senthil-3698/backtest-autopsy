import type { Metadata, Viewport } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: { default: "Backtest Autopsy · Don't trust the backtest. Audit it.", template: "%s · Backtest Autopsy" },
  description: "Independent quantitative validation, risk diagnostics, and robustness testing for algorithmic trading strategies.",
};

export const viewport: Viewport = { width: "device-width", initialScale: 1 };

// Applies the saved theme before first paint to avoid a flash of the wrong theme.
const themeScript = `document.documentElement.classList.add('js');try{var t=localStorage.getItem('ba-theme');document.documentElement.dataset.theme=(t==='light'||t==='dark')?t:(matchMedia('(prefers-color-scheme: dark)').matches?'dark':'light')}catch(e){document.documentElement.dataset.theme='light'}`;

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en" data-theme="light" suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: themeScript }} />
      </head>
      <body className="min-h-screen text-[14px] leading-relaxed">{children}</body>
    </html>
  );
}
