"use client";

import { createContext, useContext, useEffect, useState, type ReactNode } from "react";

export type Lang = "zh" | "en";
export type Theme = "dark" | "light";

const DICT = {
  brand: { zh: "足球分析", en: "Football Analysis" },
  matches: { zh: "賽事預測", en: "Matches" },
  results: { zh: "賽果回顧", en: "Results" },
  rankings: { zh: "球隊評分", en: "Rankings" },
  simulations: { zh: "聯賽模擬", en: "Simulations" },
  club: { zh: "球會", en: "Club" },
  international: { zh: "國際賽", en: "International" },
  all: { zh: "全部", en: "All" },
  search: { zh: "搜尋球隊或聯賽…", en: "Search team or league..." },
  home: { zh: "主", en: "H" },
  draw: { zh: "和", en: "D" },
  away: { zh: "客", en: "A" },
  neutral: { zh: "中立場", en: "Neutral" },
  expGoals: { zh: "預期入球", en: "xG" },
  hkjcOdds: { zh: "馬會賠率", en: "HKJC" },
  updatedAt: { zh: "更新時間", en: "Updated" },
  rank: { zh: "排名", en: "#" },
  team: { zh: "球隊", en: "Team" },
  league: { zh: "聯賽", en: "League" },
  offence: { zh: "進攻", en: "Off" },
  defence: { zh: "防守", en: "Def" },
  rating: { zh: "評分", en: "Rating" },
  pts: { zh: "預期分", en: "xPts" },
  gd: { zh: "得失球", en: "xGD" },
  champ: { zh: "冠軍", en: "1st" },
  from: { zh: "由", en: "From" },
  to: { zh: "至", en: "To" },
  noData: { zh: "暫無數據", en: "No data available" },
  noDataHint: {
    zh: "請設定 Supabase 環境變數並執行 pipeline 更新數據。",
    en: "Configure Supabase env vars and run the pipeline to populate data.",
  },
} as const;

export type DictKey = keyof typeof DICT;

type AppCtx = {
  lang: Lang;
  theme: Theme;
  toggleLang: () => void;
  toggleTheme: () => void;
  t: (k: DictKey) => string;
  pickName: (en: string, zh?: string | null) => string;
};

const Ctx = createContext<AppCtx | null>(null);

export function AppProvider({ children }: { children: ReactNode }) {
  const [lang, setLang] = useState<Lang>("zh");
  const [theme, setTheme] = useState<Theme>("dark");

  useEffect(() => {
    const savedLang = localStorage.getItem("fa-lang");
    if (savedLang === "en" || savedLang === "zh") setLang(savedLang);
    const savedTheme = localStorage.getItem("fa-theme");
    const nextTheme: Theme = savedTheme === "light" ? "light" : "dark";
    setTheme(nextTheme);
    document.documentElement.classList.toggle("dark", nextTheme === "dark");
  }, []);

  const toggleLang = () =>
    setLang((prev) => {
      const next = prev === "zh" ? "en" : "zh";
      localStorage.setItem("fa-lang", next);
      return next;
    });

  const toggleTheme = () =>
    setTheme((prev) => {
      const next = prev === "dark" ? "light" : "dark";
      localStorage.setItem("fa-theme", next);
      document.documentElement.classList.toggle("dark", next === "dark");
      return next;
    });

  const t = (k: DictKey) => DICT[k][lang];
  const pickName = (en: string, zh?: string | null) => (lang === "zh" && zh ? zh : en);

  return <Ctx.Provider value={{ lang, theme, toggleLang, toggleTheme, t, pickName }}>{children}</Ctx.Provider>;
}

export function useApp() {
  const v = useContext(Ctx);
  if (!v) throw new Error("useApp must be used inside AppProvider");
  return v;
}
