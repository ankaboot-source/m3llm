// PATCH m3llm — section "Made in Tunisia" : 3 blocs seulement.
// Diff vs main :
//   - 5 piliers → 3 piliers transverses (hébergement, sécurité, savoirs locaux)
//   - icônes remplacées : rack/base de données lisible + livre
//   - drapeau tunisien conservé en tête (inchangé)
//   - le CTA voix + la modale sont conservés TELS QUELS
import type { Lang } from '../../i18n/ui';
import { useTranslations } from '../../i18n/utils';

const DataCenterIcon = ({ className }: { className?: string }) => (
  <svg
    className={className}
    viewBox="0 0 24 24"
    fill="none"
    stroke="currentColor"
    strokeWidth="2"
    strokeLinecap="round"
    strokeLinejoin="round"
    xmlns="http://www.w3.org/2000/svg"
    aria-hidden="true"
  >
    <rect x="3" y="3" width="18" height="6" rx="2" />
    <rect x="3" y="15" width="18" height="6" rx="2" />
    <path d="M7 6h.01" />
    <path d="M7 18h.01" />
    <path d="M11 6h6" />
    <path d="M11 18h6" />
    <path d="M12 9v6" />
  </svg>
);

const PrivacyIcon = ({ className }: { className?: string }) => (
  <svg
    className={className}
    viewBox="0 0 64 64"
    fill="none"
    xmlns="http://www.w3.org/2000/svg"
    aria-hidden="true"
  >
    <path
      d="M32 6L10 16v14c0 14 9.5 24 22 28 12.5-4 22-14 22-28V16L32 6z"
      stroke="currentColor"
      strokeWidth="3"
      strokeLinecap="round"
      strokeLinejoin="round"
      fill="currentColor"
      fillOpacity={0.1}
    />
    <rect x="22" y="28" width="20" height="16" rx="3" stroke="currentColor" strokeWidth="3" fill="currentColor" fillOpacity={0.2} />
    <path d="M26 28v-5a6 6 0 0 1 12 0v5" stroke="currentColor" strokeWidth="3" strokeLinecap="round" />
  </svg>
);

const BookIcon = ({ className }: { className?: string }) => (
  <svg
    className={className}
    viewBox="0 0 24 24"
    fill="none"
    stroke="currentColor"
    strokeWidth="2"
    strokeLinecap="round"
    strokeLinejoin="round"
    xmlns="http://www.w3.org/2000/svg"
    aria-hidden="true"
  >
    <path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20" />
    <path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z" />
    <path d="M9 6h7" />
    <path d="M9 10h7" />
  </svg>
);

const VoiceIcon = ({ className }: { className?: string }) => (
  <svg
    className={className}
    viewBox="0 0 64 64"
    fill="none"
    xmlns="http://www.w3.org/2000/svg"
    aria-hidden="true"
  >
    <rect x="24" y="12" width="16" height="28" rx="8" stroke="currentColor" strokeWidth="3" fill="currentColor" fillOpacity={0.08} />
    <path d="M32 40v8" stroke="currentColor" strokeWidth="3" strokeLinecap="round" />
    <path d="M24 48h16" stroke="currentColor" strokeWidth="3" strokeLinecap="round" />
    <path d="M16 28c0 8 7 15 16 15s16-7 16-15" stroke="currentColor" strokeWidth="3" strokeLinecap="round" fill="none" />
    <path d="M52 24c1.5 3 2 6 2 9" stroke="currentColor" strokeWidth="3" strokeLinecap="round" opacity={0.7} />
    <path d="M58 20c2.5 5 3 10 3 15" stroke="currentColor" strokeWidth="3" strokeLinecap="round" opacity={0.5} />
  </svg>
);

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

export default function ValueProps({ lang }: { lang: Lang }) {
  const t = useTranslations(lang);

  // 3 promesses transverses, valables pour tous les cas d'usage.
  const pillars = [
    {
      title: t('pillar2Title'),
      desc: t('pillar2Desc'),
      icon: <DataCenterIcon className="w-8 h-8" />,
    },
    {
      title: t('pillar4Title'),
      desc: t('pillar4Desc'),
      icon: <PrivacyIcon className="w-8 h-8" />,
    },
    {
      title: t('pillar5Title'),
      desc: t('pillar5Desc'),
      icon: <BookIcon className="w-8 h-8" />,
    },
  ];

  const isAr = lang === 'ar';

  const openVoiceModal = () => {
    window.dispatchEvent(new CustomEvent('m3llm:open-voice-modal'));
  };

  return (
    <section id="made-in-tunisia" className="inversion-block value-props-bg py-14 px-4 animate-fade-rise overflow-hidden">
      <div className="relative max-w-6xl mx-auto">
        {/* Section header */}
        <div className="text-center mb-8">
          <div className="inline-flex items-center justify-center gap-3 mb-3">
            <img
              src="/tunisia-flag.svg"
              alt={lang === 'ar' ? 'العلم التونسي' : 'Drapeau tunisien'}
              className="w-12 h-8 rounded shadow-lg shadow-black/20 object-cover"
            />
            <span className="text-sm font-semibold tracking-wider uppercase opacity-75">
              {lang === 'ar' ? 'صنع في تونس' : 'Made in Tunisia'}
            </span>
          </div>
          <p className="value-promise-subtle max-w-xl mx-auto">
            {lang === 'ar'
              ? 'الفرق، لمن يجاوب: ليك، للتونسيين — مش للدعايات ولا السيرفرات الأجنبية.'
              : 'La différence, c\u2019est à qui il répond : à vous, aux Tunisiens — pas aux annonceurs ni aux serveurs étrangers.'}
          </p>
        </div>

        {/* Trois piliers : titre + description */}
        <div className="value-pillars-grid mb-8">
          {pillars.map((p, i) => (
            <div key={i} className="value-pillar">
              <div className="value-pillar-icon">{p.icon}</div>
              <div className="value-pillar-text">
                <h3 className="value-pillar-title">{p.title}</h3>
                <p className="value-pillar-desc">{p.desc}</p>
              </div>
            </div>
          ))}
        </div>

        {/* Prominent voice CTA — icon now on the right, jasmine on hover */}
        <div className="text-center mb-4">
          <button
            type="button"
            onClick={openVoiceModal}
            className="voice-cta-button group"
          >
            <span className="voice-cta-text">
              {t('voiceCta')}
            </span>
            <span className="voice-cta-icon" aria-hidden="true">
              <VoiceIcon className="w-7 h-7" />
            </span>
            <span className="voice-cta-jasmine" aria-hidden="true">
              <JasmineSvg size={22} />
            </span>
            <span className="voice-cta-glow" aria-hidden="true" />
          </button>
        </div>

        {/* Secondary link to FAQ */}
        <div className="text-center">
          <a
            href="#faq"
            className="inline-flex items-center justify-center rounded-full border border-[hsl(0_0%_100%/0.22)] px-5 py-2 text-sm font-medium text-[hsl(35_40%_98%)] hover:bg-[hsl(0_0%_100%/0.1)] hover:border-[hsl(0_0%_100%/0.35)] transition"
          >
            {t('otherQuestions')}
          </a>
        </div>
      </div>
    </section>
  );
}
