# m3llm Welcome Page Implementation Plan (Astro + React + shadcn/ui)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a static bilingual (FR / Tunisian Arabic) landing page at `m3llm.cafe/welcome` that mimics the m3llm chat app and redirects all interactions to signup/login, with a Caddy cookie-based root redirect for first-time visitors.

**Architecture:** Astro 5 + React 19 + Tailwind CSS 4 + shadcn/ui project based on the [mainline-astro-template](https://github.com/shadcnblocks/mainline-astro-template). Built static files served by Caddy `file_server` under `/welcome` (FR) and `/ar/welcome` (AR). Caddy redirects root `/` to `/welcome` unless a `m3llm_welcome` cookie is present. No Docker rebuild, no `.env` change, no OpenWebUI fork patches.

**Tech Stack:** Astro 5.14, React 19, Tailwind CSS 4, shadcn/ui, TypeScript. Harmattan font self-hosted via Astro Fonts API. Build: `npm run build` → `dist/` served by Caddy.

**Spec:** `docs/superpowers/specs/2026-07-15-welcome-page-design.md`

---

## File Structure

| File | Responsibility |
|---|---|
| `landing/astro.config.mjs` | Astro config: i18n (fr default + ar), React + Tailwind integrations, Harmattan font |
| `landing/package.json` | Dependencies from mainline-astro-template |
| `landing/tsconfig.json` | TypeScript config from template |
| `landing/components.json` | shadcn/ui config from template |
| `landing/.gitignore` | Ignores `node_modules/`, `dist/`, `.astro/` |
| `landing/src/i18n/ui.ts` | Language config: `languages`, `defaultLang`, `rtlLocales`, `isRtl()` |
| `landing/src/i18n/utils.ts` | URL helpers: `getLangFromUrl()`, `useTranslations()`, `translatePath()` |
| `landing/src/i18n/content.ts` | All bilingual content (FR + AR strings for every section) |
| `landing/src/layouts/Base.astro` | `<html lang dir>` + head + welcome cookie inline script |
| `landing/src/styles/global.css` | Tailwind 4 + brand palette OKLCH overrides (mocha/cream) |
| `landing/src/components/blocks/Hero.tsx` | m3llm hero: avatar + motto + fake input + 2 CTAs |
| `landing/src/components/blocks/ValueProps.tsx` | Dark inversion 3-pillar strip |
| `landing/src/components/blocks/Capabilities.tsx` | 8-tool icon grid with metadata spans |
| `landing/src/components/blocks/Personas.tsx` | 4 persona cards with concrete examples |
| `landing/src/components/blocks/PromptGrid.tsx` | 14 prompt suggestion cards in 2-col grid |
| `landing/src/components/blocks/Footer.tsx` | 4-column footer directory |
| `landing/src/components/CookieBanner.tsx` | Cookie consent banner (localStorage) |
| `landing/src/components/LanguagePicker.astro` | FR/ع switcher (links between /welcome and /ar/welcome) |
| `landing/src/pages/index.astro` | `<meta http-equiv refresh>` → /welcome |
| `landing/src/pages/welcome.astro` | FR landing page (all 6 sections) |
| `landing/src/pages/ar/welcome.astro` | AR landing page (all 6 sections, RTL) |
| `landing/public/favicon.ico/png/svg` | Copied from `openweb-ui/static/static/` |
| `landing/public/m3llm-coffee.svg` | Copied from `openweb-ui/static/static/` (hero avatar) |
| `caddy/Caddyfile` | Add `@static` + `@root_not_welcomed` matchers before reverse_proxy |
| `docker-compose.yml` | Add `./landing/dist:/srv/landing:ro` volume mount to caddy service |
| `.github/workflows/deploy.yml` | Add `cd landing && npm install && npm run build` step before `docker compose up` |

---

## Task 1: Scaffold the Astro project from the template

**Files:**
- Create: `landing/` (full Astro project cloned from template)
- Create: `landing/.gitignore`

- [ ] **Step 1: Clone the template into `landing/`**

```bash
cd /home/badreddine/Projects/ankaboot-source/m3llm
git clone --depth 1 https://github.com/shadcnblocks/mainline-astro-template.git /tmp/mainline-astro-template
```

- [ ] **Step 2: Copy template files into `landing/` (excluding `.git`)**

```bash
# landing/ already exists (empty after vanilla files were git rm'd)
cp -r /tmp/mainline-astro-template/* /tmp/mainline-astro-template/.* /home/badreddine/Projects/ankaboot-source/m3llm/landing/ 2>/dev/null || true
rm -rf /home/badreddine/Projects/ankaboot-source/m3llm/landing/.git
```

- [ ] **Step 3: Copy brand assets into `landing/public/`**

```bash
cp openweb-ui/static/static/favicon.ico landing/public/
cp openweb-ui/static/static/favicon.png landing/public/
cp openweb-ui/static/static/favicon.svg landing/public/
cp openweb-ui/static/static/m3llm-coffee.svg landing/public/
```

- [ ] **Step 4: Create `landing/.gitignore`**

```gitignore
# build output
dist/
# dependencies
node_modules/
# astro
.astro/
# environment
.env
.env.production
# logs
npm-debug.log*
# OS
.DS_Store
```

- [ ] **Step 5: Install dependencies and verify build works**

```bash
cd landing
npm install
npm run build
```

Expected: `dist/` directory created with `index.html`, `_astro/` folder. No errors.

- [ ] **Step 6: Clean up template pages we don't need**

Remove template pages that are not part of our spec (we'll create our own):
```bash
rm -f landing/src/pages/about.astro
rm -f landing/src/pages/pricing.astro
rm -f landing/src/pages/faq.astro
rm -f landing/src/pages/contact.astro
rm -f landing/src/pages/login.astro
rm -f landing/src/pages/signup.astro
rm -f landing/src/pages/privacy.mdx
rm -f landing/src/pages/rss.xml.js
rm -rf landing/src/pages/blog
rm -f landing/src/pages/404.astro
```

Remove template blocks we don't need:
```bash
rm -f landing/src/components/blocks/navbar.tsx
rm -f landing/src/components/blocks/pricing.tsx
rm -f landing/src/components/blocks/pricing-table.tsx
rm -f landing/src/components/blocks/faq.tsx
rm -f landing/src/components/blocks/logos.tsx
rm -f landing/src/components/blocks/contact.tsx
rm -f landing/src/components/blocks/about-hero.tsx
rm -f landing/src/components/blocks/about-section.tsx
rm -f landing/src/components/blocks/blog-post.tsx
rm -f landing/src/components/blocks/blog-posts.tsx
rm -f landing/src/components/blocks/investors.tsx
rm -f landing/src/components/blocks/login-section.tsx
rm -f landing/src/components/blocks/signup-section.tsx
rm -f landing/src/components/blocks/resource-allocation.tsx
```

Keep: `hero.tsx`, `features.tsx`, `footer.tsx`, `testimonials.tsx` (we'll adapt these).

- [ ] **Step 7: Commit**

```bash
cd /home/badreddine/Projects/ankaboot-source/m3llm
git add landing/
git commit -m "feat(welcome): scaffold Astro project from mainline-astro-template

Cloned shadcnblocks/mainline-astro-template (Astro 5 + React 19 + Tailwind 4 + shadcn/ui).
Copied brand assets (favicon, m3llm-coffee.svg) into public/.
Removed unused template pages and blocks.
Build verified: npm run build succeeds."
```

---

## Task 2: Configure i18n and create the content dictionary

**Files:**
- Create: `landing/src/i18n/ui.ts`
- Create: `landing/src/i18n/utils.ts`
- Create: `landing/src/i18n/content.ts`
- Modify: `landing/astro.config.mjs`

- [ ] **Step 1: Update `astro.config.mjs` with i18n config**

Read the current `landing/astro.config.mjs` (from the template). Replace its content with:

```js
import { defineConfig } from 'astro/config';
import react from '@astrojs/react';
import tailwindcss from '@tailwindcss/vite';
import mdx from '@astrojs/mdx';

export default defineConfig({
  site: 'https://m3llm.cafe',
  output: 'static',
  i18n: {
    locales: ['fr', 'ar'],
    defaultLocale: 'fr',
    routing: {
      prefixDefaultLocale: false,
      redirectToDefaultLocale: false,
      fallbackType: 'rewrite',
    },
  },
  integrations: [react(), mdx()],
  vite: { plugins: [tailwindcss()] },
});
```

Note: Remove the `sitemap()` integration if present — we don't need it for a single landing page. Keep `mdx()` only if the template's `global.css` or other files depend on it; otherwise remove it too.

- [ ] **Step 2: Create `landing/src/i18n/ui.ts`**

```ts
export const languages = { fr: 'Français', ar: 'العربية' } as const;
export type Lang = keyof typeof languages;
export const defaultLang: Lang = 'fr';
export const rtlLocales: Lang[] = ['ar'];
export const isRtl = (lang: string): boolean => rtlLocales.includes(lang as Lang);
```

- [ ] **Step 3: Create `landing/src/i18n/utils.ts`**

```ts
import { languages, defaultLang, type Lang } from './ui';
import { content } from './content';

export function getLangFromUrl(url: URL): Lang {
  const [, lang] = url.pathname.split('/');
  if (lang in languages) return lang as Lang;
  return defaultLang;
}

export function useTranslations(lang: Lang) {
  return function t(key: string): string {
    return content[lang]?.[key] ?? content[defaultLang][key] ?? key;
  };
}

export function translatePath(path: string, lang: Lang): string {
  return lang === defaultLang ? path : `/${lang}${path}`;
}
```

- [ ] **Step 4: Create `landing/src/i18n/content.ts`**

This is the single source of truth for all bilingual copy. Every string from the spec §4.2 copy table goes here.

```ts
import type { Lang } from './ui';

export const content: Record<Lang, Record<string, string>> = {
  fr: {
    // Meta
    title: 'm3llm — votre assistant tunisien',
    // Hero
    motto: 'Au service de l\u2019utilisateur, uniquement',
    inputPlaceholder: 'Vas-y, je peux t\u2019aider ?',
    ctaPrimary: 'Créer un compte',
    ctaSecondary: 'Se connecter',
    // Value props
    pillar1Title: "Pas d'OpenAI / GAMAM",
    pillar1Desc: 'Non aligné à la politique étrangère américaine',
    pillar2Title: 'Hébergé en Tunisie',
    pillar2Desc: 'Conçu par des Tunisiens',
    pillar3Title: 'Outils & Savoir',
    pillar3Desc: 'De vrais outils pour vos vrais besoins',
    // Capabilities
    capabilitiesHeading: 'Capacités',
    metaFree: 'Gratuit',
    metaDialect: 'En arabe tunisien',
    capScience: 'Sciences',
    capScienceTag: 'Recherche d\u2019articles + PDF',
    capGarden: 'Jardinage',
    capGardenTag: 'Conseils adaptés à la Tunisie',
    capJob: 'Emploi',
    capJobTag: 'CV + lettre de motivation en PDF',
    capNews: 'Actualités',
    capNewsTag: 'Tunisie puis international',
    capFlash: 'Flashcards',
    capFlashTag: 'Révisions interactives',
    capVisuals: 'Visuels',
    capVisualsTag: 'Tableaux, graphiques, schémas',
    capIslam: 'Islam',
    capIslamTag: 'Horaires, Coran, Hadith',
    capWeather: 'Météo',
    capWeatherTag: 'Prévisions + conditions de baignade',
    // Personas
    personasHeading: 'À qui ça sert ?',
    personaStudent: "L'élève",
    personaStudentEx: 'Prépare ton Bac avec devoirs, fiches et flashcards tunisiens.',
    personaTeacher: 'L\u2019enseignant',
    personaTeacherEx: 'Génère devoirs et fiches de révision alignés au programme officiel.',
    personaPro: 'Le professionnel',
    personaProEx: 'CV et lettre de motivation en PDF, recherche d\u2019offres sur les sites tunisiens.',
    personaParent: 'Le parent',
    personaParentEx: 'Aide tes enfants dans leurs devoirs et suis leur progression.',
    // Prompt grid
    promptHeading: 'Essayez maintenant',
    cardHint: 'Inscrivez-vous pour essayer',
    // Footer
    footerTools: 'Outils',
    footerCompany: 'Société',
    footerFollow: 'Suivez-nous',
    footerAbout: 'À propos',
    footerFaq: 'FAQ',
    footerContact: 'Contact',
    footerTerms: 'Conditions',
    footerPrivacy: 'Confidentialité',
    footerCopyright: '© 2026 m3llm',
    // Cookie banner
    cookieText: 'Nous utilisons des cookies pour améliorer votre expérience. Acceptez-vous ?',
    cookieAccept: 'Accepter',
    // Language picker
    langSwitchTo: 'ع',
  },
  ar: {
    // Meta
    title: 'm3llm — مساعدك التونسي',
    // Hero
    motto: 'في خدمة المستخدم، فقط',
    inputPlaceholder: 'تفضّل، نجم نعاونك؟',
    ctaPrimary: 'إشترك الآن',
    ctaSecondary: 'تسجيل الدخول',
    // Value props
    pillar1Title: 'ما عندناش OpenAI / GAMAM',
    pillar1Desc: 'ما متأثرينش بالسياسة الأمريكية',
    pillar2Title: 'مخدّم في تونس',
    pillar2Desc: 'يصنعو تونسيين',
    pillar3Title: 'أدوات و معرفة',
    pillar3Desc: 'أدوات حقيقية لحاجاتك الحقيقية',
    // Capabilities
    capabilitiesHeading: 'قدرات m3llm',
    metaFree: 'مجاني',
    metaDialect: 'بالعربية التونسية',
    capScience: 'بحث علمي',
    capScienceTag: 'بحث عن مقالات + PDF',
    capGarden: 'بستنة',
    capGardenTag: 'نصائح مبنية على تونس',
    capJob: 'سيرة ذاتية',
    capJobTag: 'CV + خطاب الترشّح في PDF',
    capNews: 'أخبار',
    capNewsTag: 'تونس ثم دولي',
    capFlash: 'بطاقات تعليمية',
    capFlashTag: 'مراجعات تفاعلية',
    capVisuals: 'رسوم بيانية',
    capVisualsTag: 'جداول، رسوم، مخططات',
    capIslam: 'أوقات الصلاة',
    capIslamTag: 'أوقات، قرآن، حديث',
    capWeather: 'الطقس',
    capWeatherTag: 'توقعات + حالات السباحة',
    // Personas
    personasHeading: 'من يمكنه الاستفادة؟',
    personaStudent: 'الطالب',
    personaStudentEx: 'جهّز الباكالوريا بفروض و بطاقات تعليمية تونسية.',
    personaTeacher: 'الأستاذ',
    personaTeacherEx: 'أنتج فروض و بطاقات مراجعة على قدر البرنامج الرسمي.',
    personaPro: 'المهني',
    personaProEx: 'CV و خطاب الترشّح في PDF، و قلة على عروض الشغل التونسية.',
    personaParent: 'الولي',
    personaParentEx: 'اعاون ولدك في الفروض و تابع تطوّرو.',
    // Prompt grid
    promptHeading: 'جرّب الآن',
    cardHint: 'إشترك باش تجرب',
    // Footer
    footerTools: 'أدوات',
    footerCompany: 'الشركة',
    footerFollow: 'تابعونا',
    footerAbout: 'معلومات عنا',
    footerFaq: 'الأسئلة الشائعة',
    footerContact: 'إتصل بنا',
    footerTerms: 'شروط الاستعمال',
    footerPrivacy: 'سياسة الخصوصية',
    footerCopyright: '© 2026 m3llm',
    // Cookie banner
    cookieText: 'نستعمل ملفات تعريف الارتباط لتحسين تجربتك. هل توافق؟',
    cookieAccept: 'موافق',
    // Language picker
    langSwitchTo: 'FR',
  },
};
```

Also add the 14 prompt suggestion cards as a structured array (shared across locales, only the title differs by language):

```ts
export const promptCards: { emoji: string; titleFr: string; titleAr: string; teaserFr: string; teaserAr: string }[] = [
  { emoji: '♟️', titleFr: 'Echecs', titleAr: 'مدرب الشطرنج', teaserFr: 'Propose-moi un puzzle d\u2019échecs. Au choix : (1) un puzzle aléatoire...', teaserAr: 'اقترح عليّ لغز شطرنج. بالاختيار: (1) لغز عشوائي...' },
  { emoji: '🌱', titleFr: 'Jardinage', titleAr: 'طبيعة وفلاحة', teaserFr: 'Donne-moi des conseils de jardinage précis pour [type de culture]...', teaserAr: 'اعطيني نصائح فلاحة دقيقة لـ [نوع الزراعة]...' },
  { emoji: '🎓', titleFr: 'Sciences', titleAr: 'بحث علمي', teaserFr: 'Recherche les articles scientifiques les plus récents sur [sujet]...', teaserAr: 'بحث على أحدث المقالات العلمية في [الموضوع]...' },
  { emoji: '📿', titleFr: 'Islam', titleAr: 'أوقات الصلاة، قران وسنة', teaserFr: 'Donne-moi les horaires de prières exacts pour aujourd\u2019hui...', teaserAr: 'اعطيني أوقات الصلاة اليوم...' },
  { emoji: '⚽', titleFr: 'Football', titleAr: 'المعلق الرياضي', teaserFr: 'Donne-moi les dernières nouvelles du football tunisien...', teaserAr: 'اعطيني آخر أخبار الكرة التونسية...' },
  { emoji: '📰', titleFr: 'Actualités', titleAr: 'أخبار تونس ودولي', teaserFr: 'Donne-moi les actualités principales par catégorie...', teaserAr: 'اعطيني الأخبار الرئيسية حسب التصنيف...' },
  { emoji: '🫀', titleFr: 'Santé', titleAr: 'طب طبيعي', teaserFr: 'Propose-moi un conseil ou un remède préventif simple et naturel...', teaserAr: 'اقترح عليّ نصيحة أو علاج وقائي بسيط وطبيعي...' },
  { emoji: '🌚', titleFr: 'Raconte-moi une histoire', titleAr: 'قصة الليل', teaserFr: 'Raconte-moi une histoire pour enfant tunisien.', teaserAr: 'احكيلي قصة لتونسي صغير.' },
  { emoji: '🍽️', titleFr: 'Cuisine', titleAr: 'طبخ تونسي', teaserFr: 'Je veux cuisiner tunisien. Pose-moi les bonnes questions...', teaserAr: 'نبغ نطبخ تونسي. اسقسمني الأسئلة...' },
  { emoji: '🛍️', titleFr: 'Bonnes Affaires', titleAr: 'بيع واشري', teaserFr: 'Trouve-moi une bonne affaire de [catégorie] près de ma localisation...', teaserAr: 'لقّيلي صفقة [تصنيف] قريبة مني...' },
  { emoji: '💻', titleFr: 'Code', titleAr: 'برمج لي بالوشي', teaserFr: 'Aide-moi à développer une application web ou mobile...', teaserAr: 'اعاونني نبرمج تطبيق ويب أو موبايل...' },
  { emoji: '👔', titleFr: 'Emploi', titleAr: 'دبرلي خدمة', teaserFr: 'Je cherche un emploi : dis-moi quel poste, quelle ville...', teaserAr: 'نبغي خدمة: قلّي أي منصب، أي مدينة...' },
  { emoji: '📚', titleFr: 'Études', titleAr: 'الموسوعة المدرسية وتقوية', teaserFr: 'Aide-moi à organiser mes études tunisiennes. Je suis en [classe]...', teaserAr: 'اعاونني نبرمج دراستي. نانا في [قسم]...' },
  { emoji: '🏤', titleFr: 'Administration', titleAr: 'إجراءات إدارية بلا عرق', teaserFr: 'Je veux réussir une démarche administrative tunisienne...', teaserAr: 'نبغ ننجح في إجراء إداري تونسي...' },
];
```

- [ ] **Step 5: Verify build still works**

```bash
cd landing && npm run build
```

Expected: Build succeeds (the new i18n files are not yet imported by any page, but they must compile without TypeScript errors).

- [ ] **Step 6: Commit**

```bash
git add landing/src/i18n/ landing/astro.config.mjs
git commit -m "feat(welcome): add i18n infrastructure and bilingual content dictionary

- astro.config.mjs: i18n config (fr default + ar, prefixDefaultLocale: false)
- src/i18n/ui.ts: language config, RTL locales
- src/i18n/utils.ts: getLangFromUrl, useTranslations, translatePath
- src/i18n/content.ts: all FR+AR strings + 14 prompt card definitions"
```

---

## Task 3: Create the Base layout and theme overrides

**Files:**
- Create: `landing/src/layouts/Base.astro`
- Modify: `landing/src/styles/global.css`
- Create: `landing/src/components/LanguagePicker.astro`

- [ ] **Step 1: Create `landing/src/layouts/Base.astro`**

```astro
---
import { getLangFromUrl } from '../i18n/utils';
import { isRtl } from '../i18n/ui';
import { useTranslations } from '../i18n/utils';
import '../styles/global.css';

const lang = getLangFromUrl(Astro.url);
const dir = isRtl(lang) ? 'rtl' : 'ltr';
const t = useTranslations(lang);
const title = t('title');
---

<!DOCTYPE html>
<html lang={lang} dir={dir}>
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>{title}</title>
  <meta name="description" content={lang === 'ar' ? 'm3llm — مساعدك الذكي بالعامية التونسية' : 'm3llm — votre assistant tunisien'} />
  <link rel="icon" href="/favicon.ico" />
  <link rel="icon" type="image/svg+xml" href="/favicon.svg" />
  <link rel="apple-touch-icon" href="/favicon.png" />
  <!-- Harmattan font for Arabic pages -->
  {dir === 'rtl' && (
    <link rel="preconnect" href="https://fonts.googleapis.com" />
    <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
    <link href="https://fonts.googleapis.com/css2?family=Harmattan:wght@400;700&display=swap" rel="stylesheet" />
  )}
</head>
<body>
  <slot />
  <!-- Welcome cookie: set on page load so Caddy doesn't redirect to /welcome again -->
  <script is:inline>
    document.cookie = 'm3llm_welcome=1; max-age=31536000; path=/; SameSite=Lax';
  </script>
</body>
</html>
```

Note: We use Google Fonts CDN for Harmattan in v1 for simplicity. The spec mentions self-hosting via Astro Fonts API — that can be a v2 optimization. The CDN link only loads on Arabic pages (`dir === 'rtl'`).

- [ ] **Step 2: Override theme in `landing/src/styles/global.css`**

Read the current `global.css` from the template. It uses Tailwind 4 `@import "tailwindcss"` and OKLCH CSS custom properties. Add the m3llm brand palette overrides at the END of the file (after the template's existing content). Do NOT remove the template's existing styles — just override the color variables.

Append to `landing/src/styles/global.css`:

```css
/* === m3llm brand palette overrides === */
:root {
  --background: oklch(0.97 0.01 80);       /* Floral White #fff8ed */
  --foreground: oklch(0.25 0.02 50);       /* Dark Coffee #3d2b20 */
  --primary: oklch(0.35 0.03 50);          /* Deep Mocha #4a3a30 */
  --primary-foreground: oklch(0.97 0.01 80); /* Floral White */
  --card: oklch(0.95 0.01 80);             /* Linen #f5efe6 */
  --muted: oklch(0.92 0.01 80);            /* Soft Linen #ebe4da */
  --border: oklch(0.85 0.02 70);           /* Pale Oak #d4c4b4 */
  --radius: 0.75rem;
}

.dark {
  --background: oklch(0.15 0.01 50);       /* #171717 */
  --foreground: oklch(0.97 0.01 80);       /* Floral White */
  --primary: oklch(0.75 0.03 70);          /* Pale Oak #d4c4b4 */
  --primary-foreground: oklch(0.25 0.02 50); /* Dark Coffee */
  --card: oklch(0.22 0.01 50);             /* #262626 */
  --muted: oklch(0.25 0.01 50);
  --border: oklch(0.30 0.01 50);
}

/* m3llm motto: Harmattan font, regular weight, tight tracking */
.motto {
  font-family: 'Harmattan', system-ui, sans-serif;
  font-weight: 400;
  letter-spacing: -0.02em;
  font-size: clamp(1.75rem, 5vw, 3rem);
  text-wrap: balance;
  line-height: 1.2;
}

/* Section headings */
.section-heading {
  font-weight: 700;
  font-size: clamp(1.25rem, 3vw, 1.75rem);
  text-wrap: balance;
}

/* Dark inversion block (value props) */
.inversion-block {
  background: var(--primary);
  color: var(--primary-foreground);
}
.dark .inversion-block {
  background: oklch(0.97 0.01 80);   /* Floral White */
  color: oklch(0.25 0.02 50);        /* Dark Coffee */
}

/* RTL: use Harmattan for all text on Arabic pages */
[dir="rtl"] body {
  font-family: 'Harmattan', system-ui, sans-serif;
}

/* Fade-and-rise entrance animation */
.reveal {
  opacity: 0;
  transform: translateY(8px);
  transition: opacity 0.7s ease, transform 0.7s ease;
}
.reveal.visible {
  opacity: 1;
  transform: translateY(0);
}
```

- [ ] **Step 3: Create `landing/src/components/LanguagePicker.astro`**

```astro
---
import { getLangFromUrl, translatePath } from '../i18n/utils';
import { languages, defaultLang } from '../i18n/ui';

const currentLang = getLangFromUrl(Astro.url);
// Strip locale prefix from current path to get the base path
let basePath = Astro.url.pathname;
if (currentLang !== defaultLang) {
  basePath = basePath.replace(`/${currentLang}`, '') || '/';
}
---

<div class="lang-picker">
  {Object.entries(languages).map(([code, label]) => (
    <a
      href={translatePath(basePath, code as keyof typeof languages)}
      class:list={["lang-link", { active: currentLang === code }]}
      aria-current={currentLang === code ? 'true' : undefined}
    >
      {code === 'fr' ? 'FR' : 'ع'}
    </a>
  ))}
</div>

<style>
.lang-picker { display: flex; gap: 0.5rem; align-items: center; }
.lang-link { font-size: 0.875rem; font-weight: 600; padding: 0.25rem 0.5rem; border-radius: 0.375rem; text-decoration: none; color: var(--muted-foreground); }
.lang-link.active { color: var(--foreground); background: var(--muted); }
.lang-link:hover { color: var(--foreground); }
</style>
```

- [ ] **Step 4: Verify build**

```bash
cd landing && npm run build
```

Expected: Build succeeds. No TypeScript errors.

- [ ] **Step 5: Commit**

```bash
git add landing/src/layouts/Base.astro landing/src/styles/global.css landing/src/components/LanguagePicker.astro
git commit -m "feat(welcome): add Base layout, brand theme overrides, language picker

- Base.astro: per-locale html lang+dir, Harmattan font on AR pages, welcome cookie
- global.css: m3llm mocha/cream OKLCH palette overrides, motto class, inversion block, RTL, reveal animation
- LanguagePicker.astro: FR/ع switcher linking /welcome ↔ /ar/welcome"
```

---

## Task 4: Create the 6 React block components

**Files:**
- Create: `landing/src/components/blocks/Hero.tsx`
- Create: `landing/src/components/blocks/ValueProps.tsx`
- Create: `landing/src/components/blocks/Capabilities.tsx`
- Create: `landing/src/components/blocks/Personas.tsx`
- Create: `landing/src/components/blocks/PromptGrid.tsx`
- Create: `landing/src/components/blocks/Footer.tsx`
- Create: `landing/src/components/CookieBanner.tsx`

All blocks receive `lang: Lang` as a prop and use `useTranslations(lang)` to get content. All interactive elements (input, CTAs, cards) redirect to `https://m3llm.cafe/auth?tab=signup` or `?tab=login`.

- [ ] **Step 1: Create `landing/src/components/blocks/Hero.tsx`**

```tsx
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
```

- [ ] **Step 2: Create `landing/src/components/blocks/ValueProps.tsx`**

```tsx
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
```

- [ ] **Step 3: Create `landing/src/components/blocks/Capabilities.tsx`**

```tsx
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
```

- [ ] **Step 4: Create `landing/src/components/blocks/Personas.tsx`**

```tsx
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
```

- [ ] **Step 5: Create `landing/src/components/blocks/PromptGrid.tsx`**

```tsx
import { useTranslations } from '../../i18n/utils';
import type { Lang } from '../../i18n/ui';
import { promptCards } from '../../i18n/content';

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
            className="block p-4 rounded-xl border border-border bg-card hover:shadow-md hover:-translate-y-0.5 transition"
          >
            <h3 className="font-semibold mb-1">
              {card.emoji} {lang === 'ar' ? card.titleAr : card.titleFr}
            </h3>
            <p className="text-sm text-muted-foreground line-clamp-2">
              {lang === 'ar' ? card.teaserAr : card.teaserFr}
            </p>
            <span className="text-xs text-muted-foreground mt-2 block">{t('cardHint')}</span>
          </a>
        ))}
      </div>
    </section>
  );
}
```

- [ ] **Step 6: Create `landing/src/components/blocks/Footer.tsx`**

```tsx
import { useTranslations } from '../../i18n/utils';
import type { Lang } from '../../i18n/ui';

export default function Footer({ lang }: { lang: Lang }) {
  const t = useTranslations(lang);
  const loginUrl = 'https://m3llm.cafe/auth?tab=login';
  const signupUrl = 'https://m3llm.cafe/auth?tab=signup';

  const tools = [
    t('capScience'), t('capGarden'), t('capJob'), t('capNews'),
    t('capFlash'), t('capVisuals'), t('capIslam'), t('capWeather'),
  ];

  return (
    <footer className="border-t border-border py-12 px-4">
      <div className="max-w-4xl mx-auto grid grid-cols-1 md:grid-cols-4 gap-8">
        {/* Column 1: brand */}
        <div className="flex flex-col gap-2">
          <img src="/m3llm-coffee.svg" alt="m3llm" width={32} height={32} />
          <p className="text-sm font-medium">{t('motto')}</p>
          <p className="text-xs text-muted-foreground">{t('footerCopyright')}</p>
        </div>
        {/* Column 2: tools */}
        <div>
          <h4 className="font-semibold mb-3 text-sm">{t('footerTools')}</h4>
          <ul className="space-y-1.5">
            {tools.map((tool, i) => (
              <li key={i}><a href="#capabilities" className="text-sm text-muted-foreground hover:text-foreground">{tool}</a></li>
            ))}
          </ul>
        </div>
        {/* Column 3: company */}
        <div>
          <h4 className="font-semibold mb-3 text-sm">{t('footerCompany')}</h4>
          <ul className="space-y-1.5">
            <li><a href={signupUrl} className="text-sm text-muted-foreground hover:text-foreground">{t('footerAbout')}</a></li>
            <li><a href={signupUrl} className="text-sm text-muted-foreground hover:text-foreground">{t('footerFaq')}</a></li>
            <li><a href={signupUrl} className="text-sm text-muted-foreground hover:text-foreground">{t('footerContact')}</a></li>
            <li><a href={signupUrl} className="text-sm text-muted-foreground hover:text-foreground">{t('footerTerms')}</a></li>
            <li><a href={signupUrl} className="text-sm text-muted-foreground hover:text-foreground">{t('footerPrivacy')}</a></li>
          </ul>
        </div>
        {/* Column 4: social + language */}
        <div>
          <h4 className="font-semibold mb-3 text-sm">{t('footerFollow')}</h4>
          <div className="flex gap-3 mb-4">
            {/* Social icons (placeholder SVGs) */}
            <a href={signupUrl} aria-label="Discord" className="text-muted-foreground hover:text-foreground">
              <svg width="20" height="20" viewBox="0 0 24 24" fill="currentColor"><path d="M20.317 4.37a19.79 19.79 0 0 0-4.885-1.515.074.074 0 0 0-.079.037c-.21.375-.444.872-.608 1.25a18.27 18.27 0 0 0-5.487 0 12.64 12.64 0 0 0-.617-1.25.077.077 0 0 0-.079-.037A19.736 19.736 0 0 0 3.677 4.37a.07.07 0 0 0-.032.027C.533 9.046-.32 13.58.099 18.057a.082.082 0 0 0 .031.057 19.9 19.9 0 0 0 5.993 3.03.078.078 0 0 0 .084-.028c.462-.63.874-1.295 1.226-1.994a.076.076 0 0 0-.041-.106 13.107 13.107 0 0 1-1.872-.892.077.077 0 0 1-.008-.128 10.2 10.2 0 0 0 .372-.292.074.074 0 0 1 .077-.01c3.928 1.793 8.18 1.793 12.062 0a.074.074 0 0 1 .078.01c.12.098.246.198.373.292a.077.077 0 0 1-.006.127 12.299 12.299 0 0 1-1.873.892.077.077 0 0 0-.041.107c.36.698.772 1.362 1.225 1.993a.076.076 0 0 0 .084.028 19.839 19.839 0 0 0 6.002-3.03.077.077 0 0 0 .032-.054c.5-5.177-.838-9.674-3.549-13.66a.061.061 0 0 0-.031-.03zM8.02 15.33c-1.183 0-2.157-1.085-2.157-2.419 0-1.333.956-2.419 2.157-2.419 1.21 0 2.176 1.096 2.157 2.42 0 1.333-.956 2.418-2.157 2.418zm7.975 0c-1.183 0-2.157-1.085-2.157-2.419 0-1.333.955-2.419 2.157-2.419 1.21 0 2.176 1.096 2.157 2.42 0 1.333-.946 2.418-2.157 2.418z"/></svg>
            </a>
            <a href={signupUrl} aria-label="GitHub" className="text-muted-foreground hover:text-foreground">
              <svg width="20" height="20" viewBox="0 0 24 24" fill="currentColor"><path d="M12 .297c-6.63 0-12 5.373-12 12 0 5.303 3.438 9.8 8.205 11.385.6.113.82-.258.82-.577 0-.285-.01-1.04-.015-2.04-3.338.724-4.042-1.61-4.042-1.61C4.422 18.07 3.633 17.7 3.633 17.7c-1.087-.744.084-.729.084-.729 1.205.084 1.838 1.236 1.838 1.236 1.07 1.835 2.809 1.305 3.495.998.108-.776.417-1.305.76-1.605-2.665-.3-5.466-1.332-5.466-5.93 0-1.31.465-2.38 1.235-3.22-.135-.303-.54-1.523.105-3.176 0 0 1.005-.322 3.3 1.23.96-.267 1.98-.399 3-.405 1.02.006 2.04.138 3 .405 2.28-1.552 3.285-1.23 3.285-1.23.645 1.653.24 2.873.12 3.176.765.84 1.23 1.91 1.23 3.22 0 4.61-2.805 5.625-5.475 5.92.42.36.81 1.096.81 2.22 0 1.606-.015 2.896-.015 3.286 0 .315.21.69.825.57C20.565 22.092 24 17.592 24 12.297c0-6.627-5.373-12-12-12"/></svg>
            </a>
          </div>
          <div className="flex gap-3 text-sm">
            <a href={loginUrl} className="text-muted-foreground hover:text-foreground">{t('ctaSecondary')}</a>
            <span className="text-muted-foreground">·</span>
            <a href={signupUrl} className="text-muted-foreground hover:text-foreground">{t('ctaPrimary')}</a>
          </div>
        </div>
      </div>
    </footer>
  );
}
```

- [ ] **Step 7: Create `landing/src/components/CookieBanner.tsx`**

```tsx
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
```

- [ ] **Step 8: Verify build**

```bash
cd landing && npm run build
```

Expected: Build succeeds. No TypeScript errors. (Blocks are not yet imported by any page, but they must compile.)

- [ ] **Step 9: Commit**

```bash
git add landing/src/components/blocks/ landing/src/components/CookieBanner.tsx
git commit -m "feat(welcome): create 6 React block components + cookie banner

- Hero.tsx: avatar + motto + fake input (redirects to signup) + 2 CTAs
- ValueProps.tsx: dark inversion 3-pillar strip
- Capabilities.tsx: 8-tool icon grid with metadata spans
- Personas.tsx: 4 persona cards with concrete examples
- PromptGrid.tsx: 14 prompt suggestion cards in 2-col grid
- Footer.tsx: 4-column footer directory (brand, tools, company, social)
- CookieBanner.tsx: localStorage-based cookie consent"
```

---

## Task 5: Create the Astro pages

**Files:**
- Create: `landing/src/pages/index.astro`
- Create: `landing/src/pages/welcome.astro`
- Create: `landing/src/pages/ar/welcome.astro`
- Delete: `landing/src/pages/index.astro` (template's original — replace with redirect)

- [ ] **Step 1: Replace `landing/src/pages/index.astro` with a redirect to /welcome**

```astro
---
// Static redirect to /welcome (since Astro's redirectToDefaultLocale is SSR-only)
---
<!DOCTYPE html>
<html>
<head>
  <meta http-equiv="refresh" content="0;url=/welcome" />
  <link rel="canonical" href="/welcome" />
</head>
<body></body>
</html>
```

- [ ] **Step 2: Create `landing/src/pages/welcome.astro` (FR)**

```astro
---
import Base from '../layouts/Base.astro';
import Hero from '../components/blocks/Hero.tsx';
import ValueProps from '../components/blocks/ValueProps.tsx';
import Capabilities from '../components/blocks/Capabilities.tsx';
import Personas from '../components/blocks/Personas.tsx';
import PromptGrid from '../components/blocks/PromptGrid.tsx';
import Footer from '../components/blocks/Footer.tsx';
import CookieBanner from '../components/CookieBanner.tsx';
import LanguagePicker from '../components/LanguagePicker.astro';
import { getLangFromUrl } from '../i18n/utils';

const lang = getLangFromUrl(Astro.url);
---

<Base>
  <div class="fixed top-4 right-4 z-40">
    <LanguagePicker />
  </div>

  <main>
    <div class="reveal"><Hero lang={lang} client:load /></div>
    <div class="reveal"><ValueProps lang={lang} client:load /></div>
    <div class="reveal" id="capabilities"><Capabilities lang={lang} client:load /></div>
    <div class="reveal"><Personas lang={lang} client:load /></div>
    <div class="reveal"><PromptGrid lang={lang} client:load /></div>
    <div class="reveal"><Footer lang={lang} client:load /></div>
  </main>

  <CookieBanner lang={lang} client:only="react" />

  <script is:inline>
    // Fade-and-rise: IntersectionObserver adds .visible class when sections enter viewport
    const observer = new IntersectionObserver((entries) => {
      entries.forEach((entry) => {
        if (entry.isIntersecting) {
          entry.target.classList.add('visible');
          observer.unobserve(entry.target);
        }
      });
    }, { threshold: 0.1, rootMargin: '0px 0px -50px 0px' });

    // Stagger: delay each section by 0.1s
    document.querySelectorAll('.reveal').forEach((el, i) => {
      (el as HTMLElement).style.transitionDelay = `${i * 0.1}s`;
      observer.observe(el);
    });
  </script>
</Base>
```

- [ ] **Step 3: Create `landing/src/pages/ar/welcome.astro` (AR)**

Identical to `welcome.astro` — the `Base` layout automatically sets `lang="ar"` and `dir="rtl"` based on the URL. The `getLangFromUrl(Astro.url)` returns `'ar'` for this route.

```astro
---
import Base from '../../layouts/Base.astro';
import Hero from '../../components/blocks/Hero.tsx';
import ValueProps from '../../components/blocks/ValueProps.tsx';
import Capabilities from '../../components/blocks/Capabilities.tsx';
import Personas from '../../components/blocks/Personas.tsx';
import PromptGrid from '../../components/blocks/PromptGrid.tsx';
import Footer from '../../components/blocks/Footer.tsx';
import CookieBanner from '../../components/CookieBanner.tsx';
import LanguagePicker from '../../components/LanguagePicker.astro';
import { getLangFromUrl } from '../../i18n/utils';

const lang = getLangFromUrl(Astro.url);
---

<Base>
  <div class="fixed top-4 left-4 z-40">
    <LanguagePicker />
  </div>

  <main>
    <div class="reveal"><Hero lang={lang} client:load /></div>
    <div class="reveal"><ValueProps lang={lang} client:load /></div>
    <div class="reveal" id="capabilities"><Capabilities lang={lang} client:load /></div>
    <div class="reveal"><Personas lang={lang} client:load /></div>
    <div class="reveal"><PromptGrid lang={lang} client:load /></div>
    <div class="reveal"><Footer lang={lang} client:load /></div>
  </main>

  <CookieBanner lang={lang} client:only="react" />

  <script is:inline>
    const observer = new IntersectionObserver((entries) => {
      entries.forEach((entry) => {
        if (entry.isIntersecting) {
          entry.target.classList.add('visible');
          observer.unobserve(entry.target);
        }
      });
    }, { threshold: 0.1, rootMargin: '0px 0px -50px 0px' });

    document.querySelectorAll('.reveal').forEach((el, i) => {
      (el as HTMLElement).style.transitionDelay = `${i * 0.1}s`;
      observer.observe(el);
    });
  </script>
</Base>
```

Note: The language picker is positioned `top-4 left-4` on the AR page (instead of `top-4 right-4` on the FR page) because RTL layouts read right-to-left — the "start" side is the right, so the picker goes on the left.

- [ ] **Step 4: Build and verify output**

```bash
cd landing && npm run build
```

Expected output in `dist/`:
```
dist/
  index.html              ← / (redirect to /welcome)
  welcome/
    index.html            ← /welcome (FR)
  ar/
    welcome/
      index.html          ← /ar/welcome (AR)
  _astro/
    *.css *.js            ← hashed assets
  favicon.ico
  favicon.png
  favicon.svg
  m3llm-coffee.svg
```

Verify:
- `dist/welcome/index.html` contains `<html lang="fr" dir="ltr">`
- `dist/ar/welcome/index.html` contains `<html lang="ar" dir="rtl">`
- Both contain the m3llm motto text
- `dist/index.html` contains `<meta http-equiv="refresh" content="0;url=/welcome">`

- [ ] **Step 5: Commit**

```bash
git add landing/src/pages/
git commit -m "feat(welcome): create FR + AR landing pages

- index.astro: meta refresh redirect to /welcome
- welcome.astro: FR landing page with all 6 sections + fade-and-rise
- ar/welcome.astro: AR landing page (RTL, same sections)
- LanguagePicker positioned right (FR) / left (AR) for RTL"
```

---

## Task 6: Modify Caddyfile and docker-compose.yml

**Files:**
- Modify: `caddy/Caddyfile` (insert matchers between line 25 and line 27)
- Modify: `docker-compose.yml` (add volume mount after line 40)

- [ ] **Step 1: Modify `caddy/Caddyfile`**

Find this block (lines 22-32):
```
    @userSearch path /api/v1/users/search
    handle @userSearch {
        respond "Forbidden" 403
    }

    reverse_proxy open-webui:8080 {
        transport http {
            response_header_timeout 5m
        }
        header_down X-Accel-Buffering no
    }
```

Replace with:
```
    @userSearch path /api/v1/users/search
    handle @userSearch {
        respond "Forbidden" 403
    }

    # Static landing page (Astro build output)
    @static path /welcome /welcome/* /ar/welcome /ar/welcome/* /_astro /_astro/*
    handle @static {
        root * /srv/landing
        file_server
    }

    # Redirect root to /welcome if the user hasn't seen the welcome page yet
    @root_not_welcomed {
        path /
        not header Cookie *m3llm_welcome*
    }
    redir @root_not_welcomed /welcome 302

    handle {
        reverse_proxy open-webui:8080 {
            transport http {
                response_header_timeout 5m
            }
            header_down X-Accel-Buffering no
        }
    }
```

Key changes:
1. `@static` matcher → `file_server` from `/srv/landing` (no prefix stripping — Astro builds with real paths)
2. `@root_not_welcomed` → `redir /welcome 302` (cookie-based, 302 temporary)
3. The existing `reverse_proxy` is now inside a `handle` block (the final catch-all)

- [ ] **Step 2: Modify `docker-compose.yml`**

Find the caddy service volumes (lines 35-40):
```yaml
    volumes:
      - ./caddy/Caddyfile:/etc/caddy/Caddyfile:ro
      - ./caddy/allowed-ips:/etc/caddy/allowed-ips:ro
      - caddy_data:/data
      - caddy_config:/config
      - /var/log/caddy:/var/log/caddy
```

Add the landing volume mount after the last volume line (`/var/log/caddy`):
```yaml
    volumes:
      - ./caddy/Caddyfile:/etc/caddy/Caddyfile:ro
      - ./caddy/allowed-ips:/etc/caddy/allowed-ips:ro
      - caddy_data:/data
      - caddy_config:/config
      - /var/log/caddy:/var/log/caddy
      - ./landing/dist:/srv/landing:ro
```

- [ ] **Step 3: Commit**

```bash
git add caddy/Caddyfile docker-compose.yml
git commit -m "feat(welcome): add Caddy static handler + root redirect + volume mount

Caddyfile:
- @static matcher: file_server for /welcome, /ar/welcome, /_astro/*
- @root_not_welcomed: 302 redirect / → /welcome (cookie-based)
- reverse_proxy moved into handle catch-all block

docker-compose.yml:
- Add ./landing/dist:/srv/landing:ro volume to caddy service"
```

---

## Task 7: Add build step to deploy workflow

**Files:**
- Modify: `.github/workflows/deploy.yml`

- [ ] **Step 1: Add the landing build step**

Find this section in `.github/workflows/deploy.yml` (around line 152-168):

```yaml
            echo "=== Building patched OpenWebUI image ==="
            bash scripts/build_openwebui.sh

            # Convert the Arabic dialectal Whisper model to CTranslate2 int8
```

Insert the landing build step AFTER `bash scripts/build_openwebui.sh` and BEFORE the Whisper model conversion:

```yaml
            echo "=== Building patched OpenWebUI image ==="
            bash scripts/build_openwebui.sh

            # Build the static landing page (Astro). Must run before docker compose up
            # so that landing/dist/ exists for the Caddy volume mount.
            echo "=== Building landing page ==="
            cd landing && npm install && npm run build && cd ..

            # Convert the Arabic dialectal Whisper model to CTranslate2 int8
```

Also add `landing/` to the paths filter at the top of the workflow file if there is a paths trigger, so that changes to the landing page trigger a deploy. Find the `paths:` filter (around line 10-20) and add `'landing/**'` to the list.

- [ ] **Step 2: Commit**

```bash
git add .github/workflows/deploy.yml
git commit -m "ci: add landing page build step to deploy workflow

Run 'cd landing && npm install && npm run build' after OpenWebUI image
build and before docker compose up, so landing/dist/ exists for the
Caddy volume mount."
```

---

## Task 8: Local verification and deploy checklist

**Files:** None (verification only)

- [ ] **Step 1: Verify the full build**

```bash
cd /home/badreddine/Projects/ankaboot-source/m3llm/landing
npm run build
```

Expected: Build succeeds, `dist/` contains `index.html`, `welcome/index.html`, `ar/welcome/index.html`, `_astro/`, favicon files, `m3llm-coffee.svg`.

- [ ] **Step 2: Verify HTML output**

```bash
# FR page should have lang="fr" dir="ltr"
grep '<html' dist/welcome/index.html
# AR page should have lang="ar" dir="rtl"
grep '<html' dist/ar/welcome/index.html
# Root index should redirect
grep 'http-equiv="refresh"' dist/index.html
# FR page should contain the motto
grep 'Au service de' dist/welcome/index.html
# AR page should contain the motto
grep 'في خدمة المستخدم' dist/ar/welcome/index.html
```

- [ ] **Step 3: Verify Caddyfile syntax**

```bash
docker run --rm -v $(pwd)/caddy/Caddyfile:/etc/caddy/Caddyfile:ro caddy:2-alpine caddy validate --config /etc/caddy/Caddyfile
```

Expected: "Caddyfile is valid" with no errors.

- [ ] **Step 4: Post-deploy browser verification checklist**

After deploying to production, verify these 18 steps (from spec §8.1):

1. Navigate to `https://m3llm.cafe/welcome` — FR page loads, hero visible, no console errors.
2. Navigate to `https://m3llm.cafe/ar/welcome` — AR page loads, `dir="rtl"`, Harmattan font active, all text in Arabic.
3. Click the language switcher on `/welcome` → navigates to `/ar/welcome` (and vice versa).
4. Type in the hero input + press Enter → redirects to `https://m3llm.cafe/auth?tab=signup`.
5. Click "Créer un compte" / "إشترك الآن" → redirects to signup.
6. Click "Se connecter" / "تسجيل الدخول" → redirects to login.
7. Click any capability card → redirects to signup.
8. Click any persona card → redirects to signup.
9. Click any prompt suggestion card → redirects to signup.
10. Scroll to footer — 4 columns visible, links present, social icons present.
11. Cookie banner appears on first visit, disappears after "Accepter" / "موافق".
12. Mobile viewport (375px) — all sections stack, grids collapse to 2-col or 1-col, no horizontal scroll.
13. Dark mode (toggle system preference) — colors invert correctly, primary button is Pale Oak (not Deep Mocha).
14. **Root redirect (first visit):** clear all cookies for `m3llm.cafe`, navigate to `https://m3llm.cafe/` → 302 redirects to `https://m3llm.cafe/welcome`.
15. **Root redirect (after welcome):** after visiting `/welcome` (cookie set), navigate to `https://m3llm.cafe/` → no redirect, OWUI loads (auth page for unauthenticated).
16. **Root redirect (cookie cleared):** clear the `m3llm_welcome` cookie, navigate to `/` → 302 redirects to `/welcome` again.
17. `https://m3llm.cafe/_astro/*.css` → serves Astro hashed assets (200, correct content-type).
18. `https://m3llm.cafe/api/v1/*` → still proxies to OpenWebUI (not intercepted by the static handler).

- [ ] **Step 5: Final commit (if any fixes were needed)**

If any verification step fails, fix the issue and commit with a descriptive message. If all passes, no commit needed.