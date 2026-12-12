import { readData } from "@/lib/data";
import type { Segments } from "@/lib/types";
import { PageHeader, Unavailable } from "@/components/ui";
import SegmentsView from "@/components/SegmentsView";

export const metadata = { title: "Customer Segments" };

export default function Page() {
  const s = readData<Segments>("segments.json");
  return (
    <>
      <PageHeader eyebrow="Analyses · Clustering" title="Customer segments" lede="Identified customers grouped by recency, frequency and monetary value (RFM) with K-means. Segment names are descriptive labels added after inspecting the profiles; they are not ground truth." toc={[{ id: "profiles", label: "Segment profiles" }, { id: "choosing-k", label: "Choosing k" }, { id: "pca", label: "PCA view" }, { id: "definitions", label: "RFM definitions" }, { id: "robustness", label: "Robustness" }]} />
      {s ? <SegmentsView s={s} /> : <Unavailable what="Segment results" />}
    </>
  );
}
