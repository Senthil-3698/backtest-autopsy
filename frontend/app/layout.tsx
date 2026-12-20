import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Backtest Autopsy — Don't Trust the Backtest. Audit It.",
  description:
    "An independent quantitative research platform for strategy auditing. Early development.",
};

export default function RootLayout({
  children,
}: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
