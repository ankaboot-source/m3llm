import { useTranslations } from '../../i18n/utils';
import type { Lang } from '../../i18n/ui';

export default function ValueProps({ lang }: { lang: Lang }) {
  const t = useTranslations(lang);
  const pillars = [
    { title: t('pillar1Title'), desc: t('pillar1Desc'), icon: '🛡️' },
    { title: t('pillar2Title'), desc: t('pillar2Desc'), icon: '📍' },
    { title: t('pillar3Title'), desc: t('pillar3Desc'), icon: '🔧' },
  ];

  return (
    <section className="inversion-block py-12 px-4">
      <div className="max-w-4xl mx-auto grid grid-cols-1 md:grid-cols-3 gap-6">
        {pillars.map((p, i) => (
          <div key={i} className="flex flex-col items-center text-center gap-2">
            <span className="text-3xl">{p.icon}</span>
            <h3 className="font-semibold text-lg">{p.title}</h3>
            <p className="text-sm opacity-80">{p.desc}</p>
          </div>
        ))}
      </div>
    </section>
  );
}
