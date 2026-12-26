import { DocsView } from "@/components/docs/DocsView";
import { PageHeader } from "@/components/PageHeader";

export const metadata = { title: "Documentation" };

export default function Docs() {
  return (
    <>
      <PageHeader title="Documentation" subtitle="How Backtest Autopsy computes, classifies and reports." />
      <DocsView />
    </>
  );
}
