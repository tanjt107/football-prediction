import type { Metadata } from "next";
import { Navbar } from "@/components/Navbar";
import { AppProvider } from "@/lib/i18n";
import "./globals.css";

export const metadata: Metadata = {
  title: "Football Analysis",
  description: "Football ratings, match probabilities, and tournament simulations.",
};

const THEME_INIT = `try{var t=localStorage.getItem('fa-theme');if(t!=='light')document.documentElement.classList.add('dark');}catch(e){}`;

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="zh-Hant" suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: THEME_INIT }} />
      </head>
      <body>
        <AppProvider>
          <Navbar />
          <main className="mx-auto max-w-6xl px-4 py-6">{children}</main>
        </AppProvider>
      </body>
    </html>
  );
}
