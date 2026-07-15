# m3llm Public Welcome / Landing Page

**Date:** 2026-07-15
**Status:** Design (pending user review)
**Author:** Orchestrator (brainstorming with user)

---

## 1. Goal

A public, unauthenticated landing page at `m3llm.cafe/welcome` that mimics the look and feel of the m3llm chat app — avatar, greeting, chat input, prompt suggestion cards — but redirects every interactive attempt (clicking a suggestion, typing in the input, pressing a CTA) to the signup or login page on `m3llm.cafe/auth`. The page is a marketing surface that showcases m3llm's value proposition and tool catalog without requiring an account.

The OpenWebUI app stays at `m3llm.cafe` (root) as today. Static pages are served by Caddy under path prefixes (starting with `/welcome`) before the reverse_proxy catch-all. The pattern is extensible — future static pages (`/about`, `/pricing`, etc.) follow the same approach.

**Unauthenticated root redirect:** When a user navigates to `m3llm.cafe/` (root) without a `m3llm_welcome` cookie, Caddy redirects them to `/welcome`. The welcome page JS sets this cookie on page load, so it's a one-time gate — subsequent visits to `/` go straight to the app (where OWUI's own auth guard redirects to `/auth` if no JWT in `localStorage.token`).

The cookie is just a "has seen the welcome page" flag — not an auth token. Actual auth is still OWUI's JWT in `localStorage.token`. **No Docker rebuild needed** — this is entirely Caddy + static JS.

---

## 2. Architecture

### 2.1 Path-based routing (single domain)

| URL path | Serves | How |
|---|---|---|
| `m3llm.cafe/welcome` | FR landing page (static HTML, built by Astro) | Caddy `file_server` from `dist/`, matched before the reverse_proxy |
| `m3llm.cafe/ar/welcome` | AR landing page (static HTML, built by Astro, RTL) | Caddy `file_server` from `dist/` |
| `m3llm.cafe/_astro/*` | Astro hashed assets (CSS, JS, fonts) | Caddy `file_server` from `dist/` |
| `m3llm.cafe/*` (everything else) | OpenWebUI app (as today) | Caddy `reverse_proxy open-webui:8080` (unchanged) |

**Why this approach:** No new subdomains, no new TLS certs, no `WEBUI_URL` change, no OAuth callback update, no DNS changes. Caddy matches static paths first and serves built files; everything else falls through to the existing reverse_proxy. The pattern is extensible — adding `/about` or `/pricing` later is a new Astro page + one Caddyfile line.

**i18n routing:** Two separate routes built at compile time — `/welcome` (FR, default, no locale prefix) and `/ar/welcome` (AR, prefixed). This gives proper per-locale `<html lang>` + `dir`, better SEO (search engines index both language versions), and no client-side JS language swap. A language switcher links between the two routes.

**Routing order in Caddyfile** (order matters — static paths must be matched before the catch-all reverse_proxy):
```
m3llm.cafe {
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
        reverse_proxy open-webui:8080
    }
}
```

The `302` (temporary) redirect ensures browsers re-check the cookie on each visit — if the user clears the cookie, they'll see the welcome page again. The `not header Cookie *m3llm_welcome*` matcher checks for the cookie's presence; Caddy doesn't need to read its value.

### 2.2 Project structure (Astro + React + shadcn/ui)

