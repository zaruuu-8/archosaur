import type { Metadata } from "next";
import { Instrument_Sans } from "next/font/google";
import TopBar from "@/components/TopBar";
import "./globals.css";

const instrument = Instrument_Sans({ subsets: ["latin"], variable: "--font-instrument", display: "swap" });

export const metadata: Metadata = {
  title: "ARCHOSAUR | From Genes to Form",
  description:
    "A computational lab for a published BMP reaction-diffusion model of avian digit segmentation (Grall et al. 2024).",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className={instrument.variable}>
      <body>
        <a href="#main" className="sr-only">Skip to content</a>
        <TopBar />
        <main id="main">{children}</main>
      </body>
    </html>
  );
}
