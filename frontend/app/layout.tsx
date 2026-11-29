import type { Metadata } from "next";
import type { ReactNode } from "react";
import "@fontsource/noto-sans-devanagari/devanagari-400.css";
import "./globals.css";

export const metadata: Metadata = {
  title: "Ovoz | Care team",
  description: "Local demo of the Ovoz Hindi voice check-in assistant.",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return <html lang="en"><body>{children}</body></html>;
}