The landing page is an Astro project based on the [mainline-astro-template](https://github.com/shadcnblocks/mainline-astro-template) (Astro 5 + React 19 + Tailwind CSS 4 + shadcn/ui + TypeScript). The template provides pre-built React blocks (hero, features, footer, testimonials, etc.) and the full shadcn/ui component library — we adapt these rather than building from scratch.

```
landing/
├── astro.config.mjs          # i18n config, React + Tailwind integrations, Harmattan font
├── package.json
├── tsconfig.json
├── components.json            # shadcn/ui config
├── public/
│   ├── favicon.ico/png/svg    # copied from openweb-ui/static/static/
│   └── m3llm-coffee.svg       # copied (hero avatar)
├── src/
│   ├── i18n/
│   │   ├── ui.ts              # languages, defaultLang, rtlLocales, isRtl
│   │   ├── utils.ts           # getLangFromUrl, useTranslations, translatePath
│   │   └── content.ts         # all bilingual content (FR + AR strings for every section)
│   ├── layouts/
│   │   └── Base.astro         # <html lang dir> + head + font + theme (per-locale)
│   ├── components/
│   │   ├── ui/                # shadcn/ui primitives (button, card, etc. — from template)
│   │   ├── blocks/            # adapted from template's blocks/
│   │   │   ├── Hero.tsx       # m3llm hero: avatar + motto + fake input + 2 CTAs
│   │   │   ├── ValueProps.tsx # dark inversion 3-pillar strip
│   │   │   ├── Capabilities.tsx # 8-tool icon grid (adapted from features.tsx)
│   │   │   ├── Personas.tsx   # 4 persona cards (adapted from testimonials.tsx)
│   │   │   ├── PromptGrid.tsx # 14 prompt suggestion cards (new, no template equivalent)
│   │   │   └── Footer.tsx     # 4-column footer directory (adapted from footer.tsx)
│   │   ├── CookieBanner.tsx   # cookie consent banner
│   │   └── LanguagePicker.astro # FR/ع switcher (links between /welcome and /ar/welcome)
│   ├── pages/
│   │   ├── index.astro        # <meta http-equiv refresh> → /welcome (static redirect)
│   │   ├── welcome.astro      # FR landing page (all 6 sections)
│   │   └── ar/
│   │       └── welcome.astro  # AR landing page (all 6 sections, RTL)
│   └── styles/
│       └── global.css         # Tailwind 4 + brand palette OKLCH overrides
```

The `landing/dist/` directory (build output) is volume-mounted read-only into the Caddy container at `/srv/landing`. Caddy `file_server` serves the built HTML + hashed assets. The `landing/` source directory is committed to the repo; `landing/dist/` and `landing/node_modules/` are gitignored.

### 2.3 Deploy changes required

1. **New Astro project** — `landing/` directory with the mainline-astro-template, customized for m3llm. Build step: `cd landing && npm install && npm run build` → produces `landing/dist/`.
2. **Caddyfile** (`caddy/Caddyfile`) — add matchers before the existing `reverse_proxy` catch-all in the `m3llm.cafe` block:
   - `@static path /welcome /welcome/* /ar/welcome /ar/welcome/* /_astro /_astro/*` → `handle @static` with `file_server` (no prefix stripping — Astro builds with real paths)
   - `@root_not_welcomed` → `redir /welcome 302` (redirects `/` to `/welcome` when no `m3llm_welcome` cookie)
   - The existing reverse_proxy stays as the final `handle` block.
3. **docker-compose.yml** — add a volume mount for `./landing/dist:/srv/landing:ro` to the `caddy` service.
4. **CI/CD** — the deploy workflow must run `cd landing && npm install && npm run build` before `docker compose up` so that `landing/dist/` exists for the volume mount. Add a build step to `.github/workflows/deploy.yml`.
5. **No `.env` change** — `WEBUI_URL` stays `https://m3llm.cafe` (unchanged). OAuth callbacks, share-link base, CORS origins all stay the same.
6. **No Docker rebuild** — the redirect is handled by Caddy at the edge. The welcome page sets the `m3llm_welcome` cookie on load via a small inline script or React effect.

---

## 3. Page Layout — 6 sections

The page is a single vertical scroll. All sections are centered with a max-width container (~960px desktop, full-width mobile with 1rem padding).

### Section 1 — Hero card

Centered, top of page. Contains:

- **m3llm avatar** — the `m3llm-coffee.svg` (or `m3llm-coffee-animated.gif` for a lively feel), ~96px, circular.
- **Motto headline** — large, bold, the brand motto (see §4 Copy).
- **Fake chat input** — a styled `contenteditable`-look div (or real `<input>`) with the placeholder text. **Non-functional for sending** — typing + Enter (or clicking) redirects to `https://m3llm.cafe/auth?tab=signup`. Visually mimics the real `#chat-input`: cream surface, rounded corners, Deep Mocha send button icon on the right.
- **2 CTAs** below the input:
  - **Primary** "إشترك الآن" / "Créer un compte" → `https://m3llm.cafe/auth?tab=signup` (Deep Mocha bg, Floral White text in light mode; Pale Oak bg, Dark Coffee text in dark mode).
  - **Secondary** "تسجيل الدخول" / "Se connecter" → `https://m3llm.cafe/auth?tab=login` (outline/ghost button, neutral gray border).

### Section 2 — Value proposition strip (dark inversion block)

A full-width Deep Mocha `#4a3a30` background block with Floral White text — the one dark inversion on an otherwise cream page (thaura.ai pattern). Contains 3 pills side-by-side (stack vertically on mobile). Each pill: inline SVG icon (Floral White stroke) + title + 1-line description.

| Pillar | Icon (inline SVG) | Title | Description |
|---|---|---|---|
| 1 | shield / globe | "Pas d'OpenAI / GAMAM" / "ما عندناش OpenAI / GAMAM" | "Non aligné à la politique étrangère américaine" / "ما متأثرينش بالسياسة الأمريكية" |
| 2 | server / map-pin | "Hébergé en Tunisie" / "مخدّم في تونس" | "Conçu par des Tunisiens" / "يصنعو تونسيين" |
| 3 | wrench / book | "Outils & Savoir" / "أدوات و معرفة" | "De vrais outils pour vos vrais besoins" / "أدوات حقيقية لحاجاتك الحقيقية" |

**Dark mode:** the inversion block flips to Floral White `#fff8ed` bg + Dark Coffee `#3d2b20` text (inverted again), so it stays visually distinct from the dark page background.

### Section 3 — Capabilities icon grid (NEW, from Taki #3 + Artify enrichments)

A grid of 6-8 tool capability cards. Each card: emoji/icon + tool name (AR + FR) + 1-line tagline. Clicking any card → signup.

**8 tools** (derived from the prompt-suggestions catalog + tool catalog):

| Emoji | AR title | FR title | Tagline (FR) |
|---|---|---|---|
| 🔬 | بحث علمي | Sciences | Recherche d'articles + PDF |
| 🌱 | بستنة | Jardinage | Conseils adaptés à la Tunisie |
| 📝 | سيرة ذاتية | Emploi | CV + lettre de motivation en PDF |
| 📰 | أخبار | Actualités | Tunisie puis international |
| 🃏 | بطاقات تعليمية | Flashcards | Révisions interactives |
| 📊 | رسوم بيانية | Visuels | Tableaux, graphiques, schémas |
| 🕌 | أوقات الصلاة | Islam | Horaires, Coran, Hadith |
| 🌦️ | الطقس | Météo | Prévisions + conditions de baignade |

**Artify enrichments applied:**
- **Metadata spans before title** (Artify §G): each card shows small metadata above the title — e.g. "مجاني" (free) + "بالعربية التونسية" (in Tunisian Arabic). These are small gray spans, comma-separated with spaces (Artify §N: ` , ` separator).
- **Standardized card component** (Artify §D): all 8 cards use the exact same DOM structure + CSS class, only the emoji/text differ. This makes the grid visually rhythmic.

**Layout:** 4 columns desktop, 2 columns tablet, 2 columns mobile. Cards have a subtle hover lift (translateY -2px + shadow).

### Section 4 — Persona cards (NEW, from Taki #4 + Artify enrichments)

Section heading: "من يمكنه الاستفادة؟" / "À qui ça sert ?"

4 persona cards in a row (2x2 grid on mobile). Each card: persona emoji + persona name + 2-sentence concrete example of what m3llm does for them.

| Persona | Emoji | AR name | FR name | Example (FR) |
|---|---|---|---|---|
| Student | 🎒 | الطالب | L'élève | "Prépare ton Bac avec devoirs, fiches et flashcards tunisiens." |
| Teacher | 👩‍🏫 | الأستاذ | L'enseignant | "Génère devoirs et fiches de révision alignés au programme officiel." |
| Professional | 💼 | المهني | Le professionnel | "CV et lettre de motivation en PDF, recherche d'offres sur les sites tunisiens." |
| Parent | 🧑‍👧 | الولي | Le parent | "Aide tes enfants dans leurs devoirs et suis leur progression." |

**Artify enrichments applied:**
- **Themed by community outcome, not feature** (Artify §B): the section is organized around *who benefits*, not *what the tool does*. This is a different angle from Section 3 (which is tool-centric).
- **2-sentence concrete example output** (Artify §S): each card describes a real outcome, not a vague capability. The example is a mini-synopsis of the m3llm experience for that persona.

Clicking a persona card → signup.

### Section 5 — Prompt suggestion grid (14 cards)

All 14 prompt suggestions from `config/prompt-suggestions.json`, rendered in the real 2-column grid layout (matching the OWUI home `.waterfall` grid). Each card shows:
- **FR title** (with emoji) — e.g. "♟️ Echecs"
- **FR content teaser** — first ~80 chars of the `content` field, truncated with `…`
- **Card hint** — "Inscrivez-vous pour essayer" / "إشترك باش تجرب" (small, gray, always visible on mobile, hover-visible on desktop)

**Non-interactive** — clicking any card → `https://m3llm.cafe/auth?tab=signup`. The cards are visually identical to the real OWUI suggestion cards (same border, same hover, same 2-col grid) to maximize the "mimics the chat app" feel.

**The 14 cards** (title + teaser, FR):

1. ♟️ Echecs — "Propose-moi un puzzle d'échecs. Au choix : (1) un puzzle aléatoire..."
2. 🌱 Jardinage — "Donne-moi des conseils de jardinage précis pour [type de culture]..."
3. 🎓 Sciences — "Recherche les articles scientifiques les plus récents sur [sujet]..."
4. 📿 Islam — "Donne-moi les horaires de prières exacts pour aujourd'hui..."
5. ⚽ Football — "Donne-moi les dernières nouvelles du football tunisien..."
6. 📰 Actualités — "Donne-moi les actualités principales par catégorie..."
7. 🫀 Santé — "Propose-moi un conseil ou un remède préventif simple et naturel..."
8. 🌚 Raconte-moi une histoire — "Raconte-moi une histoire pour enfant tunisien."
9. 🍽️ Cuisine — "Je veux cuisiner tunisien. Pose-moi les bonnes questions..."
10. 🛍️ Bonnes Affaires — "Trouve-moi une bonne affaire de [catégorie] près de ma localisation..."
11. 💻 Code — "Aide-moi à développer une application web ou mobile..."
12. 👔 Emploi — "Je cherche un emploi : dis-moi quel poste, quelle ville..."
13. 📚 Études — "Aide-moi à organiser mes études tunisiennes. Je suis en [classe]..."
14. 🏤 Administration — "Je veux réussir une démarche administrative tunisienne..."

### Section 6 — Footer = utility-tool directory (NEW, from Taki #5 + Artify enrichments)

A 4-column footer (stacks to 1 column on mobile):

| Column | Heading | Content |
|---|---|---|
| 1 | "m3llm" (logo small) | Brand tagline: "في خدمة المستخدم، فقط" + "© 2026 m3llm" |
| 2 | "أدوات" / "Outils" | Links to tool anchors on the page (Sciences, Jardinage, Emploi, Actualités, Flashcards, Visuels, Islam, Météo) — these scroll to Section 3 cards, not external pages |
| 3 | "الشركة" / "Société" | Standard footer links (Artify §EE): "معلومات عنا" / "À propos", "الأسئلة الشائعة" / "FAQ", "إتصل بنا" / "Contact", "شروط الاستعمال" / "Conditions", "سياسة الخصوصية" / "Confidentialité" |
| 4 | "تابعونا" / "Suivez-nous" (Artify §FF) | Social icons (inline SVG) + language switcher (Artify §V: full FR/ع toggle in footer, quick toggle also in a top-right fixed button) |

**Artify enrichments applied:**
- **3-column + 4th social/language column** (Artify §DD).
- **Standard footer labels** (Artify §EE).
- **"تابعونا" header before social icons** (Artify §FF).
- **Language switcher in footer** (Artify §V) — in addition to the top-right quick toggle.

**Cookie consent banner** (Artify §GG): a slim bottom-fixed banner on first visit — "نستعمل ملفات تعريف الارتباط لتحسين تجربتك. هل توافق؟" / "Nous utilisons des cookies pour améliorer votre expérience. Acceptez-vous ?" with "موافق" / "Accepter" button. Stored in localStorage; never shown again after acceptance. (Minimal implementation — no actual tracking, just the banner for polish.)

---

## 4. Copy (bilingual: FR + Tunisian Arabic دارجة)

### 4.1 Language toggle

- **Top-right fixed button**: shows "ع" when in FR mode (click → switch to Arabic), shows "FR" when in Arabic mode (click → switch to FR).
- **Default language**: detected from `navigator.language` — if it starts with `ar`, default to Arabic; otherwise FR. Stored in `localStorage` key `m3llm_lang`.
- **Arabic mode**: full RTL (`dir="rtl"` on `<html>`), Harmattan font for Arabic text. FR mode: LTR, default sans-serif.

### 4.2 Copy table (all user-facing strings)

| Element | FR | Tunisian Arabic (ع) |
|---|---|---|
| `<title>` tag | "m3llm — votre assistant tunisien" | "m3llm — مساعدك التونسي" |
| Motto (hero headline) | "Au service de l'utilisateur, uniquement" | "في خدمة المستخدم، فقط" |
| Input placeholder | "Vas-y, je peux t'aider ?" | "تفضّل، نجم نعاونك؟" |
| CTA primary | "Créer un compte" | "إشترك الآن" |
| CTA secondary | "Se connecter" | "تسجيل الدخول" |
| Pillar 1 title | "Pas d'OpenAI / GAMAM" | "ما عندناش OpenAI / GAMAM" |
| Pillar 1 desc | "Non aligné à la politique étrangère américaine" | "ما متأثرينش بالسياسة الأمريكية" |
| Pillar 2 title | "Hébergé en Tunisie" | "مخدّم في تونس" |
| Pillar 2 desc | "Conçu par des Tunisiens" | "يصنعو تونسيين" |
| Pillar 3 title | "Outils & Savoir" | "أدوات و معرفة" |
| Pillar 3 desc | "De vrais outils pour vos vrais besoins" | "أدوات حقيقية لحاجاتك الحقيقية" |
| Section 3 heading | "Capacités" | "قدرات m3llm" |
| Section 3 metadata (free) | "Gratuit" | "مجاني" |
| Section 3 metadata (dialect) | "En arabe tunisien" | "بالعربية التونسية" |
| Section 4 heading | "À qui ça sert ?" | "من يمكنه الاستفادة؟" |
| Persona: Student | "L'élève" | "الطالب" |
| Persona: Teacher | "L'enseignant" | "الأستاذ" |
| Persona: Professional | "Le professionnel" | "المهني" |
| Persona: Parent | "Le parent" | "الولي" |
| Persona examples (FR) | (see §3 Section 4 table) | (Tunisian Arabic equivalents below) |

**Persona examples — Tunisian Arabic (ع):**

| Persona | AR example |
|---|---|
| Student (الطالب) | "جهّز الباكالوريا بفروض و بطاقات تعليمية تونسية." |
| Teacher (الأستاذ) | "أنتج فروض و بطاقات مراجعة على قدر البرنامج الرسمي." |
| Professional (المهني) | "CV و خطاب الترشّح في PDF، و قلة على عروض الشغل التونسية." |
| Parent (الولي) | "اعاون ولدك في الفروض و تابع تطوّرو." |
| Section 5 heading | "Essayez maintenant" | "جرّب الآن" |
| Card hint | "Inscrivez-vous pour essayer" | "إشترك باش تجرب" |
| Footer col 2 heading | "Outils" | "أدوات" |
| Footer col 3 heading | "Société" | "الشركة" |
| Footer col 4 heading | "Suivez-nous" | "تابعونا" |
| Footer: About | "À propos" | "معلومات عنا" |
| Footer: FAQ | "FAQ" | "الأسئلة الشائعة" |
| Footer: Contact | "Contact" | "إتصل بنا" |
| Footer: Terms | "Conditions" | "شروط الاستعمال" |
| Footer: Privacy | "Confidentialité" | "سياسة الخصوصية" |
| Footer copyright | "© 2026 m3llm" | "© 2026 m3llm" |
| Cookie banner | "Nous utilisons des cookies pour améliorer votre expérience. Acceptez-vous ?" | "نستعمل ملفات تعريف الارتباط لتحسين تجربتك. هل توافق؟" |
| Cookie accept | "Accepter" | "موافق" |
| Lang switcher (button label) | "ع" (to switch to AR) / "FR" (to switch to FR) | same |

### 4.3 Tone guidelines

- **Tunisian Arabic (دارجة):** written with Latin script mixed where natural (e.g. "OpenAI / GAMAM" stays Latin; "ما عندناش" is Arabic script). Inspired by Taki Academy's register: polished but accessible, encouraging, achievement-oriented. CTAs use MSA-with-Maghrebi-orthography forms ("إشترك الآن", "تسجيل الدخول") as both Taki and Artify do.
- **French:** direct, warm, second-person ("tu"). Not corporate.
- **No companion/greeting subtext** under the motto — the motto stands alone.

---

## 5. Visual Design

### 5.1 Brand palette (from AGENTS.md Brand Identity)

| Name | Hex | Usage on landing page |
|---|---|---|
| Floral White | `#fff8ed` | Page background (light mode), primary button text |
| Linen | `#f5efe6` | Card surfaces (light mode) |
| Soft Linen | `#ebe4da` | Alt card surfaces / hover (light mode) |
| Pale Oak | `#d4c4b4` | Primary button bg (dark mode) |
| Deep Mocha | `#4a3a30` | Primary button bg (light mode), dark accents, text on cream |
| Dark Coffee | `#3d2b20` | Darkest brand tone, text on cream (headers) |

**Light mode (default):** cream background (`#fff8ed`), cards in Linen (`#f5efe6`), text in Dark Coffee (`#3d2b20`), primary buttons Deep Mocha bg + Floral White text.

**Dark mode:** dark background (`#171717` to match OWUI dark), cards in a dark surface (`#262626`), text in Floral White, primary buttons Pale Oak bg + Dark Coffee text. **Never** use Deep Mocha/Dark Coffee as button bg in dark mode (low contrast).

**Dark mode detection:** `prefers-color-scheme: dark` media query. v1 uses system preference only — no manual toggle, no `localStorage` for theme. (A manual toggle is v2.)

**Design references (validated):**
- **claude.com** uses the same philosophy: cream `#FAF8F5` + one clay/coral accent, zero gradients, zero purple. Our Floral White + Deep Mocha is the same monochromatic-warm-neutral + one-brand-accent approach.
- **thaura.ai** uses cream `#fefcf8` + near-black `#262624` with dark `bg-primary` inversion blocks to create visual rhythm instead of gradients/shadows. **Adopted for v1:** the value-proposition strip (Section 2) uses a Deep Mocha `#4a3a30` background block with Floral White text — one dark inversion in an otherwise cream page, creating the same rhythm thaura.ai achieves.

### 5.2 Typography

- **FR / Latin text:** Inter (loaded via Astro Fonts API, self-hosted) or system font stack fallback. The template ships DM Sans — we can keep it or swap to Inter.
- **Arabic text:** Harmattan font, self-hosted via Astro Fonts API (downloaded at build time, served from `/_astro/`). Only loaded on Arabic pages (`dir="rtl"`). Fallback: `system-ui, sans-serif`.
- **Motto headline:** Harmattan (same font as Arabic text) at **regular weight** (not bold), tight letter-spacing (`-0.02em`), large (`clamp(1.75rem, 5vw, 3rem)`). Harmattan is a humanist sans with editorial weight — works for both FR and AR, gives the motto a distinctive "considered" not "shouting" look (inspired by claude.com's regular-weight headline approach), and avoids loading a second font family.
- **Headlines (section headings):** system sans, bold, `clamp(1.25rem, 3vw, 1.75rem)`.
- **Body:** `1rem` base, `1.5` line-height.
- **`text-wrap: balance`** on all headlines (motto + section headings) — premium even line breaks, trivial CSS addition (from thaura.ai).

### 5.3 Spacing & layout

- **Max-width container:** `960px` desktop, full-width with `1rem` padding mobile.
- **Section vertical spacing:** `3rem` between sections (desktop), `2rem` mobile.
- **Card grid gaps:** `1rem` (desktop), `0.75rem` (mobile).
- **Border radius:** `0.75rem` for cards, `0.5rem` for buttons, `1.5rem` for the hero input (pill-shaped, matching OWUI).

### 5.4 Motion

- **Hover lift** on capability + persona cards: `transform: translateY(-2px)`, `box-shadow` increase, `transition: 0.15s ease`.
- **Input focus**: border color shifts to Deep Mocha (light) / Pale Oak (dark).
- **Soft fade-and-rise entrance** (from claude.com): sections fade in + translate up `8px` as they enter the viewport (`opacity: 0 → 1`, `translateY(8px) → 0`), `transition: 0.7s ease`, staggered by `0.1s` per section. Uses `IntersectionObserver` (once-only, no re-trigger on scroll-up). Restrained and premium — no Lottie, no 3D, no WebGL.
- **No autoplay video, no scroll-triggered animations beyond the fade-and-rise** for v1 — keep it fast and static. (Artify's looping demo video, Taki's animated stats counter are v2 ideas.)

---

## 6. Technical Implementation

### 6.1 Astro config (`astro.config.mjs`)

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
    routing: { prefixDefaultLocale: false, redirectToDefaultLocale: false, fallbackType: 'rewrite' },
  },
  integrations: [react(), mdx()],
  vite: { plugins: [tailwindcss()] },
});
```

`prefixDefaultLocale: false` → FR at `/welcome`, AR at `/ar/welcome`. No `/fr/` URL. `redirectToDefaultLocale: false` + `fallbackType: 'rewrite'` for pure static hosting (no SSR redirect files).

### 6.2 i18n infrastructure

**`src/i18n/ui.ts`** — language config:
```ts
export const languages = { fr: 'Français', ar: 'العربية' } as const;
export const defaultLang = 'fr';
export const rtlLocales = ['ar', 'he', 'fa', 'ur'] as const;
export const isRtl = (lang: string) => rtlLocales.includes(lang);
```

**`src/i18n/utils.ts`** — URL helpers:
```ts
import { languages, defaultLang } from './ui';

