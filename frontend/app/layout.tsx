import type { Metadata } from "next";
import "./globals.css";
import { MobileNav, Sidebar } from "@/components/Nav";

export const metadata: Metadata = {
  title: { default: "Online Retail Analysis (EED466)", template: "%s · Online Retail Analysis" },
  description: "Historical 2010–2011 analysis of the UCI Online Retail dataset: data quality, OLAP, customer segments, classification and market basket rules. Precomputed, static results.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body className="min-h-screen">
        <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:left-2 focus:top-2 focus:z-50 focus:rounded focus:bg-white focus:p-2">Skip to content</a>
        <Sidebar />
        <MobileNav />
        <main id="main" className="px-4 py-8 sm:px-8 lg:ml-64 lg:px-12">
          <div className="mx-auto max-w-6xl">{children}</div>
          <footer className="mx-auto mt-16 max-w-6xl border-t border-line pt-6 text-xs leading-relaxed text-slate-muted">
            Data: Chen, D. (2015). Online Retail, UCI Machine Learning Repository, doi:10.24432/C5BW33. Historical analysis of 2010–2011; results are precomputed offline and are not updated.
          </footer>
        </main>
      </body>
    </html>
  );
}
