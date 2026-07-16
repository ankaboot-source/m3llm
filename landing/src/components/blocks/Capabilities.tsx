import { useEffect, useMemo, useState } from 'react';

import { capabilities, promises } from '../../i18n/content';
import type { Lang } from '../../i18n/ui';
import { useTranslations } from '../../i18n/utils';

const OfficialJasmine = ({ className }: { className?: string }) => (
  <svg width="16" height="16" viewBox="0 0 24 24" fill="currentColor" xmlns="http://www.w3.org/2000/svg" className={className}>
    <circle cx="12" cy="12" r="1.2" />
    <path d="M12.00 10.20 Q14.39 8.05 14.55 6.18 Q13.62 5.50 12.35 6.18 Q10.59 8.05 12.00 10.20 Z" />
    <path d="M13.71 11.44 Q16.50 13.05 18.33 12.63 Q18.68 11.53 17.64 10.53 Q15.32 9.43 13.71 11.44 Z" />
    <path d="M13.06 13.46 Q12.39 16.60 13.36 18.21 Q14.51 18.21 15.14 16.92 Q15.47 14.37 13.06 13.46 Z" />
    <path d="M10.94 13.46 Q7.75 13.80 6.51 15.21 Q6.87 16.31 8.30 16.50 Q10.82 16.03 10.94 13.46 Z" />
    <path d="M10.29 11.44 Q8.98 8.51 7.25 7.77 Q6.32 8.45 6.57 9.87 Q7.80 12.12 10.29 11.44 Z" />
  </svg>
);

const JasmineSpinner = ({ className }: { className?: string }) => (
  <span className={`jasmine-spinner ${className ?? ''}`} aria-hidden="true" />
);

function M3llmAvatar({ lang }: { lang: Lang }) {
  return (
    <img
      src="/m3llm-chechia.png"
      alt={lang === 'ar' ? 'm3llm' : 'm3llm'}
      className="m3llm-avatar shrink-0"
      width="36"
      height="28"
      loading="lazy"
    />
  );
}

type ChatLine = { role: 'user' | 'm3llm'; text: string };

function ChatPlayer({ chat, lang, isOpen }: { chat: ChatLine[]; lang: Lang; isOpen: boolean }) {
  const [visibleCount, setVisibleCount] = useState(0);
  const [isTyping, setIsTyping] = useState(false);

  useEffect(() => {
    if (!isOpen) {
      setVisibleCount(0);
      setIsTyping(false);
      return;
    }

    let cancelled = false;
    let timeouts: number[] = [];

    const revealNext = (count: number) => {
      if (cancelled || count >= chat.length) return;
      const line = chat[count];
      if (!line) return;

      if (line.role === 'user') {
        setVisibleCount(count + 1);
        timeouts.push(window.setTimeout(() => revealNext(count + 1), 400));
      } else {
        setIsTyping(true);
        timeouts.push(window.setTimeout(() => {
          if (cancelled) return;
          setIsTyping(false);
          setVisibleCount(count + 1);
          timeouts.push(window.setTimeout(() => revealNext(count + 1), 400));
        }, 3000));
      }
    };

    revealNext(0);

    return () => {
      cancelled = true;
      timeouts.forEach((id) => window.clearTimeout(id));
    };
  }, [isOpen, chat]);

  return (
    <div className="promise-chat">
      {chat.slice(0, visibleCount).map((line, idx) =>
        line.role === 'user' ? (
          <div key={idx} className="chat-bubble chat-bubble-user">
            <span className="chat-text">{line.text}</span>
          </div>
        ) : (
          <div key={idx} className="chat-bubble">
            <M3llmAvatar lang={lang} />
            <span className="chat-text">{line.text}</span>
          </div>
        )
      )}

      {isTyping && (
        <div className="chat-typing">
          <M3llmAvatar lang={lang} />
          <div className="chat-typing-bubble">
            <JasmineSpinner />
          </div>
        </div>
      )}
    </div>
  );
}


