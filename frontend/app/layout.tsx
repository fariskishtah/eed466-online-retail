import type { Metadata, Viewport } from "next";
import "./globals.css";
import { MobileNav, Sidebar } from "@/components/Nav";

export const metadata: Metadata = {
  title: { default: "Online Retail Analysis (EED466)", template: "%s · Online Retail Analysis" },
  description: "Historical 2010–2011 analysis of the UCI Online Retail dataset: data quality, OLAP, customer segments, rule-based classification and market basket rules. Precomputed, static results.",
};
export const viewport: Viewport = { themeColor: "#ffffff" };

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body className="min-h-screen">
        <a href="#main" className="sr-only focus:not-sr-only focus:fixed focus:left-3 focus:top-3 focus:z-50 focus:rounded-md focus:bg-white focus:px-3 focus:py-2 focus:shadow">Skip to content</a>
        <Sidebar />
        <MobileNav />
        <div className="lg:pl-64">
          <main id="main" tabIndex={-1} className="px-4 pb-10 pt-8 outline-none sm:px-8 lg:px-12 lg:pt-12">
            <div className="mx-auto max-w-[68rem]">{children}</div>
          </main>
          <footer className="border-t border-line px-4 py-6 text-xs leading-relaxed text-slate-muted sm:px-8 lg:px-12">
            <div className="mx-auto max-w-[68rem]">
              Data: Chen, D. (2015). Online Retail [Dataset]. UCI Machine Learning Repository. doi:10.24432/C5BW33. Historical analysis of 2010–2011; results are precomputed offline and are not updated.
              Project group: Faris Kishtah, Nour El-Din, Abdelrahman Fawzy, Abdelrahman Kamel, Abraaam Albert, Mohamed Ashraf.
            </div>
          </footer>
        </div>
      </body>
    </html>
  );
}
