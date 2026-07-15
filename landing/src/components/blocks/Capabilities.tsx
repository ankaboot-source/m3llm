import { useState } from 'react';

import { Check } from 'lucide-react';

import { capabilities } from '../../i18n/content';
import type { Lang } from '../../i18n/ui';
import { useTranslations } from '../../i18n/utils';


export default function Capabilities({ lang }: { lang: Lang }) {
  const t = useTranslations(lang);
  const signupUrl = 'https://m3llm.cafe/auth?tab=signup';
  const [openIndex, setOpenIndex] = useState<number | null>(null);

  const toggle = (i: number) => {
    setOpenIndex((prev) => (prev === i ? null : i));
  };

  return (
    <section id="capabilities" className="py-16 px-4 animate-fade-rise">
      <div className="max-w-5xl mx-auto">
        <h2 className="section-heading text-center mb-3">{t('capabilitiesHeading')}</h2>
        <p className="text-center text-muted-foreground mb-10 max-w-2xl mx-auto">
          {t('capabilitiesSubheading')}
        </p>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-5 stagger-children">
          {capabilities.map((cap, i) => {
            const isOpen = openIndex === i;
            const title = lang === 'ar' ? cap.titleAr : cap.titleFr;
            const story = lang === 'ar' ? cap.storyAr : cap.storyFr;
            const usecases = lang === 'ar' ? cap.usecasesAr : cap.usecasesFr;
            const value = lang === 'ar' ? cap.valueAr : cap.valueFr;
            const teaser = story.length > 80 ? story.slice(0, 80).trim() + '…' : story;

            return (
              <div
                key={i}
                className={`cap-card rounded-2xl border border-border bg-card p-6 cursor-pointer ${isOpen ? 'cap-card-expanded' : ''}`}
                onClick={() => toggle(i)}
                role="button"
                tabIndex={0}
                onKeyDown={(e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); toggle(i); } }}
                aria-expanded={isOpen}
              >
                <div className="flex items-start gap-4">
                  <span className="text-4xl shrink-0" aria-hidden="true">{cap.emoji}</span>
                  <div className="flex-1 min-w-0">
                    <div className="flex flex-wrap items-center gap-2 mb-1">
                      <h3 className="font-semibold text-lg leading-tight">{title}</h3>
                    </div>
                    <div className="flex flex-wrap gap-2 text-xs text-muted-foreground mb-2">
                      <span className="inline-flex items-center rounded-full bg-muted px-2 py-0.5">{t('metaFree')}</span>
                      <span className="inline-flex items-center rounded-full bg-muted px-2 py-0.5">{t('metaDialect')}</span>
                    </div>
                    <p className="text-sm text-muted-foreground leading-relaxed">
                      {isOpen ? story : teaser}
                    </p>
                  </div>
                  <span className={`text-muted-foreground shrink-0 transition-transform duration-300 ${isOpen ? 'rotate-180' : ''}`} aria-hidden="true">
                    <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="m6 9 6 6 6-6"/></svg>
                  </span>
                </div>

                <div className="cap-expand-content">
                  <div className="pl-0 md:pl-[3.5rem]">
                    <ul className="space-y-2 mb-4">
                      {usecases.map((item, idx) => (
                        <li key={idx} className="flex items-start gap-2 text-sm">
                          <span className="inline-flex items-center justify-center rounded-full bg-primary/10 text-primary shrink-0 mt-0.5 w-5 h-5">
                            <Check className="w-3 h-3" />
                          </span>
                          <span>{item}</span>
                        </li>
                      ))}
                    </ul>
                    <div className="rounded-xl bg-muted/60 border border-border/60 p-3 mb-4">
                      <p className="text-sm font-medium text-foreground">{value}</p>
                    </div>
                    <a
                      href={signupUrl}
                      className="cap-jasmine-btn inline-flex items-center justify-center rounded-xl bg-primary text-primary-foreground px-5 py-2.5 text-sm font-semibold hover:opacity-90 transition relative"
                      onClick={(e) => e.stopPropagation()}
                    >
                      <span className="relative z-10">{t('ctaPrimary')}</span>
                      <span className="jasmine-icon" aria-hidden="true">
                        <svg width="44" height="44" viewBox="0 0 24 24" fill="currentColor" xmlns="http://www.w3.org/2000/svg">
                          <path d="M12 2c-.3 2.5-1.5 4.5-3.5 6 2 1.5 3.2 3.5 3.5 6 .3-2.5 1.5-4.5 3.5-6-2-1.5-3.2-3.5-3.5-6z"/>
                          <path d="M12 10c-.3 2.5-1.5 4.5-3.5 6 2 1.5 3.2 3.5 3.5 6 .3-2.5 1.5-4.5 3.5-6-2-1.5-3.2-3.5-3.5-6z"/>
                          <path d="M4 8c-.2 1.8-1 3.2-2.5 4.3C3 13.4 3.8 14.8 4 16.6c.2-1.8 1-3.2 2.5-4.3C5 11.2 4.2 9.8 4 8z"/>
                          <path d="M20 8c-.2 1.8-1 3.2-2.5 4.3C19 13.4 19.8 14.8 20 16.6c.2-1.8 1-3.2 2.5-4.3C21 11.2 20.2 9.8 20 8z"/>
                        </svg>
                      </span>
                    </a>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      </div>
    </section>
  );
}
