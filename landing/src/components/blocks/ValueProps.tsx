import type { Lang } from '../../i18n/ui';
import { useTranslations } from '../../i18n/utils';

export default function ValueProps({ lang }: { lang: Lang }) {
  const t = useTranslations(lang);

  const pillars = [
    {
      title: t('pillar1Title'),
      desc: t('pillar1Desc'),
      icon: (
        <svg width="48" height="48" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
          <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z" />
          <path d="m9 12 2 2 4-4" />
        </svg>
      ),
    },
    {
      title: t('pillar2Title'),
      desc: t('pillar2Desc'),
      icon: (
        <svg width="48" height="48" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
          <path d="M20 10c0 6-8 12-8 12s-8-6-8-12a8 8 0 0 1 16 0Z" />
          <circle cx="12" cy="10" r="3" />
          <path d="M12 2v2" />
          <path d="M12 22v-2" style={{ opacity: 0.6 }} />
          <path d="M4.93 4.93 6.34 6.34" />
          <path d="M17.66 17.66 19.07 19.07" style={{ opacity: 0.6 }} />
          <path d="M2 12h2" />
          <path d="M20 12h2" style={{ opacity: 0.6 }} />
          <path d="M4.93 19.07 6.34 17.66" />
          <path d="M17.66 6.34 19.07 4.93" style={{ opacity: 0.6 }} />
        </svg>
      ),
    },
    {
      title: t('pillar3Title'),
      desc: t('pillar3Desc'),
      icon: (
        <svg width="48" height="48" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
          <path d="M14.7 6.3a1 1 0 0 0 0 1.4l1.6 1.6a1 1 0 0 0 1.4 0l3.77-3.77a6 6 0 0 1-7.94 7.94l-6.91 6.91a2.12 2.12 0 0 1-3-3l6.91-6.91a6 6 0 0 1 7.94-7.94l-3.76 3.76z" />
          <path d="M5 13l4 4" style={{ opacity: 0.5 }} />
          <path d="M9 9l4 4" style={{ opacity: 0.5 }} />
        </svg>
      ),
    },
  ];

  return (
    <section className="inversion-block value-props-bg py-16 px-4 animate-fade-rise">
      <div className="relative max-w-5xl mx-auto">
        <div className="grid grid-cols-1 md:grid-cols-3 gap-8 md:gap-6 stagger-children">
          {pillars.map((p, i) => (
            <div key={i} className="flex flex-col items-center text-center gap-4 p-4">
              <span className="inline-flex items-center justify-center rounded-2xl bg-primary-foreground/10 text-primary-foreground p-3">
                {p.icon}
              </span>
              <div>
                <h3 className="font-semibold text-xl md:text-2xl mb-2">{p.title}</h3>
                <p className="text-base opacity-85 leading-relaxed max-w-xs mx-auto">{p.desc}</p>
              </div>
            </div>
          ))}
        </div>
      </div>
    </section>
  );
}