export function getLangFromUrl(url: URL): string {
  const [, lang] = url.pathname.split('/');
  if (lang in languages) return lang;
  return defaultLang;
}

export function useTranslations(lang: string) {
  return function t(key: string): string {
    return content[lang]?.[key] ?? content[defaultLang][key] ?? key;
  };
}

export function translatePath(path: string, lang: string): string {
  return lang === defaultLang ? path : `/${lang}${path}`;
}
```

**`src/i18n/content.ts`** — all bilingual strings (FR + AR) for every section: motto, input placeholder, CTAs, pillar titles/descriptions, capability card titles/taglines, persona names/examples, prompt card titles/teasers/hints, footer headings/links, cookie banner text. This is the single source of truth for all copy — the `.astro` pages and `.tsx` blocks read from here via `useTranslations(lang)`.

### 6.3 Layout (`src/layouts/Base.astro`)

```astro
---
import { getLangFromUrl } from '../i18n/utils';
import { isRtl } from '../i18n/ui';

const lang = getLangFromUrl(Astro.url);
const dir = isRtl(lang) ? 'rtl' : 'ltr';
const title = lang === 'ar' ? 'm3llm — مساعدك التونسي' : 'm3llm — votre assistant tunisien';
---
<!DOCTYPE html>
<html lang={lang} dir={dir}>
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>{title}</title>
  <!-- Harmattan font: self-hosted via Astro Fonts API, only loaded on Arabic pages -->
  {dir === 'rtl' && <link rel="stylesheet" href="/_astro/harmattan.css" />}
