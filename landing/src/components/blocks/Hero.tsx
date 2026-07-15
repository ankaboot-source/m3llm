import { useTranslations } from '../../i18n/utils';
import type { Lang } from '../../i18n/ui';

export default function Hero({ lang }: { lang: Lang }) {
  const t = useTranslations(lang);
  const signupUrl = 'https://m3llm.cafe/auth?tab=signup';
  const loginUrl = 'https://m3llm.cafe/auth?tab=login';

  const handleInputRedirect = () => { window.location.href = signupUrl; };

  return (
    <section className="flex flex-col items-center text-center py-16 px-4">
      <img src="/m3llm-coffee.svg" alt="m3llm" width={96} height={96} className="rounded-full mb-6" />
      <h1 className="motto mb-8 max-w-2xl">{t('motto')}</h1>
      <div
        className="flex items-center gap-2 w-full max-w-xl rounded-2xl border border-border bg-card px-4 py-3 mb-6 cursor-text"
        onClick={handleInputRedirect}
      >
        <input
          type="text"
          placeholder={t('inputPlaceholder')}
          className="flex-1 bg-transparent outline-none text-foreground placeholder:text-muted-foreground"
          onKeyDown={(e) => { if (e.key === 'Enter') handleInputRedirect(); }}
        />
        <button onClick={handleInputRedirect} className="text-primary" aria-label="Send">
          <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
            <path d="M22 2L11 13M22 2l-7 20-4-9-9-4 20-7z" />
          </svg>
        </button>
      </div>
      <div className="flex gap-3">
        <a href={signupUrl} className="inline-flex items-center justify-center rounded-lg bg-primary text-primary-foreground px-6 py-2.5 font-medium hover:opacity-90 transition">
          {t('ctaPrimary')}
        </a>
        <a href={loginUrl} className="inline-flex items-center justify-center rounded-lg border border-border px-6 py-2.5 font-medium hover:bg-muted transition">
          {t('ctaSecondary')}
        </a>
      </div>
    </section>
  );
}
