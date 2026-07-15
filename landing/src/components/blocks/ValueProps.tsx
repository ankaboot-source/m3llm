import { useEffect, useRef, useState } from 'react';

import type { Lang } from '../../i18n/ui';
import { useTranslations } from '../../i18n/utils';

const IndependenceIcon = ({ className }: { className?: string }) => (
  <svg
    className={className}
    viewBox="0 0 64 64"
    fill="none"
    xmlns="http://www.w3.org/2000/svg"
    aria-hidden="true"
  >
    {/* broken chain links */}
    <g stroke="currentColor" strokeWidth="4" strokeLinecap="round">
      <path d="M18 24c-4.4 0-8-3.6-8-8s3.6-8 8-8 8 3.6 8 8" opacity={0.85} />
      <path d="M38 56c-4.4 0-8-3.6-8-8s3.6-8 8-8 8 3.6 8 8" opacity={0.85} />
      <path d="M22 26l8 8" />
      <path d="M34 38l8 8" />
    </g>
    {/* slash through a stylized globe/US silhouette */}
    <circle cx="46" cy="22" r="10" stroke="currentColor" strokeWidth="3" opacity={0.5} />
    <path d="M38 14L54 30" stroke="currentColor" strokeWidth="3" strokeLinecap="round" />
  </svg>
);

const ServerHomeIcon = ({ className }: { className?: string }) => (
  <svg
    className={className}
    viewBox="0 0 64 64"
    fill="none"
    xmlns="http://www.w3.org/2000/svg"
    aria-hidden="true"
  >
    {/* server rack */}
    <rect x="12" y="10" width="40" height="44" rx="4" stroke="currentColor" strokeWidth="3" />
    <path d="M12 22h40" stroke="currentColor" strokeWidth="2" />
    <path d="M12 34h40" stroke="currentColor" strokeWidth="2" />
    <path d="M12 46h40" stroke="currentColor" strokeWidth="2" />
    <circle cx="20" cy="16" r="2" fill="currentColor" />
    <circle cx="20" cy="28" r="2" fill="currentColor" />
    <circle cx="20" cy="40" r="2" fill="currentColor" />
    <circle cx="20" cy="52" r="2" fill="currentColor" />
    {/* home / tunisia shield overlay */}
    <path
      d="M46 14c0-4-4-8-10-8s-10 4-10 8c0 10 10 20 10 20s10-10 10-20z"
      fill="currentColor"
      opacity={0.2}
    />
  </svg>
);

const ToolboxIcon = ({ className }: { className?: string }) => (
  <svg
    className={className}
    viewBox="0 0 64 64"
    fill="none"
    xmlns="http://www.w3.org/2000/svg"
    aria-hidden="true"
  >
    {/* toolbox body */}
    <rect x="8" y="22" width="48" height="34" rx="4" stroke="currentColor" strokeWidth="3" />
    <path d="M24 22v-6a8 8 0 0 1 16 0v6" stroke="currentColor" strokeWidth="3" />
    <path d="M26 34h12" stroke="currentColor" strokeWidth="3" strokeLinecap="round" />
    {/* tool badges */}
    <rect x="14" y="42" width="10" height="8" rx="2" fill="currentColor" opacity={0.25} />
    <rect x="27" y="42" width="10" height="8" rx="2" fill="currentColor" opacity={0.25} />
    <rect x="40" y="42" width="10" height="8" rx="2" fill="currentColor" opacity={0.25} />
  </svg>
);

const PrivacyIcon = ({ className }: { className?: string }) => (
  <svg
    className={className}
    viewBox="0 0 64 64"
    fill="none"
    xmlns="http://www.w3.org/2000/svg"
    aria-hidden="true"
  >
    {/* shield */}
    <path
      d="M32 6L10 16v14c0 14 9.5 24 22 28 12.5-4 22-14 22-28V16L32 6z"
      stroke="currentColor"
      strokeWidth="3"
      strokeLinecap="round"
      strokeLinejoin="round"
      fill="currentColor"
      fillOpacity={0.1}
    />
    {/* lock */}
    <rect x="22" y="28" width="20" height="16" rx="3" stroke="currentColor" strokeWidth="3" fill="currentColor" fillOpacity={0.2} />
    <path d="M26 28v-5a6 6 0 0 1 12 0v5" stroke="currentColor" strokeWidth="3" strokeLinecap="round" />
    <circle cx="32" cy="36" r="2" fill="currentColor" />
    <path d="M32 38v4" stroke="currentColor" strokeWidth="2" strokeLinecap="round" />
  </svg>
);