</head>
<body>
  <slot />
</body>
</html>
```

### 6.4 Blocks (React `.tsx` components)

All blocks are React components hydrated via `client:load` or `client:only="react"` in the `.astro` pages. They receive the current `lang` as a prop and read content from `useTranslations(lang)`.

**Adapted from template:**
- `Hero.tsx` — adapted from template's `hero.tsx`. m3llm avatar + motto headline + fake chat input (redirects to `/auth?tab=signup` on Enter/click) + 2 CTA buttons (primary → signup, secondary → login).
- `Capabilities.tsx` — adapted from template's `features.tsx`. 8-tool icon grid with metadata spans (Artify §G). Each card clickable → signup.
- `Personas.tsx` — adapted from template's `testimonials.tsx`. 4 persona cards with 2-sentence concrete examples.
- `Footer.tsx` — adapted from template's `footer.tsx`. 4-column directory (brand, tools, company, social+language).

**New (no template equivalent):**
- `ValueProps.tsx` — dark inversion 3-pillar strip (Deep Mocha bg, Floral White text).
- `PromptGrid.tsx` — 14 prompt suggestion cards in 2-column grid. Content from `config/prompt-suggestions.json` (hardcoded in `content.ts`, not fetched at runtime).
- `CookieBanner.tsx` — slim bottom-fixed cookie consent banner.

### 6.5 Theme (`src/styles/global.css`)

Override the template's OKLCH CSS custom properties with the m3llm mocha/cream palette:

```css
:root {
  --background: oklch(0.97 0.01 80);      /* Floral White #fff8ed */
  --foreground: oklch(0.25 0.02 50);      /* Dark Coffee #3d2b20 */
  --primary: oklch(0.35 0.03 50);         /* Deep Mocha #4a3a30 */
  --primary-foreground: oklch(0.97 0.01 80); /* Floral White */
  --card: oklch(0.95 0.01 80);            /* Linen #f5efe6 */
  --muted: oklch(0.92 0.01 80);           /* Soft Linen #ebe4da */
  --border: oklch(0.85 0.02 70);          /* Pale Oak #d4c4b4 */
  --radius: 0.75rem;
}

