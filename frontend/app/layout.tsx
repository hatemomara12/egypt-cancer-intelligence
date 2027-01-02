import type { Metadata, Viewport } from "next";
import { IBM_Plex_Sans_Arabic } from "next/font/google";
import "./globals.css";
import { LanguageProvider } from "@/context/LanguageContext";
import { AuthProvider } from "@/context/AuthContext";
import { ToastProvider } from "@/context/ToastContext";
import { Navbar } from "@/components/Navbar";
import { InstallPwaBanner } from "@/components/InstallPwaBanner";
import { Footer } from "@/components/Footer";

const ibmPlexArabic = IBM_Plex_Sans_Arabic({
  subsets: ["arabic", "latin"],
  weight: ["400", "500", "600", "700"],
  variable: "--font-ibm-plex-arabic",
  display: "swap",
});

const siteUrl = process.env.NEXT_PUBLIC_SITE_URL || "https://wodouh.vercel.app";

export const viewport: Viewport = {
  themeColor: "#F7FAFC",
  width: "device-width",
  initialScale: 1,
};

export const metadata: Metadata = {
  metadataBase: new URL(siteUrl),
  title: "وضوح | Wodouh — افهم جميع التحاليل والأشعات بوضوح وخصوصية",
  description:
    "منصة طبية توعوية عربية لفهم التحاليل الطبية وتقارير الأشعة والأورام، مقارنة تحليلين، ومتابعة أعراض الكيماوي — بصفر تخزين وحماية كاملة للخصوصية.",
  applicationName: "Wodouh (وضوح)",
  icons: {
    icon: [
      { url: "/icons/icon-192.png", sizes: "192x192", type: "image/png" },
      { url: "/icons/icon-512.png", sizes: "512x512", type: "image/png" },
    ],
    apple: [{ url: "/icons/apple-touch-icon.png", sizes: "180x180", type: "image/png" }],
  },
  appleWebApp: {
    capable: true,
    statusBarStyle: "black-translucent",
    title: "وضوح | Wodouh",
  },
  openGraph: {
    type: "website",
    locale: "ar_EG",
    alternateLocale: ["en_US"],
    siteName: "وضوح | Wodouh",
    title: "وضوح | Wodouh — فهم التحاليل الطبية وتقارير الأشعة بأمان",
    description:
      "شرح مبسّط لجميع التحاليل والأشعات وتقارير الأورام • مقارنة تحليلين قديم وجديد • متابعة أعراض الكيماوي • صفر تخزين وحماية PDPL.",
  },
  twitter: {
    card: "summary_large_image",
    title: "وضوح | Wodouh — Medical Lab & Radiology Clarity",
    description:
      "Plain-language bilingual explainer for all medical labs, radiology scans, and oncology reports — zero-retention privacy.",
  },
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="ar" dir="rtl" className={ibmPlexArabic.variable}>
      <body className="min-h-screen bg-[#F7FAFC] font-sans text-[#0F172A] flex flex-col">
        <LanguageProvider>
          <AuthProvider>
            <ToastProvider>
              <Navbar />
              <InstallPwaBanner />
              <main className="flex-1">{children}</main>
              <Footer />
            </ToastProvider>
          </AuthProvider>
        </LanguageProvider>
      </body>
    </html>
  );
}
