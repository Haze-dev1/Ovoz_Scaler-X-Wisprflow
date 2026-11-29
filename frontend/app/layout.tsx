import type { Metadata } from "next";
import type { ReactNode } from "react";
import "@fontsource/noto-sans-devanagari/devanagari-400.css";
import localFont from "next/font/local";
import "./globals.css";

const manrope = localFont({ src: "./fonts/Manrope.ttf", weight: "200 800", variable: "--font-manrope", display: "swap" });

export const metadata: Metadata = {
  title: "Ovoz | Care team",
  description: "Local demo of the Ovoz Hindi voice check-in assistant.",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return <html lang="en"><body className={manrope.variable}>{children}</body></html>;
}
