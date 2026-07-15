import { useState } from 'react';

import { capabilities } from '../../i18n/content';
import type { Lang } from '../../i18n/ui';
import { useTranslations } from '../../i18n/utils';
import ObfuscatedEmail from '../ObfuscatedEmail';

export default function Footer({ lang }: { lang: Lang }) {
  const t = useTranslations(lang);
  const signupUrl = 'https://m3llm.cafe/auth?tab=signup';

  const tools = capabilities.map((cap) => (lang === 'ar' ? cap.titleAr : cap.titleFr));
  const aboutUrl = 'https://ankaboot.io';

  const [openModal, setOpenModal] = useState<'terms' | 'privacy' | null>(null);
  const isRtl = lang === 'ar';

  return (
    <footer className="border-t border-border py-12 px-4 animate-fade-rise">
      <div className="max-w-5xl mx-auto grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-10">
        {/* Column 1: brand */}
        <div className="flex flex-col gap-3">
          <img src="/m3llm-coffee.svg" alt="m3llm" width={36} height={36} />
          <p className="text-base font-semibold">{t('motto')}</p>
          <p className="text-sm text-muted-foreground">{t('footerCopyright')}</p>
        </div>

        {/* Column 2: tools */}
        <div>
          <h4 className="font-semibold mb-3 text-sm">{t('footerTools')}</h4>
          <ul className="space-y-2">
            {tools.map((tool, i) => (
              <li key={i}>
                <a href="#capabilities" className="text-sm text-muted-foreground hover:text-foreground transition">
                  {tool}
                </a>
              </li>
            ))}
          </ul>
        </div>

        {/* Column 3: company */}
        <div>
          <h4 className="font-semibold mb-3 text-sm">{t('footerCompany')}</h4>
          <ul className="space-y-2">
            <li>
              <a href={aboutUrl} className="text-sm text-muted-foreground hover:text-foreground transition">
                {t('footerAbout')}
              </a>
            </li>
            <li>
              <a href="#faq" className="text-sm text-muted-foreground hover:text-foreground transition">
                {t('footerFaq')}
              </a>
            </li>
            <li>
              <ObfuscatedEmail className="text-sm text-muted-foreground hover:text-foreground transition" />
            </li>
            <li>
              <button
                type="button"
                onClick={() => setOpenModal('terms')}
                className="text-sm text-muted-foreground hover:text-foreground transition text-left"
              >
                {t('footerTerms')}
              </button>
            </li>
            <li>
              <button
                type="button"
                onClick={() => setOpenModal('privacy')}
                className="text-sm text-muted-foreground hover:text-foreground transition text-left"
              >
                {t('footerPrivacy')}
              </button>
            </li>
          </ul>
        </div>

        {/* Column 4: follow */}
        <div>
          <h4 className="font-semibold mb-3 text-sm">{t('footerFollow')}</h4>
          <div className="flex gap-3 mb-4">
            <a
              href="https://github.com/ankaboot-source"
              target="_blank"
              rel="noopener noreferrer"
              aria-label="GitHub"
              className="inline-flex items-center justify-center rounded-xl bg-muted p-2.5 text-muted-foreground hover:text-foreground hover:bg-muted/80 transition"
            >
              <svg width="22" height="22" viewBox="0 0 24 24" fill="currentColor">
                <path d="M12 .297c-6.63 0-12 5.373-12 12 0 5.303 3.438 9.8 8.205 11.385.6.113.82-.258.82-.577 0-.285-.01-1.04-.015-2.04-3.338.724-4.042-1.61-4.042-1.61C4.422 18.07 3.633 17.7 3.633 17.7c-1.087-.744.084-.729.084-.729 1.205.084 1.838 1.236 1.838 1.236 1.07 1.835 2.809 1.305 3.495.998.108-.776.417-1.305.76-1.605-2.665-.3-5.466-1.332-5.466-5.93 0-1.31.465-2.38 1.235-3.22-.135-.303-.54-1.523.105-3.176 0 0 1.005-.322 3.3 1.23.96-.267 1.98-.399 3-.405 1.02.006 2.04.138 3 .405 2.28-1.552 3.285-1.23 3.285-1.23.645 1.653.24 2.873.12 3.176.765.84 1.23 1.91 1.23 3.22 0 4.61-2.805 5.625-5.475 5.92.42.36.81 1.096.81 2.22 0 1.606-.015 2.896-.015 3.286 0 .315.21.69.825.57C20.565 22.092 24 17.592 24 12.297c0-6.627-5.373-12-12-12" />
              </svg>
            </a>
          </div>
        </div>
      </div>

      {/* Legal modal */}
      {openModal && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4"
          onClick={() => setOpenModal(null)}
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
                {openModal === 'terms' ? t('footerTerms') : t('footerPrivacy')}
              </h2>
              <button
                type="button"
                onClick={() => setOpenModal(null)}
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
                {openModal === 'terms' ? t('termsBody') : t('privacyBody')}
              </pre>
            </div>
          </div>
        </div>
      )}
    </footer>
  );
}