const HonestyIcon = ({ className }: { className?: string }) => (
  <svg
    className={className}
    viewBox="0 0 64 64"
    fill="none"
    xmlns="http://www.w3.org/2000/svg"
    aria-hidden="true"
  >
    {/* heart / hand with a check */}
    <path
      d="M32 56C20 46 8 38 8 26a12 12 0 0 1 24-4 12 12 0 0 1 24 4c0 12-12 20-24 30z"
      stroke="currentColor"
      strokeWidth="3"
      strokeLinecap="round"
      strokeLinejoin="round"
      fill="currentColor"
      fillOpacity={0.1}
    />
    <path d="M24 28l6 6 12-12" stroke="currentColor" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round" />
  </svg>
);

const VoiceIcon = ({ className }: { className?: string }) => (
  <svg
    className={className}
    viewBox="0 0 64 64"
    fill="none"
    xmlns="http://www.w3.org/2000/svg"
    aria-hidden="true"
  >
    {/* microphone + sound waves */}
    <rect x="24" y="12" width="16" height="28" rx="8" stroke="currentColor" strokeWidth="3" fill="currentColor" fillOpacity={0.08} />
    <path d="M32 40v8" stroke="currentColor" strokeWidth="3" strokeLinecap="round" />
    <path d="M24 48h16" stroke="currentColor" strokeWidth="3" strokeLinecap="round" />
    <path d="M16 28c0 8 7 15 16 15s16-7 16-15" stroke="currentColor" strokeWidth="3" strokeLinecap="round" fill="none" />
    <path d="M52 24c1.5 3 2 6 2 9" stroke="currentColor" strokeWidth="3" strokeLinecap="round" opacity={0.7} />
    <path d="M58 20c2.5 5 3 10 3 15" stroke="currentColor" strokeWidth="3" strokeLinecap="round" opacity={0.5} />
  </svg>
);

