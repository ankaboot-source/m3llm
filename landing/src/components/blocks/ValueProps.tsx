// PATCH m3llm — section "Made in Tunisia" : 3 blocs seulement.
// Diff vs main :
//   - 5 piliers → 3 piliers transverses (hébergement, sécurité, savoirs locaux)
//   - icônes remplacées : rack/base de données lisible + livre
//   - drapeau tunisien conservé en tête (inchangé)
//   - le CTA voix + la modale sont conservés TELS QUELS
import { useEffect, useRef, useState } from 'react';

import type { Lang } from '../../i18n/ui';
import { useTranslations } from '../../i18n/utils';

const DataCenterIcon = ({ className }: { className?: string }) => (
  <svg
    className={className}
    viewBox="0 0 24 24"
    fill="none"
    stroke="currentColor"
    strokeWidth="2"
    strokeLinecap="round"
    strokeLinejoin="round"
    xmlns="http://www.w3.org/2000/svg"
    aria-hidden="true"
  >
    <rect x="3" y="3" width="18" height="6" rx="2" />
    <rect x="3" y="15" width="18" height="6" rx="2" />
    <path d="M7 6h.01" />
    <path d="M7 18h.01" />
    <path d="M11 6h6" />
    <path d="M11 18h6" />
    <path d="M12 9v6" />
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
    <path
      d="M32 6L10 16v14c0 14 9.5 24 22 28 12.5-4 22-14 22-28V16L32 6z"
      stroke="currentColor"
      strokeWidth="3"
      strokeLinecap="round"
      strokeLinejoin="round"
      fill="currentColor"
      fillOpacity={0.1}
    />
    <rect x="22" y="28" width="20" height="16" rx="3" stroke="currentColor" strokeWidth="3" fill="currentColor" fillOpacity={0.2} />
    <path d="M26 28v-5a6 6 0 0 1 12 0v5" stroke="currentColor" strokeWidth="3" strokeLinecap="round" />
  </svg>
);

const BookIcon = ({ className }: { className?: string }) => (
  <svg
    className={className}
    viewBox="0 0 24 24"
    fill="none"
    stroke="currentColor"
    strokeWidth="2"
    strokeLinecap="round"
    strokeLinejoin="round"
    xmlns="http://www.w3.org/2000/svg"
    aria-hidden="true"
  >
    <path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20" />
    <path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z" />
    <path d="M9 6h7" />
    <path d="M9 10h7" />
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

  // 3 promesses transverses, valables pour tous les cas d'usage.
  const pillars = [
    {
      title: t('pillar2Title'),
      desc: t('pillar2Desc'),
      icon: <DataCenterIcon className="w-8 h-8" />,
    },
    {
      title: t('pillar4Title'),
      desc: t('pillar4Desc'),
      icon: <PrivacyIcon className="w-8 h-8" />,
    },
    {
      title: t('pillar5Title'),
      desc: t('pillar5Desc'),
      icon: <BookIcon className="w-8 h-8" />,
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

        {/* Trois piliers : titre + description */}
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

        {/* Prominent voice CTA — INCHANGÉ */}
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
            <span className="voice-cta-glow" aria-hidden="true" />
          </button>
        </div>

        {/* Voice modal — INCHANGÉ */}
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