.dark {
  --background: oklch(0.15 0.01 50);      /* #171717 */
  --foreground: oklch(0.97 0.01 80);      /* Floral White */
  --primary: oklch(0.75 0.03 70);         /* Pale Oak #d4c4b4 */
  --primary-foreground: oklch(0.25 0.02 50); /* Dark Coffee */
  --card: oklch(0.22 0.01 50);            /* #262626 */
  --muted: oklch(0.25 0.01 50);
  --border: oklch(0.30 0.01 50);
}
```

Dark mode via `prefers-color-scheme: dark` (Tailwind `dark:` variant). v1 uses system preference only — no manual toggle.

### 6.6 Welcome cookie

A small inline script in `Base.astro` (or a React `useEffect` in the first hydrated block) sets the welcome cookie on page load:
```js
document.cookie = 'm3llm_welcome=1; max-age=31536000; path=/; SameSite=Lax';
```
This tells Caddy the user has seen the welcome page, so subsequent visits to `/` go straight to the app.

### 6.7 Static assets

- `favicon.ico`, `favicon.png`, `favicon.svg` → copied from `openweb-ui/static/static/` into `landing/public/`
- `m3llm-coffee.svg` (hero avatar) → copied into `landing/public/`
- Harmattan font → self-hosted via Astro Fonts API (downloaded at build time, served from `/_astro/`)

### 6.8 Build & deploy

```bash
cd landing && npm install && npm run build
# produces landing/dist/ with:
#   welcome/index.html       (FR)
#   ar/welcome/index.html    (AR)
#   _astro/*.css *.js        (hashed assets)
#   favicon.* m3llm-coffee.svg (copied from public/)
```

Caddy serves `landing/dist/` at `/srv/landing`. The deploy workflow must run the build before `docker compose up`.

---

## 7. Out of scope (v1)

- **No backend** — the page is pure static. No form submission, no server-side rendering, no analytics (v2).
- **No actual chat** — the input is decorative. No WebSocket, no API call.
- **No autoplay video** (Artify-style hero video) — v2 idea.
- **No animated stats counter** (Taki-style "m3llm بالأرقام") — v2 idea.
- **No testimonials** — v2 idea (requires real user quotes).
- **No FAQ section** — footer links are placeholders for v2.
- **No theme toggle button** — only system preference detection for v1. A manual toggle is v2.

---

## 8. Testing

### 8.1 Manual browser test (post-deploy)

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
15. **Root redirect (after welcome):** after visiting `/welcome` (cookie set), navigate to `https://m3llm.cafe/` → no redirect, OWUI loads (auth page for unauthenticated, as today).
16. **Root redirect (cookie cleared):** clear the `m3llm_welcome` cookie, navigate to `/` → 302 redirects to `/welcome` again.
17. `https://m3llm.cafe/_astro/*.css` → serves Astro hashed assets (200, correct content-type).
18. `https://m3llm.cafe/api/v1/*` → still proxies to OpenWebUI (not intercepted by the static handler).

