// PATCH m3llm — transparence du menu principal
// Diff vs main : la pilule desktop et le bouton hamburger passent de
// `bg-card/80` / `bg-card/90` à `bg-card/55` + `backdrop-blur-xl`, bordure adoucie.
// Les groupes du dropdown suivent la nouvelle catégorisation à 3 promesses (p.groups).
import { useEffect, useRef, useState } from 'react';

import { capabilities, promises } from '../i18n/content';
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

  // Smooth scroll to anchor
  const scrollTo = (id: string) => {
    const el = document.getElementById(id);
    if (el) {
      el.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }
    setDropdownOpen(false);
    setOpen(false);
  };

  const baseItemClasses =
    'block px-4 py-2 text-sm font-medium text-foreground/80 hover:text-foreground hover:bg-primary/10 rounded-lg transition cursor-pointer';

  const groupCapsOf = (p: (typeof promises)[number]) =>
    capabilities.filter((c) => p.groups.includes(c.promise));

  const desktopItems = (
    <>
      <a
        href="#made-in-tunisia"
        className="px-3 py-1.5 text-sm font-medium text-foreground/80 hover:text-foreground transition rounded-lg hover:bg-primary/10"
        onClick={(e) => {
          e.preventDefault();
          scrollTo('made-in-tunisia');
        }}
      >
        {t('navValues')}
      </a>

      <div
        className="relative"
        onMouseEnter={() => setDropdownOpen(true)}
        onMouseLeave={() => setDropdownOpen(false)}
      >
        <button
          type="button"
          className="px-3 py-1.5 text-sm font-medium text-foreground/80 hover:text-foreground transition rounded-lg hover:bg-primary/10"
          onClick={() => {
            scrollTo('capabilities');
            setDropdownOpen(false);
          }}
          onMouseEnter={() => setDropdownOpen(true)}
          onFocus={() => setDropdownOpen(true)}
          aria-expanded={dropdownOpen}
        >
          {t('navCapabilities')}
        </button>
        <div
          className={`absolute top-full mt-1 ${isAr ? 'right-0' : 'left-1/2 -translate-x-1/2'} min-w-[20rem] max-w-[24rem] max-h-[70vh] overflow-y-auto rounded-xl border border-border/60 bg-card shadow-xl p-3 z-50 ${dropdownOpen ? 'block' : 'hidden'}`}
        >
          {promises.map((p) => {
            const pLabel = lang === 'ar' ? p.titleAr : p.titleFr;
            return (
              <div key={p.id} className="mb-2">
                <div className="px-2 py-1 text-xs font-medium uppercase tracking-wider text-muted-foreground flex items-center gap-1.5">
                  <span aria-hidden="true" className="opacity-70">{p.icon}</span>
                  <span>{pLabel}</span>
                </div>
                {groupCapsOf(p).map((cap) => {
                  const capLabel = lang === 'ar' ? cap.titleAr : cap.titleFr;
                  const anchorId = `cap-${cap.titleFr.replace(/[^a-zA-Z0-9]/g, '-').toLowerCase()}`;
                  return (
                    <a
                      key={anchorId}
                      href={`#${anchorId}`}
                      className={`${baseItemClasses} flex items-center gap-2`}
                      onClick={(e) => {
                        e.preventDefault();
                        scrollTo(anchorId);
                      }}
                    >
                      <span aria-hidden="true">{cap.emoji}</span>
                      <span>{capLabel}</span>
                    </a>
                  );
                })}
              </div>
            );
          })}
        </div>
      </div>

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
      className="fixed top-4 left-4 z-50 md:left-1/2 md:-translate-x-1/2"
      aria-label={isAr ? 'التنقل السريع' : 'Navigation rapide'}
    >
      {/* Desktop menu — pilule translucide */}
      <div className="hidden md:flex items-center gap-1 px-2 py-1.5 rounded-full border border-border/50 bg-card/55 backdrop-blur-xl shadow-sm supports-[backdrop-filter]:bg-card/55">
        {desktopItems}
      </div>

      {/* Mobile hamburger */}
      <div className="md:hidden">
        <button
          type="button"
          onClick={() => setOpen((v) => !v)}
          className="flex items-center justify-center w-10 h-10 rounded-full border border-border/50 bg-card/60 backdrop-blur-xl shadow-sm"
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
          <div className={`absolute top-full mt-2 ${isAr ? 'right-0' : 'left-0'} min-w-[20rem] max-w-[24rem] max-h-[70vh] overflow-y-auto rounded-xl border border-border/60 bg-card shadow-xl p-3 flex flex-col gap-1`}>
            <a
              href="#made-in-tunisia"
              className={baseItemClasses}
              onClick={(e) => {
                e.preventDefault();
                scrollTo('made-in-tunisia');
              }}
            >
              {t('navValues')}
            </a>
            {promises.map((p) => {
              const pLabel = lang === 'ar' ? p.titleAr : p.titleFr;
              return (
                <div key={p.id} className="mb-2">
                  <div className="px-2 py-1 text-xs font-medium uppercase tracking-wider text-muted-foreground flex items-center gap-1.5">
                    <span aria-hidden="true" className="opacity-70">{p.icon}</span>
                    <span>{pLabel}</span>
                  </div>
                  {groupCapsOf(p).map((cap) => {
                    const capLabel = lang === 'ar' ? cap.titleAr : cap.titleFr;
                    const anchorId = `cap-${cap.titleFr.replace(/[^a-zA-Z0-9]/g, '-').toLowerCase()}`;
                    return (
                      <a
                        key={anchorId}
                        href={`#${anchorId}`}
                        className={`${baseItemClasses} flex items-center gap-2`}
                        onClick={(e) => {
                          e.preventDefault();
                          scrollTo(anchorId);
                        }}
                      >
                        <span aria-hidden="true">{cap.emoji}</span>
                        <span>{capLabel}</span>
                      </a>
                    );
                  })}
                </div>
              );
            })}
            <div className="my-1 h-px bg-border" />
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
