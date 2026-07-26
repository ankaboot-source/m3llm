import { useState } from 'react';

import { faqEntries } from '../../i18n/content';
import type { Lang } from '../../i18n/ui';
import { useTranslations } from '../../i18n/utils';
import ObfuscatedEmail from '../ObfuscatedEmail';

const JasmineIcon = ({ className, size = 20 }: { className?: string; size?: number }) => (
  <svg
    width={size}
    height={size}
    viewBox="0 0 24 24"
    fill="currentColor"
    xmlns="http://www.w3.org/2000/svg"
    className={className}
    aria-hidden="true"
  >
    <circle cx="12" cy="12" r="1.2" />
    <path d="M12.00 10.20 Q14.39 8.05 14.55 6.18 Q13.62 5.50 12.35 6.18 Q10.59 8.05 12.00 10.20 Z" />
    <path d="M13.71 11.44 Q16.50 13.05 18.33 12.63 Q18.68 11.53 17.64 10.53 Q15.32 9.43 13.71 11.44 Z" />
    <path d="M13.06 13.46 Q12.39 16.60 13.36 18.21 Q14.51 18.21 15.14 16.92 Q15.47 14.37 13.06 13.46 Z" />
    <path d="M10.94 13.46 Q7.75 13.80 6.51 15.21 Q6.87 16.31 8.30 16.50 Q10.82 16.03 10.94 13.46 Z" />
    <path d="M10.29 11.44 Q8.98 8.51 7.25 7.77 Q6.32 8.45 6.57 9.87 Q7.80 12.12 10.29 11.44 Z" />
  </svg>
);

export default function FAQ({ lang }: { lang: Lang }) {
  const t = useTranslations(lang);
  const [openIndex, setOpenIndex] = useState<number | null>(null);

  const toggle = (i: number) => {
    setOpenIndex((prev) => (prev === i ? null : i));
  };

  // Plain-text emails that appear in FAQ answers and must be replaced with the
  // JS-encoded ObfuscatedEmail component so the address never appears in the
  // pre-rendered HTML. Order does not matter; longest-first avoids partial
  // overlaps, but these two share no common substring.
  const OBFUSCATED_EMAILS = ['aslema@m3llm.cafe', 'contact@ankaboot.io'];

  const renderAnswer = (text: string) => {
    const present = OBFUSCATED_EMAILS.filter((e) => text.includes(e));
    if (present.length === 0) {
      return <p className="text-sm md:text-base text-muted-foreground leading-relaxed">{text}</p>;
    }
    const regex = new RegExp(`(${present.map((e) => e.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).join('|')})`, 'g');
    const parts = text.split(regex);
    return (
      <p className="text-sm md:text-base text-muted-foreground leading-relaxed">
        {parts.map((part, idx) =>
          present.includes(part) ? (
            <ObfuscatedEmail
              key={idx}
              email={part}
              className="text-foreground underline decoration-primary/50 hover:decoration-primary"
            />
          ) : (
            <span key={idx}>{part}</span>
          )
        )}
      </p>
    );
  };

  return (
    <section id="faq" className="py-20 px-4 animate-fade-rise faq-section">
      <div className="max-w-3xl mx-auto faq-container">
        <div className="text-center mb-12">
          <div className="inline-flex items-center justify-center gap-2.5 mb-4">
            <span className="faq-jasmine-accent">
              <JasmineIcon size={22} />
            </span>
            <h2 className="section-heading">{t('faqHeading')}</h2>
            <span className="faq-jasmine-accent">
              <JasmineIcon size={22} />
            </span>
          </div>
          <p className="text-sm text-muted-foreground max-w-lg mx-auto">
            {lang === 'ar'
              ? 'كل اللي تحب تعرفو على m3llm، في مكان واحد.'
              : 'Tout ce que vous voulez savoir sur m3llm, au même endroit.'}
          </p>
        </div>

        <div className="stagger-children faq-list">
          {faqEntries.map((entry, i) => {
            const isOpen = openIndex === i;
            const q = lang === 'ar' ? entry.qAr : entry.qFr;
            const a = lang === 'ar' ? entry.aAr : entry.aFr;

            return (
              <div key={i} className={`faq-item ${isOpen ? 'open' : ''}`}>
                <button
                  className="w-full flex items-center justify-between gap-4 py-5 text-start faq-question"
                  onClick={() => toggle(i)}
                  aria-expanded={isOpen}
                >
                  <span className="font-semibold text-base md:text-lg leading-snug">{q}</span>
                  <span className="faq-chevron text-muted-foreground shrink-0" aria-hidden="true">
                    <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                      <path d="m6 9 6 6 6-6" />
                    </svg>
                  </span>
                </button>
                <div className="faq-answer">{renderAnswer(a)}</div>
              </div>
            );
          })}
        </div>
      </div>
    </section>
  );
}
