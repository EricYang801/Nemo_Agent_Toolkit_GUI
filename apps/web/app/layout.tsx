import type { Metadata } from "next";

import "./globals.css";

export const metadata: Metadata = {
  title: "NAT Workflow Editor",
  description: "Local-first visual workflow editor for NVIDIA NeMo Agent Toolkit.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="zh-Hant">
      <body>{children}</body>
    </html>
  );
}
