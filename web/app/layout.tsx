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
import { connection } from "next/server";
import type { ReactNode } from "react";

import { firstScreen } from "@/lib/firstScreen";

import "./globals.css";

// One type family that was drawn for Indian scripts, so every helper's language looks at home.
// A browser only loads the scripts that are on the page.
const latin = Anek_Latin({ subsets: ["latin"], variable: "--latin" });
const devanagari = Anek_Devanagari({ subsets: ["devanagari"], variable: "--deva", preload: false });
const kannada = Anek_Kannada({ subsets: ["kannada"], variable: "--knda", preload: false });
const tamil = Anek_Tamil({ subsets: ["tamil"], variable: "--taml", preload: false });
const telugu = Anek_Telugu({ subsets: ["telugu"], variable: "--telu", preload: false });
const bangla = Anek_Bangla({ subsets: ["bengali"], variable: "--beng", preload: false });
const gujarati = Anek_Gujarati({ subsets: ["gujarati"], variable: "--gujr", preload: false });
const malayalam = Anek_Malayalam({ subsets: ["malayalam"], variable: "--mlym", preload: false });
const gurmukhi = Anek_Gurmukhi({ subsets: ["gurmukhi"], variable: "--guru", preload: false });
const odia = Anek_Odia({ subsets: ["oriya"], variable: "--orya", preload: false });
const fonts = [
  latin,
  devanagari,
  kannada,
  tamil,
  telugu,
  bangla,
  gujarati,
  malayalam,
  gurmukhi,
  odia,
]
  .map((font) => font.variable)
  .join(" ");

export const metadata: Metadata = {
  title: "GharSet",
  description:
    "Say what your home needs. GharSet calls your helper in their language, works out if they really said yes, and asks you before calling the backup.",
};

export const viewport: Viewport = { width: "device-width", initialScale: 1 };

export default async function Layout({ children }: { children: ReactNode }) {
  // Build the page for each visit, so its scripts can carry that visit's code. See proxy.ts.
  await connection();
  const { screen } = await firstScreen();
  return (
    <html lang={screen === "Hindi" ? "hi" : "en"} className={fonts}>
      <body>{children}</body>
    </html>
  );
}