### 8.2 Automated checks

- `npm run build` succeeds with no errors.
- HTML validates (W3C validator).
- Lighthouse: Performance ≥ 90, Accessibility ≥ 90.
- All redirect targets return 200 (not 404).
- Both `/welcome` and `/ar/welcome` have correct `<html lang>` and `dir` attributes.

---

## 9. Risks & mitigations

| Risk | Mitigation |
|---|---|
| Caddy static handler intercepts OWUI routes | The `@static` matcher is scoped to `/welcome /welcome/*` only. All other paths (including `/api/*`, `/auth`, `/s/*`) fall through to the reverse_proxy. Test that `m3llm.cafe/api/v1/*` still proxies correctly after deploy. |
| OWUI's SvelteKit router catches `/welcome` client-side | OWUI is a SPA — if a user navigates to `/welcome` from within the app (e.g. via a link), the SvelteKit router might try to handle it. But since Caddy serves the static file before the proxy, the browser never reaches OWUI for `/welcome`. A hard navigation or refresh always hits Caddy first. No issue. |
| Root redirect loops | The `@root_not_welcomed` matcher checks for the `m3llm_welcome` cookie. The welcome page sets it on load, so the redirect fires only once per browser (until cookie expiry or manual clear). No loop. |
| Cookie blocked by browser privacy settings | If the user blocks all cookies, the `m3llm_welcome` cookie can't be set, and every visit to `/` redirects to `/welcome`. This is acceptable — the user can still click a CTA to reach `/auth`. The cookie is a convenience, not a requirement. |
| SEO — `/welcome` is not the root | The landing page is at `/welcome`, not `/`. Root (`m3llm.cafe`) serves the OWUI app (which redirects to `/auth` for unauthenticated users). For SEO, we can add a `<meta name="robots" content="index, follow">` on the welcome page and submit `/welcome` to search consoles. The root redirect is a `302` (temporary), so search engines index `/welcome` directly. |
| Cookie banner blocks view on mobile | Slim banner (max 3rem height), bottom-fixed, dismissable. Does not block scroll. |

