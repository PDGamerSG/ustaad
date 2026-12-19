import type { Metadata, Viewport } from "next";
import {
  Anek_Bangla,
  Anek_Devanagari,
  Anek_Gujarati,
  Anek_Gurmukhi,
  Anek_Kannada,
  Anek_Latin,
  Anek_Malayalam,
  Anek_Odia,
  Anek_Tamil,
  Anek_Telugu,
} from "next/font/google";
import { Suspense } from "react";

import { SiteHeader } from "@/components/site-header";
import { Toaster } from "@/components/ui/sonner";

import "./globals.css";

// Anek is one type family drawn for every script the product speaks.
const latin = Anek_Latin({
  subsets: ["latin"],
  axes: ["wdth"],
  variable: "--font-latin",
});
const devanagari = Anek_Devanagari({
  subsets: ["devanagari"],
  axes: ["wdth"],
  variable: "--font-devanagari",
  preload: false,
});
const tamil = Anek_Tamil({
  subsets: ["tamil"],
  axes: ["wdth"],
  variable: "--font-tamil",
  preload: false,
});
const telugu = Anek_Telugu({
  subsets: ["telugu"],
  axes: ["wdth"],
  variable: "--font-telugu",
  preload: false,
});
const kannada = Anek_Kannada({
  subsets: ["kannada"],
  axes: ["wdth"],
  variable: "--font-kannada",
  preload: false,
});
const malayalam = Anek_Malayalam({
  subsets: ["malayalam"],
  axes: ["wdth"],
  variable: "--font-malayalam",
  preload: false,
});
const bangla = Anek_Bangla({
  subsets: ["bengali"],
  axes: ["wdth"],
  variable: "--font-bangla",
  preload: false,
});
const gujarati = Anek_Gujarati({
  subsets: ["gujarati"],
  axes: ["wdth"],
  variable: "--font-gujarati",
  preload: false,
});
const gurmukhi = Anek_Gurmukhi({
  subsets: ["gurmukhi"],
  axes: ["wdth"],
  variable: "--font-gurmukhi",
  preload: false,
});
const odia = Anek_Odia({
  subsets: ["oriya"],
  axes: ["wdth"],
  variable: "--font-odia",
  preload: false,
});

const fonts = [
  latin,
  devanagari,
  tamil,
  telugu,
  kannada,
  malayalam,
  bangla,
  gujarati,
  gurmukhi,
  odia,
];

export const metadata: Metadata = {
  title: { default: "Ustaad", template: "%s | Ustaad" },
  description:
    "A repair copilot that lets any mechanic in India diagnose a car by voice, in their own language.",
};

export const viewport: Viewport = { themeColor: "#0d5446" };

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en" className={`${fonts.map((f) => f.variable).join(" ")} h-full antialiased`}>
      <body className="flex min-h-full flex-col">
        <Suspense fallback={<div className="h-14 bg-dado-deep" />}>
          <SiteHeader />
        </Suspense>
        {children}
        <Toaster position="top-center" />
      </body>
    </html>
  );
}
