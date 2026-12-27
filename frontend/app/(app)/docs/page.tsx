import { DocsView } from "@/components/docs/DocsView";
import { PageHeader } from "@/components/PageHeader";

export const metadata = {
  title: "Documentation",
  description: "How Backtest Autopsy computes, classifies and reports: formulas, bias checks, thresholds, accepted files and the REST API.",
};

export default function Docs() {
  return (
    <>
      <PageHeader title="Documentation" subtitle="How Backtest Autopsy computes, classifies and reports." />
      <DocsView />
    </>
  );
}
