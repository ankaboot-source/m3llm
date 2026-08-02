import { useState } from 'react';

import type { Lang } from '../../i18n/ui';
import { useTranslations } from '../../i18n/utils';

// Jasmine flower SVG — exact same as the one in openweb-ui/static/static/custom.css (--mm-flower, full-bloom frame)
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

// Simple checkmark icon for the success state
const CheckmarkSvg = ({ className, size = 26 }: { className?: string; size?: number }) => (
  <svg
    width={size}
    height={size}
    viewBox="0 0 24 24"
    fill="none"
    stroke="currentColor"
    strokeWidth="2.5"
    strokeLinecap="round"
    strokeLinejoin="round"
    xmlns="http://www.w3.org/2000/svg"
    className={className}
  >
    <polyline points="20 6 9 17 4 12" />
  </svg>
);

export default function Hero({ lang }: { lang: Lang }) {
  const t = useTranslations(lang);
  const signupUrl = 'https://m3llm.cafe/auth?tab=signup';
  const loginUrl = 'https://m3llm.cafe/auth?tab=login';

  const [phase, setPhase] = useState<'message' | 'email' | 'success' | 'error'>('message');
  const [message, setMessage] = useState('');
  const [email, setEmail] = useState('');
  const [loading, setLoading] = useState(false);

  const submitMessage = () => {
    const trimmed = message.trim();
    if (!trimmed) return;
    setPhase('email');
  };

  const submitEmail = async () => {
    const trimmed = email.trim();
    if (!trimmed || loading) return;
    setLoading(true);
    try {
      const res = await fetch('/functions/v1/auth-magic-link', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email: trimmed, message: message.trim() }),
      });
      if (res.ok) {
        setPhase('success');
      } else {
        setPhase('error');
      }
    } catch {
      setPhase('error');
    } finally {
      setLoading(false);
    }
  };

  const goBack = () => {
    setPhase('message');
    setEmail('');
  };

  const retry = () => {
    setPhase('email');
  };

  const isInputDisabled = phase === 'success' || phase === 'error' || loading;

  return (
    <section className="relative flex flex-col items-center text-center py-20 px-4 overflow-hidden hero-cafe-bg">
      {/* Warm noise texture */}
      <div className="absolute inset-0 noise-overlay pointer-events-none" aria-hidden="true" />

      {/* Floating jasmine decorations */}
      <div className="absolute inset-0 pointer-events-none" aria-hidden="true">
        <JasmineSvg className="floating-jasmine top-[10%] left-[8%] w-10 h-10" />
        <JasmineSvg className="floating-jasmine top-[18%] right-[10%] w-8 h-8" style={{ animationDelay: '1.2s', animationDuration: '8s' }} />
        <JasmineSvg className="floating-jasmine top-[52%] left-[5%] w-7 h-7" style={{ animationDelay: '0.4s', animationDuration: '7s' }} />
        <JasmineSvg className="floating-jasmine top-[62%] right-[7%] w-9 h-9" style={{ animationDelay: '2s', animationDuration: '9s' }} />
        <JasmineSvg className="floating-jasmine bottom-[15%] left-[16%] w-6 h-6" style={{ animationDelay: '2.8s', animationDuration: '10s' }} />
      </div>

      <div className="relative z-10 w-full max-w-3xl mx-auto">
        <div className="hero-avatar-entrance mx-auto mb-7">
          <img
            src="/m3llm-avatar.png"
            alt="m3llm"
            width={128}
            height={128}
            className="dark:hidden mx-auto"
          />
          <img
            src="/m3llm-avatar-dark.png"
            alt="m3llm"
            width={128}
            height={128}
            className="hidden dark:block mx-auto"
          />
        </div>

        <h1 className="motto motto-warm motto-entrance mb-10 max-w-2xl mx-auto">
          {t('motto')}
        </h1>

        <div
          className="hero-input-premium hero-input-entrance flex flex-col w-full max-w-2xl rounded-2xl border border-border bg-card px-5 py-3.5 mb-3 cursor-text mx-auto"
        >
          <div className="flex items-center gap-3 w-full">
            {phase === 'success' ? (
              <>
                <div className="flex items-center justify-center w-full gap-3 text-foreground">
                  <CheckmarkSvg size={26} className="text-primary" />
                  <span className="text-lg">{t('linkSentSuccess')}</span>
                </div>
              </>
            ) : (
              <>
                <input
                  type={phase === 'email' ? 'email' : 'text'}
                  placeholder={phase === 'email' ? t('emailPlaceholder') : t('inputPlaceholder')}
                  value={phase === 'email' ? email : message}
                  disabled={isInputDisabled}
                  className="flex-1 bg-transparent outline-none text-foreground placeholder:text-muted-foreground text-lg disabled:opacity-60"
                  onChange={(e) => {
                    if (phase === 'message') setMessage(e.target.value);
                    else if (phase === 'email') setEmail(e.target.value);
                  }}
                  onKeyDown={(e) => {
                    if (e.key !== 'Enter') return;
                    if (phase === 'message') submitMessage();
                    else if (phase === 'email') submitEmail();
                    else if (phase === 'error') retry();
                  }}
                />
                {phase === 'email' ? (
                  <button
                    type="button"
                    onClick={submitEmail}
                    disabled={isInputDisabled}
                    className="hero-send-btn-text text-primary shrink-0 disabled:opacity-50"
                    aria-label={t('sendLinkButton')}
                  >
                    {t('sendLinkButton')}
                  </button>
                ) : (
                  <button
                    type="button"
                    onClick={() => {
                      if (phase === 'message') submitMessage();
                      else if (phase === 'error') retry();
                    }}
                    disabled={isInputDisabled}
                    className="hero-send-btn text-primary shrink-0 disabled:opacity-50"
                    aria-label={phase === 'message' ? 'Send' : 'Retry'}
                  >
                    <JasmineSvg size={26} />
                  </button>
                )}
              </>
            )}
          </div>

          {phase === 'error' && (
            <p className="mt-2 text-sm text-destructive text-center">
              {t('linkSentError')}{' '}
              <button
                type="button"
                onClick={retry}
                className="underline underline-offset-2 hover:opacity-80 font-medium"
              >
                {t('backButton')}
              </button>
            </p>
          )}
        </div>

        {phase !== 'message' && phase !== 'success' && (
          <button
            type="button"
            onClick={goBack}
            className="mb-5 text-sm text-muted-foreground hover:text-foreground transition underline underline-offset-2"
          >
            {t('backButton')}
          </button>
        )}
        {phase === 'success' && (
          <div className="mb-5" />
        )}

        {/* OAuth shortcut: Continue with Google */}
        <div className="hero-ctas-entrance flex flex-col items-center gap-3 mb-4">
          <a
            href="/auth/v1/authorize?provider=google&redirect_to=https://m3llm.cafe/auth/callback"
            className="cta-shimmer jasmine-hover inline-flex items-center justify-center gap-2.5 rounded-xl px-8 py-3.5 font-semibold hover:opacity-95 transition shadow-xl"
            style={{ backgroundColor: '#ffffff', color: '#3c4043', border: '1px solid #dadce0' }}
          >
            <svg width="20" height="20" viewBox="0 0 24 24" aria-hidden="true">
              <path fill="#4285F4" d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92c-.26 1.37-1.04 2.53-2.21 3.31v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.09z" />
              <path fill="#34A853" d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23z" />
              <path fill="#FBBC05" d="M5.84 14.09c-.22-.66-.35-1.36-.35-2.09s.13-1.43.35-2.09V7.07H2.18C1.43 8.55 1 10.22 1 12s.43 3.45 1.18 4.93l2.85-2.22.81-.62z" />
              <path fill="#EA4335" d="M12 5.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.07l3.66 2.84c.87-2.6 3.3-4.53 6.16-4.53z" />
            </svg>
            {t('googleButton')}
          </a>
          <span className="text-xs text-muted-foreground uppercase tracking-wider">{t('orDivider')}</span>
        </div>

        <div className="hero-ctas-entrance flex flex-wrap items-center justify-center gap-4">
          <a
            href={signupUrl}
            className="cta-shimmer jasmine-hover inline-flex items-center justify-center rounded-xl bg-primary text-primary-foreground px-8 py-3.5 font-semibold hover:opacity-95 transition shadow-xl shadow-primary/25"
          >
            {t('ctaPrimary')}
          </a>
          <a
            href={loginUrl}
            className="jasmine-hover inline-flex items-center justify-center rounded-xl border border-border bg-card px-8 py-3.5 font-semibold hover:bg-muted hover:border-primary/30 transition"
          >
            {t('ctaSecondary')}
          </a>
        </div>
      </div>
    </section>
  );
}
