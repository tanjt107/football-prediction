export type Lang = 'en' | 'zh';

export const translations = {
  en: {
    brand: 'PitchMetric',
    subtitle: 'Dixon-Coles Football Analytics',
    navSchedule: 'Schedule',
    navResults: 'Results',
    navRatings: 'Rankings',
    navSimulations: 'Simulations',
    updatedAt: 'Updated',
    mockBanner: 'Preview Mode (Mock Data)',
    searchPlaceholder: 'Search team...',
    allLeagues: 'All Competitions',
    allGroups: 'All Groups',
    neutralVenue: 'Neutral',
    home: 'Home',
    draw: 'Draw',
    away: 'Away',
    modelProb: 'Model 1X2',
    hkjcOdds: 'HKJC Odds',
    noData: 'No matching records found.',
    loading: 'Loading...',
    clubs: 'Clubs',
    international: 'International',
    rank: 'Rank',
    delta7d: '7D',
    team: 'Team',
    league: 'Competition',
    offence: 'Attack',
    defence: 'Defense',
    rating: 'Rating',
    score: 'Score',
    adjGoals: 'Adj. G',
    days7: '7D',
    days14: '14D',
    days30: '30D',
    days90: '90D',
    projPts: 'Proj. Pts',
    projGd: 'Proj. GD',
  },
  zh: {
    brand: 'PitchMetric',
    subtitle: 'Dixon-Coles 足球預測分析',
    navSchedule: '賽程預測',
    navResults: '賽果回顧',
    navRatings: '球隊評分',
    navSimulations: '聯賽模擬',
    updatedAt: '更新時間',
    mockBanner: '預覽模式（模擬數據）',
    searchPlaceholder: '搜尋球隊...',
    allLeagues: '全部賽事',
    allGroups: '全部分組',
    neutralVenue: '中立場',
    home: '主勝',
    draw: '和局',
    away: '客勝',
    modelProb: '模型勝率',
    hkjcOdds: '馬會賠率',
    noData: '暫無符合條件的數據。',
    loading: '載入中...',
    clubs: '球會',
    international: '國家隊',
    rank: '排名',
    delta7d: '7日',
    team: '球隊',
    league: '賽事',
    offence: '攻力',
    defence: '守力',
    rating: '評分',
    score: '比分',
    adjGoals: '調整入球',
    days7: '7日',
    days14: '14日',
    days30: '30日',
    days90: '90日',
    projPts: '預期積分',
    projGd: '預期得失球',
  },
} as const;

export type TranslationKey = keyof typeof translations.en;

export function pickLocalized(lang: Lang, en?: string | null, zh?: string | null): string {
  return lang === 'zh' ? zh || en || '' : en || zh || '';
}

const ROUND_LABELS: Record<string, { en: string; zh: string }> = {
  champion: { en: 'Title', zh: '冠軍' },
  winner: { en: 'Winner', zh: '冠軍' },
  top_4: { en: 'Top 4', zh: '前四' },
  relegation: { en: 'Releg.', zh: '降班' },
  final: { en: 'Final', zh: '決賽' },
  semi_finals: { en: 'SF', zh: '四強' },
  quarter_finals: { en: 'QF', zh: '八強' },
  round_of_16: { en: 'R16', zh: '十六強' },
  _8th_finals: { en: 'R16', zh: '十六強' },
  round_of_32: { en: 'R32', zh: '三十二強' },
};

export function formatRoundLabel(key: string, lang: Lang): string {
  const found = ROUND_LABELS[key.toLowerCase()];
  if (found) return found[lang];
  return key.replace(/^_/, '').replace(/_/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase());
}
