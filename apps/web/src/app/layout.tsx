import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "GridFlex — Non-Firm Connection Backtester",
  description: "Historical decision workbench for comparing flexible grid access with waiting for firm interconnection capacity.",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html
      lang="en"
      className="h-full antialiased"
    >
      <body className="min-h-full flex flex-col">{children}</body>
    </html>
  );
}
