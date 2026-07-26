import { promptCards } from '../../i18n/content';
import type { Lang } from '../../i18n/ui';
import { useTranslations } from '../../i18n/utils';

export default function PromptGrid({ lang }: { lang: Lang }) {
  const t = useTranslations(lang);
  const signupUrl = 'https://m3llm.cafe/auth?tab=signup';

  return (
    <section className="py-12 px-4">
      <h2 className="section-heading text-center mb-8">{t('promptHeading')}</h2>
      <div className="max-w-3xl mx-auto grid grid-cols-1 md:grid-cols-2 gap-4">
        {promptCards.map((card, i) => (
          <a
            key={i}
            href={signupUrl}
            className="jasmine-hover block p-4 rounded-xl border border-border bg-card hover:shadow-md hover:-translate-y-0.5 transition"
          >
            <h3 className="font-semibold mb-1">
              {card.emoji} {lang === 'ar' ? card.titleAr : card.titleFr}
            </h3>
            <p className="text-sm text-muted-foreground line-clamp-2">
              {lang === 'ar' ? card.teaserAr : card.teaserFr}
            </p>
            <span className={`text-muted-foreground mt-2 block ${lang === 'ar' ? 'text-sm' : 'text-xs'}`}>{t('cardHint')}</span>
          </a>
        ))}
      </div>
    </section>
  );
}
