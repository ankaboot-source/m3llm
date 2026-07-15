import { useTranslations } from '../../i18n/utils';
import type { Lang } from '../../i18n/ui';

export default function Capabilities({ lang }: { lang: Lang }) {
  const t = useTranslations(lang);
  const signupUrl = 'https://m3llm.cafe/auth?tab=signup';

  const tools = [
    { emoji: '🔬', title: t('capScience'), tag: t('capScienceTag') },
    { emoji: '🌱', title: t('capGarden'), tag: t('capGardenTag') },
    { emoji: '📝', title: t('capJob'), tag: t('capJobTag') },
    { emoji: '📰', title: t('capNews'), tag: t('capNewsTag') },
    { emoji: '🃏', title: t('capFlash'), tag: t('capFlashTag') },
    { emoji: '📊', title: t('capVisuals'), tag: t('capVisualsTag') },
    { emoji: '🕌', title: t('capIslam'), tag: t('capIslamTag') },
    { emoji: '🌦️', title: t('capWeather'), tag: t('capWeatherTag') },
  ];

  return (
    <section className="py-12 px-4">
      <h2 className="section-heading text-center mb-8">{t('capabilitiesHeading')}</h2>
      <div className="max-w-4xl mx-auto grid grid-cols-2 md:grid-cols-4 gap-4">
        {tools.map((tool, i) => (
          <a
            key={i}
            href={signupUrl}
            className="flex flex-col items-center text-center gap-1 p-4 rounded-xl border border-border bg-card hover:shadow-md hover:-translate-y-0.5 transition"
          >
            <span className="text-3xl mb-1">{tool.emoji}</span>
            <span className="text-xs text-muted-foreground">{t('metaFree')} , {t('metaDialect')}</span>
            <h3 className="font-semibold">{tool.title}</h3>
            <p className="text-xs text-muted-foreground">{tool.tag}</p>
          </a>
        ))}
      </div>
    </section>
  );
}
