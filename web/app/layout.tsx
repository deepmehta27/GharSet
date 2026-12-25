import type { Metadata, Viewport } from "next";
import { Anek_Devanagari, Anek_Kannada, Anek_Latin } from "next/font/google";
import { connection } from "next/server";
import type { ReactNode } from "react";

import "./globals.css";

// One type family that was drawn for Indian scripts, so every helper's language looks at home.
const latin = Anek_Latin({ subsets: ["latin"], variable: "--latin" });
const devanagari = Anek_Devanagari({ subsets: ["devanagari"], variable: "--deva", preload: false });
const kannada = Anek_Kannada({ subsets: ["kannada"], variable: "--knda", preload: false });

export const metadata: Metadata = {
  title: "GharSet",
  description:
    "Say what your home needs. GharSet calls your helper in their language, works out if they really said yes, and asks you before calling the backup.",
};

export const viewport: Viewport = { width: "device-width", initialScale: 1 };

export default async function Layout({ children }: { children: ReactNode }) {
  // Build the page for each visit, so its scripts can carry that visit's code. See proxy.ts.
  await connection();
  return (
    <html lang="en" className={`${latin.variable} ${devanagari.variable} ${kannada.variable}`}>
      <body>{children}</body>
    </html>
  );
}
