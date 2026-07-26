// PATCH m3llm — section « m3llm vous rend service, pour de vrai. »
// Diff vs main : les cartes accordéon empilées deviennent un sélecteur
// deux colonnes — liste des cas d'usage groupés par promesse (3 groupes) à
// gauche, panneau de conversation jouée en direct à droite.
//   - titre de la promesse résumée (cap.value) en en-tête du panneau
//   - jasmin animé comme marqueur de sélection et comme indicateur de frappe
//   - avatar du chat = la chechia seule, non rognée (comme aujourd'hui)
//   - hiérarchie : titre du cas d'usage > libellé de catégorie
import { useEffect, useMemo, useState } from 'react';

import { capabilities, promises } from '../../i18n/content';
import type { Lang } from '../../i18n/ui';
import { useTranslations } from '../../i18n/utils';

const OfficialJasmine = ({ className, size = 16 }: { className?: string; size?: number }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="currentColor" xmlns="http://www.w3.org/2000/svg" className={className}>
    <circle cx="12" cy="12" r="1.2" />
    <path d="M12.00 10.20 Q14.39 8.05 14.55 6.18 Q13.62 5.50 12.35 6.18 Q10.59 8.05 12.00 10.20 Z" />
    <path d="M13.71 11.44 Q16.50 13.05 18.33 12.63 Q18.68 11.53 17.64 10.53 Q15.32 9.43 13.71 11.44 Z" />
    <path d="M13.06 13.46 Q12.39 16.60 13.36 18.21 Q14.51 18.21 15.14 16.92 Q15.47 14.37 13.06 13.46 Z" />
    <path d="M10.94 13.46 Q7.75 13.80 6.51 15.21 Q6.87 16.31 8.30 16.50 Q10.82 16.03 10.94 13.46 Z" />
    <path d="M10.29 11.44 Q8.98 8.51 7.25 7.77 Q6.32 8.45 6.57 9.87 Q7.80 12.12 10.29 11.44 Z" />
  </svg>
);

