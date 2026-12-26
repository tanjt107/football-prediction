import React, { useEffect, useState } from 'react';
import { NavLink } from 'react-router-dom';
import { BarChart3, Calendar, CheckCircle2, Globe, Moon, Sun, Trophy } from 'lucide-react';
import { api } from '../api/client';
import { useApp } from '../context/AppContext';
import type { MetaResponse } from '../types/api';

export function Layout({ children }: { children: React.ReactNode }) {
  const { lang, toggleLang, t, dark, toggleDark } = useApp();
  const [meta, setMeta] = useState<MetaResponse | null>(null);

  useEffect(() => {
    api.getMeta().then(setMeta).catch(() => {});
  }, []);

  const navItems = [
    { to: '/', label: t('navSchedule'), icon: Calendar, end: true },
    { to: '/results', label: t('navResults'), icon: CheckCircle2 },
    { to: '/ratings', label: t('navRatings'), icon: BarChart3 },
    { to: '/simulations', label: t('navSimulations'), icon: Trophy },
  ];

  const renderLinks = (compact: boolean) =>
    navItems.map(({ to, label, icon: Icon, end }) => (
      <NavLink
        key={to}
        to={to}
        end={end}
        className={({ isActive }) =>
          `inline-flex shrink-0 items-center gap-1.5 px-3 rounded-lg font-semibold transition-colors ${
            compact ? 'py-1.5 text-xs' : 'py-2 text-sm'
          } ${
            isActive
              ? 'bg-emerald-500/15 text-emerald-700 dark:text-emerald-300'
              : 'text-slate-600 hover:text-slate-900 hover:bg-slate-100 dark:text-slate-400 dark:hover:text-white dark:hover:bg-slate-800/70'
          }`
        }
      >
        <Icon className={compact ? 'w-3.5 h-3.5' : 'w-4 h-4'} />
        {label}
      </NavLink>
    ));

  return (
    <div className="min-h-screen flex flex-col bg-slate-50 text-slate-900 dark:bg-slate-950 dark:text-slate-100">
      <header className="sticky top-0 z-30 border-b border-slate-200/80 dark:border-slate-800/80 bg-white/90 dark:bg-slate-950/90 backdrop-blur-md">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="flex h-16 items-center justify-between gap-4">
            <div className="flex items-center gap-3">
              <NavLink to="/" className="flex items-center gap-2.5">
                <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-emerald-500 to-teal-600 flex items-center justify-center text-white font-black text-sm">
                  PM
                </div>
                <div className="leading-tight">
                  <div className="font-extrabold tracking-tight text-base">{t('brand')}</div>
                  <div className="text-[11px] text-slate-500 dark:text-slate-400 hidden sm:block">
                    {t('subtitle')}
                  </div>
                </div>
              </NavLink>
              {meta?.data_source === 'mock' && (
                <span className="hidden md:inline-flex rounded-full bg-amber-500/15 px-2.5 py-0.5 text-[11px] font-semibold text-amber-700 dark:text-amber-300 ring-1 ring-amber-500/30">
                  {t('mockBanner')}
                </span>
              )}
            </div>

            <nav className="hidden md:flex items-center gap-1">{renderLinks(false)}</nav>

            <div className="flex items-center gap-2">
              {meta?.last_updated && (
                <span className="hidden xl:inline-flex items-center gap-1.5 text-xs text-slate-500 dark:text-slate-400 font-mono-num">
                  <span className="w-2 h-2 rounded-full bg-emerald-500" />
                  {t('updatedAt')}: {meta.last_updated}
                </span>
              )}
              <button
                type="button"
                onClick={toggleLang}
                className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg border border-slate-200 dark:border-slate-800 text-xs font-semibold hover:bg-slate-100 dark:hover:bg-slate-800 cursor-pointer"
              >
                <Globe className="w-3.5 h-3.5 text-emerald-500" />
                {lang === 'en' ? '繁中' : 'EN'}
              </button>
              <button
                type="button"
                onClick={toggleDark}
                className="p-2 rounded-lg border border-slate-200 dark:border-slate-800 hover:bg-slate-100 dark:hover:bg-slate-800 cursor-pointer"
                aria-label="Toggle Theme"
              >
                {dark ? <Sun className="w-4 h-4 text-amber-400" /> : <Moon className="w-4 h-4 text-slate-600" />}
              </button>
            </div>
          </div>

          <nav className="flex md:hidden items-center gap-1 overflow-x-auto pb-2">{renderLinks(true)}</nav>
        </div>
      </header>

      <main className="flex-1 max-w-7xl w-full mx-auto px-4 sm:px-6 lg:px-8 py-6">{children}</main>
    </div>
  );
}
