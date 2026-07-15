import { useTranslations } from '../../i18n/utils';
import type { Lang } from '../../i18n/ui';

export default function Personas({ lang }: { lang: Lang }) {
  const t = useTranslations(lang);
  const signupUrl = 'https://m3llm.cafe/auth?tab=signup';

  const personas = [
    { emoji: '🎒', name: t('personaStudent'), example: t('personaStudentEx') },
    { emoji: '👩‍🏫', name: t('personaTeacher'), example: t('personaTeacherEx') },
    { emoji: '💼', name: t('personaPro'), example: t('personaProEx') },
    { emoji: '🧑‍👧', name: t('personaParent'), example: t('personaParentEx') },
  ];

  return (
    <section className="py-12 px-4">
      <h2 className="section-heading text-center mb-8">{t('personasHeading')}</h2>
      <div className="max-w-4xl mx-auto grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {personas.map((p, i) => (
          <a
            key={i}
            href={signupUrl}
            className="flex flex-col items-center text-center gap-2 p-6 rounded-xl border border-border bg-card hover:shadow-md hover:-translate-y-0.5 transition"
          >
            <span className="text-4xl">{p.emoji}</span>
            <h3 className="font-semibold text-lg">{p.name}</h3>
            <p className="text-sm text-muted-foreground">{p.example}</p>
          </a>
        ))}
      </div>
    </section>
  );
}
