import { useEffect, useRef, useState } from 'react';

import type { Lang } from '../i18n/ui';
import { useTranslations } from '../i18n/utils';

type ModalType = 'voice' | 'terms' | 'privacy' | null;

export default function GlobalModals({ lang }: { lang: Lang }) {
  const t = useTranslations(lang);
  const [open, setOpen] = useState<ModalType>(null);
  const [playing, setPlaying] = useState(false);
  const notifRef = useRef<HTMLAudioElement | null>(null);
  const greetRef = useRef<HTMLAudioElement | null>(null);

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

  const close = () => {
    setOpen(null);
    stopAudio();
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
    const openVoice = () => setOpen('voice');
    const openLegal = (e: Event) => {
      const type = (e as CustomEvent<{ type: 'terms' | 'privacy' }>).detail?.type;
      if (type === 'terms' || type === 'privacy') setOpen(type);
    };
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') close();
    };

    window.addEventListener('m3llm:open-voice-modal', openVoice);
    window.addEventListener('m3llm:open-legal-modal', openLegal);
    document.addEventListener('keydown', onKey);

    return () => {
      window.removeEventListener('m3llm:open-voice-modal', openVoice);
      window.removeEventListener('m3llm:open-legal-modal', openLegal);
      document.removeEventListener('keydown', onKey);
    };
  }, []);

  useEffect(() => {
    if (open === 'voice') {
      document.body.style.overflow = 'hidden';
      const id = window.setTimeout(() => playVoice(), 250);
      return () => {
        window.clearTimeout(id);
        document.body.style.overflow = '';
      };
    }
    if (open === 'terms' || open === 'privacy') {
      document.body.style.overflow = 'hidden';
      return () => {
        document.body.style.overflow = '';
      };
    }
    document.body.style.overflow = '';
    return undefined;
  }, [open]);

  const isVoiceOpen = open === 'voice';
  const isLegalOpen = open === 'terms' || open === 'privacy';
  const isRtl = lang === 'ar';

  return (
    <>
      {/* Voice modal */}
      <div
        className={`voice-modal-backdrop ${isVoiceOpen ? 'open' : ''}`}
        onClick={close}
        role="presentation"
        aria-hidden={!isVoiceOpen}
      >
        <div
          className={`voice-modal-card ${isVoiceOpen ? 'open' : ''}`}
          role="dialog"
          aria-modal="true"
          aria-labelledby="voice-modal-heading"
          onClick={(e) => e.stopPropagation()}
          dir={isRtl ? 'rtl' : 'ltr'}
        >
          <button
            type="button"
            className="voice-modal-close"
            onClick={close}
            aria-label={isRtl ? 'أغلق' : 'Fermer'}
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
              onClick={close}
            >
              {t('voiceModalCta')}
            </a>
          </div>

          <audio ref={notifRef} src="/notification.mp3" preload="auto" />
          <audio ref={greetRef} src="/greeting.mp3" preload="auto" />
        </div>
      </div>

      {/* Legal modal */}
      {isLegalOpen && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4"
          onClick={close}
          role="dialog"
          aria-modal="true"
          aria-labelledby="legal-modal-title"
        >
          <div
            className="bg-background w-full max-w-lg max-h-[85vh] rounded-lg border border-border shadow-lg flex flex-col"
            onClick={(e) => e.stopPropagation()}
            dir={isRtl ? 'rtl' : 'ltr'}
          >
            <div className="flex items-center justify-between px-6 py-4 border-b border-border">
              <h2 id="legal-modal-title" className="text-lg font-semibold">
                {open === 'terms' ? t('footerTerms') : t('footerPrivacy')}
              </h2>
              <button
                type="button"
                onClick={close}
                className="text-muted-foreground hover:text-foreground transition p-1 rounded"
                aria-label="Close"
              >
                <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                  <path d="M18 6 6 18" />
                  <path d="m6 6 12 12" />
                </svg>
              </button>
            </div>
            <div className="px-6 py-4 overflow-y-auto">
              <pre className="whitespace-pre-wrap text-sm text-muted-foreground leading-relaxed font-sans">
                {open === 'terms' ? t('termsBody') : t('privacyBody')}
              </pre>
            </div>
          </div>
        </div>
      )}
    </>
  );
}
