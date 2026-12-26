import React, { createContext, useContext, useEffect, useState } from 'react';
import { translations, type Lang, type TranslationKey } from '../i18n/translations';

interface AppContextValue {
  lang: Lang;
  toggleLang: () => void;
  t: (key: TranslationKey) => string;
  dark: boolean;
  toggleDark: () => void;
}

const AppContext = createContext<AppContextValue | null>(null);

export function AppProvider({ children }: { children: React.ReactNode }) {
  const [lang, setLang] = useState<Lang>(() =>
    localStorage.getItem('pm_lang') === 'zh' ? 'zh' : 'en'
  );
  const [dark, setDark] = useState<boolean>(() => {
    const saved = localStorage.getItem('pm_theme');
    return saved ? saved === 'dark' : window.matchMedia?.('(prefers-color-scheme: dark)').matches ?? true;
  });

  useEffect(() => {
    localStorage.setItem('pm_lang', lang);
    document.documentElement.lang = lang === 'zh' ? 'zh-Hant' : 'en';
  }, [lang]);

  useEffect(() => {
    localStorage.setItem('pm_theme', dark ? 'dark' : 'light');
    document.documentElement.classList.toggle('dark', dark);
  }, [dark]);

  return (
    <AppContext.Provider
      value={{
        lang,
        toggleLang: () => setLang((p) => (p === 'en' ? 'zh' : 'en')),
        t: (key) => translations[lang][key],
        dark,
        toggleDark: () => setDark((p) => !p),
      }}
    >
      {children}
    </AppContext.Provider>
  );
}

export function useApp() {
  const ctx = useContext(AppContext);
  if (!ctx) throw new Error('useApp must be used inside AppProvider');
  return ctx;
}
