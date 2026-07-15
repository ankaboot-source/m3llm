import { useTranslations } from '../i18n/utils';
import type { Lang } from '../i18n/ui';
import { useState, useEffect } from 'react';

export default function CookieBanner({ lang }: { lang: Lang }) {
  const t = useTranslations(lang);
  const [visible, setVisible] = useState(false);

  useEffect(() => {
    if (!localStorage.getItem('m3llm_cookie_ok')) {
      setVisible(true);
    }
  }, []);

  const accept = () => {
    localStorage.setItem('m3llm_cookie_ok', '1');
    setVisible(false);
  };

  if (!visible) return null;

  return (
    <div className="fixed bottom-0 left-0 right-0 z-50 bg-card border-t border-border px-4 py-3 flex items-center justify-between gap-4 text-sm">
      <p className="flex-1">{t('cookieText')}</p>
      <button
        onClick={accept}
        className="rounded-lg bg-primary text-primary-foreground px-4 py-1.5 font-medium hover:opacity-90 transition whitespace-nowrap"
      >
        {t('cookieAccept')}
      </button>
    </div>
  );
}