---

## 10. File inventory (what gets created/modified)

### New files (Astro project)
- `landing/` — full Astro project (cloned from mainline-astro-template, customized)
  - `astro.config.mjs`, `package.json`, `tsconfig.json`, `components.json`
  - `src/i18n/ui.ts`, `src/i18n/utils.ts`, `src/i18n/content.ts`
  - `src/layouts/Base.astro`
  - `src/components/blocks/Hero.tsx`, `ValueProps.tsx`, `Capabilities.tsx`, `Personas.tsx`, `PromptGrid.tsx`, `Footer.tsx`
  - `src/components/CookieBanner.tsx`, `src/components/LanguagePicker.astro`
  - `src/pages/index.astro`, `src/pages/welcome.astro`, `src/pages/ar/welcome.astro`
  - `src/styles/global.css`
  - `public/favicon.ico`, `public/favicon.png`, `public/favicon.svg`, `public/m3llm-coffee.svg` (copied from `openweb-ui/static/static/`)
- `landing/.gitignore` — ignores `node_modules/`, `dist/`, `.astro/`

### Modified files
- `caddy/Caddyfile` — add `@static path /welcome /welcome/* /ar/welcome /ar/welcome/* /_astro /_astro/*` matcher + `handle @static` block (file_server) AND `@root_not_welcomed` cookie-based redirect (`redir /welcome 302`) before the existing reverse_proxy in the `m3llm.cafe` block
- `docker-compose.yml` — add `./landing/dist:/srv/landing:ro` volume mount to `caddy` service
- `.github/workflows/deploy.yml` — add a build step (`cd landing && npm install && npm run build`) before `docker compose up`

### Scrapped (vanilla files from earlier attempt)
- `landing/index.html`, `landing/assets/app.css`, `landing/assets/app.js`, `landing/assets/favicon.*`, `landing/assets/m3llm-coffee.svg` — `git rm`'d and replaced by the Astro project

### Untouched
- `.env` — `WEBUI_URL` stays `https://m3llm.cafe` (no change)
- `.env.example` — no change
- `openweb-ui/` — no changes to the OpenWebUI fork or overrides (no Docker rebuild needed)
- `scripts/build_openwebui.sh` — no rebuild needed
- `scripts/sync_plugins.py` — no changes
- `plugins/` — no changes
- `config/prompt-suggestions.json` — read-only reference for the 14 cards (content hardcoded in `src/i18n/content.ts`, not fetched at runtime)