export default function ValueProps({ lang }: { lang: Lang }) {
  const t = useTranslations(lang);
  const [modalOpen, setModalOpen] = useState(false);
  const [playing, setPlaying] = useState(false);
  const notifRef = useRef<HTMLAudioElement | null>(null);
  const greetRef = useRef<HTMLAudioElement | null>(null);

  const openModal = () => setModalOpen(true);
  const closeModal = () => {
    setModalOpen(false);
    stopAudio();
  };

  const stopAudio = () => {
    if (notifRef.current) {
      notifRef.current.pause();
      notifRef.current.currentTime = 0;
      notifRef.current.onended = null;
    }
    if (greetRef.current) {
      greetRef.current.pause();
      greetRef.current.currentTime = 0;
    }
    setPlaying(false);
  };

  const playVoice = () => {
    if (!notifRef.current || !greetRef.current) return;
    stopAudio();
    setPlaying(true);
    notifRef.current.play().then(() => {
      notifRef.current!.onended = () => {
        greetRef.current!.play().then(() => {
          greetRef.current!.onended = () => setPlaying(false);
        }).catch(() => setPlaying(false));
      };
    }).catch(() => setPlaying(false));
  };

  // Auto-play voice when modal opens (with a short delay so the transition feels natural)
  useEffect(() => {
    if (!modalOpen) return;
    const id = window.setTimeout(() => playVoice(), 250);
    return () => window.clearTimeout(id);
  }, [modalOpen]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') closeModal();
    };
    if (modalOpen) {
      document.addEventListener('keydown', onKey);
      document.body.style.overflow = 'hidden';
    }
    return () => {
      document.removeEventListener('keydown', onKey);
      document.body.style.overflow = '';
    };
  }, [modalOpen]);

  const pillars = [
    {
      title: t('pillar1Title'),
      desc: t('pillar1Desc'),
      icon: <IndependenceIcon className="w-7 h-7" />,
    },
    {
      title: t('pillar2Title'),
      desc: t('pillar2Desc'),
      icon: <ServerHomeIcon className="w-7 h-7" />,
    },
    {
      title: t('pillar3Title'),
      desc: t('pillar3Desc'),
      icon: <ToolboxIcon className="w-7 h-7" />,
    },
    {
      title: t('pillar4Title'),
      desc: t('pillar4Desc'),
      icon: <PrivacyIcon className="w-7 h-7" />,
    },
    {
      title: t('pillar5Title'),
      desc: t('pillar5Desc'),
      icon: <HonestyIcon className="w-7 h-7" />,
    },
  ];

  const isAr = lang === 'ar';

  return (
    <section className="inversion-block value-props-bg py-14 px-4 animate-fade-rise overflow-hidden">
      <div className="relative max-w-6xl mx-auto">
        {/* Section header */}
        <div className="text-center mb-8">
          <div className="inline-flex items-center justify-center gap-3 mb-3">
            <img
              src="/tunisia-flag.svg"
              alt={lang === 'ar' ? 'العلم التونسي' : 'Drapeau tunisien'}
              className="w-12 h-8 rounded shadow-lg shadow-black/20 object-cover"
            />
            <span className="text-sm font-semibold tracking-wider uppercase opacity-75">
              {lang === 'ar' ? 'صنع في تونس' : 'Made in Tunisia'}
            </span>
          </div>
        </div>

        {/* Five compact pillars: title + description */}
        <div className="value-pillars-grid mb-8">
          {pillars.map((p, i) => (
            <div key={i} className="value-pillar">
              <div className="value-pillar-icon">{p.icon}</div>
              <div className="value-pillar-text">
                <h3 className="value-pillar-title">{p.title}</h3>
                <p className="value-pillar-desc">{p.desc}</p>
              </div>
            </div>
          ))}
        </div>

        {/* Prominent voice CTA */}
        <div className="text-center mb-8">
          <button
            type="button"
            onClick={openModal}
            className="voice-cta-button group jasmine-hover"
          >
            <span className="voice-cta-icon" aria-hidden="true">
              <VoiceIcon className="w-7 h-7" />
            </span>
            <span className="voice-cta-text">
              {t('voiceCta')}
            </span>
            <span className="voice-cta-play" aria-hidden="true">
              <svg width="16" height="16" viewBox="0 0 24 24" fill="currentColor" xmlns="http://www.w3.org/2000/svg">
                <path d="M8 5v14l11-7z" />
              </svg>
            </span>
            <span className="voice-cta-glow" aria-hidden="true" />
          </button>
        </div>

        {/* Subtle global promise */}
        <p className="value-promise-subtle text-center max-w-3xl mx-auto">
          {t('valuePromise')}
        </p>

        {/* Voice modal */}
        <div
          className={`voice-modal-backdrop ${modalOpen ? 'open' : ''}`}
          onClick={closeModal}
          role="presentation"
          aria-hidden={!modalOpen}
        >
          <div
            className={`voice-modal-card ${modalOpen ? 'open' : ''}`}
            role="dialog"
            aria-modal="true"
            aria-labelledby="voice-modal-heading"
            onClick={(e) => e.stopPropagation()}
          >
            <button
              type="button"
              className="voice-modal-close"
              onClick={closeModal}
              aria-label={isAr ? 'أغلق' : 'Fermer'}
            >
              <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                <path d="M18 6 6 18" />
                <path d="m6 6 12 12" />
              </svg>
            </button>

            <div className="flex flex-col items-center text-center">
              <div className="voice-avatar-ring mb-4">
                <img
                  src="/m3llm-avatar.png"
                  alt="m3llm"
                  className="voice-avatar block dark:hidden"
                  width="96"
                  height="96"
                />
                <img
                  src="/m3llm-avatar-dark.png"
                  alt="m3llm"
                  className="voice-avatar hidden dark:block"
                  width="96"
                  height="96"
                />
                <div className="voice-wave" aria-hidden="true">
                  {[0, 1, 2, 3, 4].map((i) => (
                    <span key={i} className="voice-bar" />
                  ))}
                </div>
              </div>

              <h2 id="voice-modal-heading" className="voice-heading text-2xl md:text-3xl mb-2">
                {t('voiceHeading')}
              </h2>
              <p className="voice-subheading text-lg md:text-xl mb-4">
                {t('voiceSubheading')}
              </p>
              <p className="voice-body leading-relaxed mb-6">
                {t('voiceBody')}
              </p>

              <button
                type="button"
                onClick={playVoice}
                className="voice-modal-play-btn"
              >
                {playing ? (
                  <span className="flex items-center gap-2">
                    <span className="voice-wave-inline" aria-hidden="true">
                      {[0, 1, 2, 3, 4].map((i) => (
                        <span key={i} className="voice-bar" style={{ animationDelay: `${i * 120}ms` }} />
                      ))}
                    </span>
                    {t('voicePlayingLabel')}
                  </span>
                ) : (
                  <span className="flex items-center gap-2">
                    <span aria-hidden="true">
                      <svg width="20" height="20" viewBox="0 0 24 24" fill="currentColor" xmlns="http://www.w3.org/2000/svg">
                        <path d="M12 14c1.66 0 3-1.34 3-3V5c0-1.66-1.34-3-3-3S9 3.34 9 5v6c0 1.66 1.34 3 3 3z" />
                        <path d="M17 11c0 2.76-2.24 5-5 5s-5-2.24-5-5H5c0 3.53 2.61 6.43 6 6.92V21h2v-3.08c3.39-.49 6-3.39 6-6.92h-2z" />
                      </svg>
                    </span>
                    {t('voicePlayLabel')}
                  </span>
                )}
              </button>

              <a
                href="https://m3llm.cafe/auth?tab=signup"
                className="voice-modal-cta jasmine-hover inline-flex items-center justify-center rounded-xl px-7 py-3 font-semibold transition relative mt-4"
                onClick={closeModal}
              >
                {t('voiceModalCta')}
              </a>
            </div>

            <audio ref={notifRef} src="/notification.mp3" preload="auto" />
            <audio ref={greetRef} src="/greeting.mp3" preload="auto" />
          </div>
        </div>
      </div>
    </section>
  );
}
