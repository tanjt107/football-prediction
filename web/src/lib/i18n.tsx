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
  matchup: { zh: "對賽模擬", en: "Matchup" },
  calibration: { zh: "模型校準", en: "Calibration" },
  value: { zh: "價值推介", en: "Value" },
  club: { zh: "球會", en: "Club" },
  international: { zh: "國際賽", en: "International" },
  all: { zh: "全部", en: "All" },
  search: { zh: "搜尋球隊或聯賽…", en: "Search team or league..." },
  home: { zh: "主隊", en: "Home" },
  draw: { zh: "和", en: "Draw" },
  away: { zh: "客隊", en: "Away" },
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
  champ: { zh: "冠軍", en: "Win" },
  topZone: { zh: "前", en: "Top " },
  promoted: { zh: "升班", en: "Promo" },
  playoff: { zh: "附加賽", en: "Playoff" },
  relPlayoff: { zh: "護級附加賽", en: "Rel. PO" },
  relegation: { zh: "降班", en: "Releg." },
  fullMatrix: { zh: "完整排名", en: "Full Matrix" },
  summaryView: { zh: "重點摘要", en: "Summary" },
  allLeagues: { zh: "全部聯賽", en: "All Leagues" },
  winProb: { zh: "勝 / 和 / 負", en: "1 / X / 2" },
  from: { zh: "由", en: "From" },
  to: { zh: "至", en: "To" },
  ratingHistory: { zh: "評分走勢", en: "Rating History" },
  recentMatches: { zh: "近期賽事", en: "Recent Matches" },
  upcomingMatches: { zh: "即將對賽", en: "Upcoming Matches" },
  scoreHeatmap: { zh: "比數機率分佈", en: "Scoreline Probabilities" },
  over25: { zh: "大 2.5 球", en: "Over 2.5" },
  btts: { zh: "雙方入球", en: "BTTS" },
  matchesCount: { zh: "樣本場數", en: "Matches" },
  accuracy: { zh: "命中率", en: "Accuracy" },
  reliabilityCurve: { zh: "預測校準曲線", en: "Reliability Curve" },
  predAxis: { zh: "模型預測機率", en: "Predicted Probability" },
  logLossHint: { zh: "越低越準（隨機猜≈1.10，優秀<1.00）", en: "Lower is better (random ≈ 1.10, strong < 1.00)" },
  rpsHint: { zh: "越低越準（衡量主和客排序誤差，<0.20佳）", en: "Lower is better (ordinal 1X2 error, < 0.20 strong)" },
  brierHint: { zh: "越低越準（機率均方誤差，<0.60佳）", en: "Lower is better (squared prob error, < 0.60 strong)" },
  accHint: { zh: "最高機率選項估中比例", en: "Top predicted outcome hit rate" },
  showOtherLeagues: { zh: "顯示其他聯賽", en: "Show Other Leagues" },
  hideOtherLeagues: { zh: "隱藏其他聯賽", en: "Hide Other Leagues" },
  market: { zh: "盤口", en: "Market" },
  had: { zh: "主客和", en: "HAD" },
  hdc: { zh: "讓球", en: "HDC" },
  chp: { zh: "冠軍", en: "Champion" },
  selection: { zh: "選項", en: "Pick" },
  pickH: { zh: "主", en: "Home" },
  pickD: { zh: "和", en: "Draw" },
  pickA: { zh: "客", en: "Away" },
  trend: { zh: "走勢", en: "Trend" },
  daysUnit: { zh: "日", en: "d" },
  region: { zh: "分組", en: "Group" },
  east: { zh: "東亞區", en: "East" },
  west: { zh: "西亞區", en: "West" },
  startDate: { zh: "開始日期", en: "Start" },
  reset1Y: { zh: "1年", en: "1Y" },
  allHistory: { zh: "全部", en: "All" },
  modelProb: { zh: "模型機率", en: "Model" },
  marketProb: { zh: "市場機率", en: "Market" },
  edge: { zh: "優勢", en: "Edge" },
  kelly: { zh: "凱利注碼", en: "Kelly" },
  checkNews: { zh: "核對陣容", en: "Check News" },
  hideHighDiv: { zh: "隱藏大額分歧 (>12%)", en: "Hide High Divergence (>12%)" },
  valueRiskBanner: {
    zh: "馬會抽水參考：讓球 HDC ≈ 5.7%，主客和 HAD ≈ 13.3%。當模型高出市場 >10% 時已自動收縮凱利注碼，>12% 標記為大額分歧（常涉傷停或輪換，請先核對陣容）。",
    en: "HKJC vig: HDC ≈ 5.7% vs HAD ≈ 13.3%. Kelly stakes are shrunk above 10% model-market divergence; >12% is flagged to verify team news/lineups.",
  },
  hkjcBenchmarkTitle: { zh: "模型 vs 馬會臨場盤口基準（去水機率）", en: "Model vs HKJC Closing Market Benchmark" },
  hkjcMatchedSub: { zh: "同一批馬會配對賽事前瞻比較", en: "Head-to-head on matched HKJC closing odds" },
  modelLabel: { zh: "Dixon-Coles 模型", en: "Dixon-Coles Model" },
  hkjcMarketLabel: { zh: "馬會臨場去水機率", en: "HKJC Closing (De-vigged)" },
  deltaLabel: { zh: "差距 (模型 − 市場)", en: "Delta (Model − Market)" },
  backtestTitle: { zh: "馬會臨場盤價值推介歷史回測", en: "Historical Value Picks Backtest (Closing Odds)" },
  avgVig: { zh: "平均抽水", en: "Avg Vig" },
  betsCount: { zh: "推介場數", en: "Bets" },
  flatRoi: { zh: "平注 ROI", en: "Flat ROI" },
  kellyYield: { zh: "凱利回報率", en: "Kelly Yield" },
  lowDivRoi: { zh: "低分歧 (≤12%) ROI", en: "Low-Div (≤12%) ROI" },
  allMatches: { zh: "全部賽程", en: "All Matches" },
  spotlight: { zh: "焦點大戰", en: "Spotlight" },
  drama: { zh: "懸念", en: "Drama" },
  battleFor: { zh: "目標", en: "Battle for" },
  baseline: { zh: "基準", en: "Baseline" },
  ifHomeWin: { zh: "主勝", en: "Home Win" },
  ifDraw: { zh: "和波", en: "Draw" },
  ifAwayWin: { zh: "客勝", en: "Away Win" },
  showMore: { zh: "顯示更多", en: "Show More" },
  noSpotlight: { zh: "未來 14 日暫無模擬聯賽焦點賽程。", en: "No simulated spotlight matches in the next 14 days." },
  roundR32: { zh: "32強", en: "R32" },
  roundR16: { zh: "16強", en: "R16" },
  roundQF: { zh: "8強", en: "QF" },
  roundSF: { zh: "4強", en: "SF" },
  roundFinal: { zh: "決賽", en: "Final" },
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
