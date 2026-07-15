import { useEffect, useRef, useState } from 'react';

import { promises } from '../i18n/content';
import type { Lang } from '../i18n/ui';
import { useTranslations } from '../i18n/utils';

export default function QuickNav({ lang }: { lang: Lang }) {
  const t = useTranslations(lang);
  const [open, setOpen] = useState(false);
  const [dropdownOpen, setDropdownOpen] = useState(false);
  const containerRef = useRef<HTMLDivElement | null>(null);
  const isAr = lang === 'ar';
  const signupUrl = 'https://m3llm.cafe/auth?tab=signup';
  const loginUrl = 'https://m3llm.cafe/auth?tab=login';

  // Close menus when clicking outside
  useEffect(() => {
    const onClick = (e: MouseEvent) => {
      if (!containerRef.current?.contains(e.target as Node)) {
        setOpen(false);
        setDropdownOpen(false);
      }
    };
    if (open || dropdownOpen) {
      document.addEventListener('click', onClick);
    }
    return () => document.removeEventListener('click', onClick);
  }, [open, dropdownOpen]);

  // Close menus on escape
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        setOpen(false);
        setDropdownOpen(false);
      }
    };
    if (open || dropdownOpen) {
      document.addEventListener('keydown', onKey);
    }
    return () => document.removeEventListener('keydown', onKey);
  }, [open, dropdownOpen]);

  const baseItemClasses =
    'block px-4 py-2 text-sm font-medium text-foreground/80 hover:text-foreground hover:bg-primary/10 rounded-lg transition';

  const desktopItems = (
    <>
      <div
        className="relative"
        onMouseEnter={() => setDropdownOpen(true)}
        onMouseLeave={() => setDropdownOpen(false)}
      >
        <button
          type="button"
          className="px-3 py-1.5 text-sm font-medium text-foreground/80 hover:text-foreground transition rounded-lg hover:bg-primary/10"
          onClick={() => setDropdownOpen((v) => !v)}
          aria-expanded={dropdownOpen}
        >
          {t('navCapabilities')}
        </button>
        {dropdownOpen && (
          <div className="absolute top-full mt-1 min-w-[14rem] rounded-xl border border-border bg-card/95 backdrop-blur-md shadow-xl p-2 z-50">
            {promises.map((p) => {
              const label = lang === 'ar' ? p.titleAr : p.titleFr;
              return (
                <a
                  key={p.id}
                  href="#capabilities"
                  className={`${baseItemClasses} flex items-center gap-2`}
                  onClick={() => setDropdownOpen(false)}
                >
                  <span aria-hidden="true">{p.icon}</span>
                  <span>{label}</span>
                </a>
              );
            })}
          </div>
        )}
      </div>

      <a href="#faq" className="px-3 py-1.5 text-sm font-medium text-foreground/80 hover:text-foreground transition rounded-lg hover:bg-primary/10">
        {t('navFaq')}
      </a>

      <a
        href={loginUrl}
        className="px-3 py-1.5 text-sm font-medium text-foreground/80 hover:text-foreground transition rounded-lg hover:bg-primary/10"
      >
        {t('ctaSecondary')}
      </a>

      <a
        href={signupUrl}
        className="jasmine-hover px-3 py-1.5 text-sm font-semibold rounded-lg bg-primary text-primary-foreground hover:opacity-95 transition"
      >
        {t('ctaPrimary')}
      </a>
    </>
  );

  return (
    <nav
      ref={containerRef}
      className={`fixed top-4 z-50 ${isAr ? 'right-4' : 'left-4'}`}
      aria-label={isAr ? 'التنقل السريع' : 'Navigation rapide'}
    >
      {/* Desktop menu */}
      <div className="hidden md:flex items-center gap-1 px-2 py-1.5 rounded-full border border-border bg-card/80 backdrop-blur-md shadow-sm">
        {desktopItems}
      </div>

      {/* Mobile hamburger */}
      <div className="md:hidden">
        <button
          type="button"
          onClick={() => setOpen((v) => !v)}
          className="flex items-center justify-center w-10 h-10 rounded-full border border-border bg-card/90 backdrop-blur-md shadow-sm"
          aria-expanded={open}
          aria-label={isAr ? 'افتح القائمة' : 'Ouvrir le menu'}
        >
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
            {open ? (
              <>
                <path d="M18 6 6 18" />
                <path d="m6 6 12 12" />
              </>
            ) : (
              <>
                <path d="M4 6h16" />
                <path d="M4 12h16" />
                <path d="M4 18h16" />
              </>
            )}
          </svg>
        </button>

        {open && (
          <div className={`absolute top-full mt-2 ${isAr ? 'right-0' : 'left-0'} min-w-[16rem] rounded-xl border border-border bg-card/95 backdrop-blur-md shadow-xl p-2 flex flex-col gap-1`}>
            {promises.map((p) => {
              const label = lang === 'ar' ? p.titleAr : p.titleFr;
              return (
                <a
                  key={p.id}
                  href="#capabilities"
                  className={`${baseItemClasses} flex items-center gap-2`}
                  onClick={() => setOpen(false)}
                >
                  <span aria-hidden="true">{p.icon}</span>
                  <span>{label}</span>
                </a>
              );
            })}
            <div className="my-1 h-px bg-border" />
            <a href="#faq" className={baseItemClasses} onClick={() => setOpen(false)}>
              {t('navFaq')}
            </a>
            <a href={loginUrl} className={baseItemClasses}>
              {t('ctaSecondary')}
            </a>
            <a
              href={signupUrl}
              className="jasmine-hover mt-1 block px-4 py-2 text-sm font-semibold text-center rounded-lg bg-primary text-primary-foreground hover:opacity-95 transition"
            >
              {t('ctaPrimary')}
            </a>
          </div>
        )}
      </div>
    </nav>
  );
}
