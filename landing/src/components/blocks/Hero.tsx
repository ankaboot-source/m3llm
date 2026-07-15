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

export default function Hero({ lang }: { lang: Lang }) {
  const t = useTranslations(lang);
  const signupUrl = 'https://m3llm.cafe/auth?tab=signup';
  const loginUrl = 'https://m3llm.cafe/auth?tab=login';

  const handleInputRedirect = () => { window.location.href = signupUrl; };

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
          className="hero-input-premium hero-input-entrance flex items-center gap-3 w-full max-w-2xl rounded-2xl border border-border bg-card px-5 py-3.5 mb-8 cursor-text mx-auto"
          onClick={handleInputRedirect}
        >
          <input
            type="text"
            placeholder={t('inputPlaceholder')}
            className="flex-1 bg-transparent outline-none text-foreground placeholder:text-muted-foreground text-lg"
            onKeyDown={(e) => { if (e.key === 'Enter') handleInputRedirect(); }}
          />
          <button
            onClick={handleInputRedirect}
            className="hero-send-btn text-primary shrink-0"
            aria-label="Send"
          >
            <JasmineSvg size={26} />
          </button>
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
