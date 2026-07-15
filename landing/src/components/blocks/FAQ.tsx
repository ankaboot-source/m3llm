import { useState } from 'react';

import { faqEntries } from '../../i18n/content';
import type { Lang } from '../../i18n/ui';
import { useTranslations } from '../../i18n/utils';
import ObfuscatedEmail from '../ObfuscatedEmail';

export default function FAQ({ lang }: { lang: Lang }) {
  const t = useTranslations(lang);
  const [openIndex, setOpenIndex] = useState<number | null>(null);

  const toggle = (i: number) => {
    setOpenIndex((prev) => (prev === i ? null : i));
  };

  const renderAnswer = (text: string) => {
    // The FAQ answer in content.ts contains aslema@m3llm.cafe in plain text.
    // Replace it with the JS-encoded ObfuscatedEmail component so the email
    // address never appears in the pre-rendered HTML.
    const emailPlain = 'aslema@m3llm.cafe';
    if (!text.includes(emailPlain)) {
      return <p className="text-sm md:text-base text-muted-foreground leading-relaxed">{text}</p>;
    }
    const parts = text.split(emailPlain);
    return (
      <p className="text-sm md:text-base text-muted-foreground leading-relaxed">
        {parts.map((part, idx) => (
          <span key={idx}>
            {part}
            {idx < parts.length - 1 && (
              <ObfuscatedEmail className="text-foreground underline decoration-primary/50 hover:decoration-primary" />
            )}
          </span>
        ))}
      </p>
    );
  };

  return (
    <section id="faq" className="py-16 px-4 animate-fade-rise">
      <div className="max-w-3xl mx-auto">
        <h2 className="section-heading text-center mb-10">{t('faqHeading')}</h2>
        <div className="stagger-children">
          {faqEntries.map((entry, i) => {
            const isOpen = openIndex === i;
            const q = lang === 'ar' ? entry.qAr : entry.qFr;
            const a = lang === 'ar' ? entry.aAr : entry.aFr;

            return (
              <div key={i} className={`faq-item ${isOpen ? 'open' : ''}`}>
                <button
                  className="w-full flex items-center justify-between gap-4 py-4 text-left"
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
