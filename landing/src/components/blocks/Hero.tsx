import type { Lang } from '../../i18n/ui';
import { useTranslations } from '../../i18n/utils';

export default function Hero({ lang }: { lang: Lang }) {
  const t = useTranslations(lang);
  const signupUrl = 'https://m3llm.cafe/auth?tab=signup';
  const loginUrl = 'https://m3llm.cafe/auth?tab=login';

  const handleInputRedirect = () => { window.location.href = signupUrl; };

  return (
    <section className="relative flex flex-col items-center text-center py-20 px-4 overflow-hidden animated-gradient-bg">
      {/* Decorative floating jasmine petals */}
      <div className="absolute inset-0 pointer-events-none" aria-hidden="true">
        <span className="floating-petal top-[12%] left-[10%] text-2xl" style={{ animationDelay: '0s', animationDuration: '7s' }}>❀</span>
        <span className="floating-petal top-[22%] right-[12%] text-xl" style={{ animationDelay: '1.5s', animationDuration: '8s' }}>❀</span>
        <span className="floating-petal top-[55%] left-[7%] text-lg" style={{ animationDelay: '0.7s', animationDuration: '6.5s' }}>❀</span>
        <span className="floating-petal top-[65%] right-[8%] text-2xl" style={{ animationDelay: '2.2s', animationDuration: '7.5s' }}>❀</span>
        <span className="floating-petal bottom-[18%] left-[18%] text-base" style={{ animationDelay: '3s', animationDuration: '9s' }}>❀</span>
      </div>

      <div className="relative z-10 w-full max-w-3xl mx-auto">
        <img
          src="/m3llm-avatar.png"
          alt="m3llm"
          width={128}
          height={128}
          className="rounded-full mb-6 not-dark:hidden hero-avatar-entrance mx-auto"
        />
        <img
          src="/m3llm-avatar-dark.png"
          alt="m3llm"
          width={128}
          height={128}
          className="rounded-full mb-6 hidden dark:block hero-avatar-entrance mx-auto"
        />
        <h1 className="motto motto-entrance mb-8 max-w-2xl mx-auto">{t('motto')}</h1>

        <div
          className="hero-input-glow hero-input-entrance flex items-center gap-3 w-full max-w-2xl rounded-2xl border border-border bg-card px-5 py-4 mb-6 cursor-text mx-auto"
          onClick={handleInputRedirect}
        >
          <input
            type="text"
            placeholder={t('inputPlaceholder')}
            className="flex-1 bg-transparent outline-none text-foreground placeholder:text-muted-foreground text-lg"
            onKeyDown={(e) => { if (e.key === 'Enter') handleInputRedirect(); }}
          />
          <button onClick={handleInputRedirect} className="text-primary shrink-0" aria-label="Send">
            {/* Jasmine flower icon */}
            <svg width="24" height="24" viewBox="0 0 24 24" fill="currentColor" xmlns="http://www.w3.org/2000/svg">
              <path d="M12 2c-.3 2.5-1.5 4.5-3.5 6 2 1.5 3.2 3.5 3.5 6 .3-2.5 1.5-4.5 3.5-6-2-1.5-3.2-3.5-3.5-6z"/>
              <path d="M12 10c-.3 2.5-1.5 4.5-3.5 6 2 1.5 3.2 3.5 3.5 6 .3-2.5 1.5-4.5 3.5-6-2-1.5-3.2-3.5-3.5-6z"/>
              <path d="M4 8c-.2 1.8-1 3.2-2.5 4.3C3 13.4 3.8 14.8 4 16.6c.2-1.8 1-3.2 2.5-4.3C5 11.2 4.2 9.8 4 8z"/>
              <path d="M20 8c-.2 1.8-1 3.2-2.5 4.3C19 13.4 19.8 14.8 20 16.6c.2-1.8 1-3.2 2.5-4.3C21 11.2 20.2 9.8 20 8z"/>
            </svg>
          </button>
        </div>

        <div className="hero-ctas-entrance flex flex-wrap items-center justify-center gap-3">
          <a href={signupUrl} className="inline-flex items-center justify-center rounded-xl bg-primary text-primary-foreground px-7 py-3 font-semibold hover:opacity-90 transition shadow-lg shadow-primary/20">
            {t('ctaPrimary')}
          </a>
          <a href={loginUrl} className="inline-flex items-center justify-center rounded-xl border border-border px-7 py-3 font-semibold hover:bg-muted transition">
            {t('ctaSecondary')}
          </a>
        </div>
      </div>
    </section>
  );
}