export default function Capabilities({ lang }: { lang: Lang }) {
  const t = useTranslations(lang);
  const signupUrl = 'https://m3llm.cafe/auth?tab=signup';

  // Compute default open key: the first capability of the first promise group.
  const defaultOpenKey = useMemo(() => {
    const firstPromise = promises[0];
    if (!firstPromise) return null;
    const firstCap = capabilities.find((c) => c.promise === firstPromise.id);
    return firstCap ? `${firstPromise.id}-${firstCap.titleFr}` : null;
  }, []);

  const [openKey, setOpenKey] = useState<string | null>(defaultOpenKey);

  const toggle = (key: string) => {
    setOpenKey((prev) => (prev === key ? null : key));
  };

  return (
    <section id="capabilities" className="py-16 px-4 animate-fade-rise">
      <div className="max-w-5xl mx-auto">
        <h2 className="section-heading text-center mb-3">{t('capabilitiesHeading')}</h2>
        <p className="text-center text-muted-foreground mb-12 max-w-2xl mx-auto leading-relaxed">
          {t('capabilitiesSubheading')}
        </p>

        <div className="space-y-12">
          {promises.map((promise) => {
            const groupCaps = capabilities.filter((c) => c.promise === promise.id);
            const pTitle = lang === 'ar' ? promise.titleAr : promise.titleFr;

            return (
              <div key={promise.id} className="promise-group">
                <div className="promise-header mb-5">
                  <span className="promise-icon" aria-hidden="true">{promise.icon}</span>
                  <h3 className="promise-title">{pTitle}</h3>
                  <div className="promise-line" aria-hidden="true" />
                </div>

                <div className="grid grid-cols-1 gap-4">
                  {groupCaps.map((cap) => {
                    const key = `${promise.id}-${cap.titleFr}`;
                    const isOpen = openKey === key;
                    const title = lang === 'ar' ? cap.titleAr : cap.titleFr;
                    const hook = lang === 'ar' ? cap.hookAr : cap.hookFr;
                    const story = lang === 'ar' ? cap.storyAr : cap.storyFr;
                    const chat = lang === 'ar' ? cap.chatAr : cap.chatFr;
                    const value = lang === 'ar' ? cap.valueAr : cap.valueFr;
                    const cta = lang === 'ar' ? cap.ctaAr : cap.ctaFr;

                    return (
                      <div
                        key={key}
                        id={`cap-${cap.titleFr.replace(/[^a-zA-Z0-9]/g, '-').toLowerCase()}`}
                        className={`promise-card promise-card-horizontal ${isOpen ? 'promise-card-open' : ''}`}
                        onClick={() => toggle(key)}
                        role="button"
                        tabIndex={0}
                        onKeyDown={(e) => {
                          if (e.key === 'Enter' || e.key === ' ') {
                            e.preventDefault();
                            toggle(key);
                          }
                        }}
                        aria-expanded={isOpen}
                      >
                        <div className="promise-card-accent" aria-hidden="true" />

                        {/* Left column: always visible summary */}
                        <div className="promise-summary">
                          <div className="promise-card-header">
                            <span className="promise-emoji" aria-hidden="true">{cap.emoji}</span>
                            <h4 className="promise-card-title">{title}</h4>
                            <p className="promise-card-hook">{hook}</p>
                            <div className="promise-chevron">
                              <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                                <path d="m6 9 6 6 6-6" />
                              </svg>
                            </div>
                          </div>
                        </div>

                        {/* Right column: expanded detail */}
                        <div className={`promise-expand-horizontal ${isOpen ? 'open' : ''}`}>
                          <div className="promise-detail-inner">
                            {cap.photo && (
                              <img
                                src={cap.photo}
                                alt={title}
                                className="promise-photo"
                                loading="lazy"
                              />
                            )}
                            <p className="promise-story">{story}</p>

                            <ChatPlayer chat={chat} lang={lang} isOpen={isOpen} />

                            <div className="promise-value">
                              <OfficialJasmine className="promise-value-jasmine" />
                              <span>{value}</span>
                            </div>

                            <a
                              href={signupUrl}
                              className="jasmine-hover promise-cta"
                              onClick={(e) => e.stopPropagation()}
                            >
                              {cta}
                            </a>
                          </div>
                        </div>
                      </div>
                    );
                  })}
                </div>
              </div>
            );
          })}
        </div>
      </div>
    </section>
  );
}