const JasmineSvg = ({ className, size = 24 }: { className?: string; size?: number }) => (
  <svg
    width={size}
    height={size}
    viewBox="0 0 24 24"
    fill="currentColor"
    xmlns="http://www.w3.org/2000/svg"
    className={className}
  >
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

type ChatLine = { role: 'user' | 'm3llm'; text: string; image?: string; imageAlt?: string };

function ChatPlayer({ chat, lang, playKey }: { chat: ChatLine[]; lang: Lang; playKey: string }) {
  const [visibleCount, setVisibleCount] = useState(0);
  const [isTyping, setIsTyping] = useState(false);

  useEffect(() => {
    let cancelled = false;
    const timeouts: number[] = [];
    setVisibleCount(0);
    setIsTyping(false);

    const revealNext = (count: number) => {
      if (cancelled || count >= chat.length) return;
      const line = chat[count];
      if (!line) return;

      if (line.role === 'user') {
        setVisibleCount(count + 1);
        timeouts.push(window.setTimeout(() => revealNext(count + 1), 700));
      } else {
        setIsTyping(true);
        timeouts.push(window.setTimeout(() => {
          if (cancelled) return;
          setIsTyping(false);
          setVisibleCount(count + 1);
          timeouts.push(window.setTimeout(() => revealNext(count + 1), 900));
        }, 1800));
      }
    };

    timeouts.push(window.setTimeout(() => revealNext(0), 350));

    return () => {
      cancelled = true;
      timeouts.forEach((id) => window.clearTimeout(id));
    };
  }, [playKey, chat]);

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
            <div className="chat-bubble-content">
              <span className="chat-text">{line.text}</span>
              {line.image && (
                <img
                  src={line.image}
                  alt={line.imageAlt ?? ''}
                  className="chat-image"
                  loading="lazy"
                />
              )}
            </div>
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

  // Cas d'usage groupés par promesse, dans l'ordre des promesses.
  const grouped = useMemo(
    () =>
      promises.map((p) => ({
        promise: p,
        caps: capabilities.filter((c) => p.groups.includes(c.promise)),
      })),
    []
  );

  const [selected, setSelected] = useState(0);
  const cap = capabilities[selected] ?? capabilities[0];
  const indexOf = (c: (typeof capabilities)[number]) => capabilities.indexOf(c);

  const title = lang === 'ar' ? cap.titleAr : cap.titleFr;
  const hook = lang === 'ar' ? cap.hookAr : cap.hookFr;
  const chat = lang === 'ar' ? cap.chatAr : cap.chatFr;
  const value = lang === 'ar' ? cap.valueAr : cap.valueFr;
  const cta = lang === 'ar' ? cap.ctaAr : cap.ctaFr;

  const [inputValue, setInputValue] = useState('');
  const handleInputRedirect = () => { window.location.href = signupUrl; };

  return (
    <section id="capabilities" className="py-16 px-4 animate-fade-rise">
      <div className="max-w-6xl mx-auto">
        <h2 className="section-heading text-center mb-3">{t('capabilitiesHeading')}</h2>
        <p className="text-center text-muted-foreground mb-12 max-w-2xl mx-auto leading-relaxed">
          {t('capabilitiesSubheading')}
        </p>

        <div className="grid grid-cols-1 md:grid-cols-[20rem_minmax(0,1fr)] gap-8 items-start">
          {/* Colonne gauche : promesses + cas d'usage */}
          <div className="flex flex-col gap-6">
            {grouped.map(({ promise, caps }) => (
              <div key={promise.id} className="flex flex-col gap-1.5">
                <div className="flex items-center gap-2 px-1.5 pb-1">
                  <span aria-hidden="true" className="text-xs opacity-70">{promise.icon}</span>
                  <span className={`text-xs font-medium text-muted-foreground ${lang !== 'ar' ? 'uppercase tracking-[0.09em]' : ''}`}>
                    {lang === 'ar' ? promise.titleAr : promise.titleFr}
                  </span>
                  <span className="flex-1 h-px bg-border/60" aria-hidden="true" />
                </div>

                {caps.map((c) => {
                  const i = indexOf(c);
                  const isActive = i === selected;
                  const anchorId = `cap-${c.titleFr.replace(/[^a-zA-Z0-9]/g, '-').toLowerCase()}`;
                  return (
                    <button
                      key={anchorId}
                      id={anchorId}
                      type="button"
                      onClick={() => setSelected(i)}
                      aria-pressed={isActive}
                      className={`capability-card relative w-full text-start flex items-center gap-2.5 px-3.5 py-3 rounded-xl border text-lg leading-tight transition ${
                        isActive
                          ? 'border-border bg-primary/10 font-semibold'
                          : 'border-border/50 hover:border-border hover:bg-primary/5'
                      }`}
                    >
                      <span className="flex-1"><span aria-hidden="true">{c.emoji}</span> {lang === 'ar' ? c.titleAr : c.titleFr}</span>
                      {isActive ? (
                        <OfficialJasmine size={18} className="jasmine-spinner-static shrink-0 text-[color:var(--chechia-red,#952328)]" />
                      ) : (
                        <span className="capability-card-jasmine shrink-0 text-[color:var(--chechia-red,#952328)]" aria-hidden="true">
                          <OfficialJasmine size={16} />
                        </span>
                      )}
                    </button>
                  );
                })}
              </div>
            ))}
          </div>

          {/* Colonne droite : la conversation */}
          <div className="md:sticky md:top-20 rounded-3xl border border-border bg-background shadow-lg overflow-hidden">
            <div className="flex items-center gap-3 px-6 py-4 border-b border-border/60 bg-card">
              <img src="/m3llm-chechia.png" alt="m3llm" width="32" height="25" className="shrink-0" />
              <span className="font-bold text-pretty">{value}</span>
            </div>

            <div className="px-7 py-6 min-h-[30rem]">
              <p className="text-sm text-muted-foreground mb-4">{hook}</p>
              <ChatPlayer chat={chat} lang={lang} playKey={`${selected}-${lang}`} />
            </div>

            <div className="flex flex-wrap items-center justify-between gap-4 px-7 py-4 border-t border-border/60 bg-card">
              <div
                className="hero-input-premium hero-input-premium-sm flex items-center gap-2 flex-1 min-w-[12rem] cursor-text"
                onClick={() => {
                  const input = document.getElementById('capability-input') as HTMLInputElement | null;
                  input?.focus();
                }}
              >
                <input
                  id="capability-input"
                  type="text"
                  value={inputValue}
                  onChange={(e) => setInputValue(e.target.value)}
                  placeholder={t('capabilitiesInputPlaceholder')}
                  className="flex-1 bg-transparent outline-none text-foreground placeholder:text-muted-foreground"
                  onKeyDown={(e) => { if (e.key === 'Enter') handleInputRedirect(); }}
                />
                <button
                  onClick={handleInputRedirect}
                  className="hero-send-btn hero-send-btn-sm text-primary shrink-0"
                  aria-label="Send"
                >
                  <JasmineSvg size={20} />
                </button>
              </div>
              <a href={signupUrl} className="jasmine-hover inline-flex items-center rounded-lg bg-primary text-primary-foreground px-5 py-2 text-sm font-semibold hover:opacity-95 transition">
                {cta}
              </a>
            </div>
          </div>
        </div>

        <span className="sr-only">{title}</span>
      </div>
    </section>
  );
}
