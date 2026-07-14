# m3llm Public Welcome / Landing Page

**Date:** 2026-07-15
**Status:** Design (pending user review)
**Author:** Orchestrator (brainstorming with user)

---

## 1. Goal

A public, unauthenticated landing page at `www.m3llm.cafe` that mimics the look and feel of the m3llm chat app — avatar, greeting, chat input, prompt suggestion cards — but redirects every interactive attempt (clicking a suggestion, typing in the input, pressing a CTA) to the signup or login page on `app.m3llm.cafe`. The page is a marketing surface that showcases m3llm's value proposition and tool catalog without requiring an account.

The existing OpenWebUI app moves to `app.m3llm.cafe`; the apex `m3llm.cafe` redirects to `www.m3llm.cafe`; existing share links (`m3llm.cafe/s/*`) redirect to `app.m3llm.cafe/s/*`.

---

## 2. Architecture

### 2.1 Subdomain routing

| Subdomain | Serves | How |
|---|---|---|
| `www.m3llm.cafe` | Static landing page (HTML + CSS + JS, no backend) | Caddy `file_server` from a volume-mounted directory |
| `app.m3llm.cafe` | OpenWebUI app (as today) | Caddy `reverse_proxy open-webui:8080` |
| `m3llm.cafe` (apex) | 301 redirect to `https://www.m3llm.cafe` | Caddy `redir` |
| `m3llm.cafe/s/*` (share links) | 301 redirect to `https://app.m3llm.cafe/s/*` | Caddy `redir` (preserves existing shared chats) |

**Why this approach:** No Docker rebuild, no OpenWebUI fork patches, no cookie-domain tricks, no redirect loops. Caddy auto-provisions TLS for both new subdomains (`www`, `app`) via ZeroSSL. The landing page is pure static files — fastest to deploy, easiest to iterate, zero backend dependency.

### 2.2 Static assets location in the repo

```
landing/
├── index.html          # the single page (all 6 sections)
├── assets/
│   ├── app.css         # page-specific CSS (brand palette, layout, responsive)
│   └── app.js          # i18n toggle, input/CTA redirect logic, lang detection
```

The `landing/` directory is volume-mounted read-only into the Caddy container at `/srv/landing` (or similar). Caddy `file_server` serves `index.html` at `/` and `assets/*` at `/assets/*`.

### 2.3 Deploy changes required

1. **New static files** — `landing/index.html` + `landing/assets/` added to the repo.
2. **Caddyfile** (`caddy/Caddyfile`) — restructured:
   - Add `www.m3llm.cafe` block → `file_server` from the mounted `landing/` dir.
   - Change the existing `m3llm.cafe` block from `reverse_proxy` to `redir https://www.m3llm.cafe{uri}` (apex → www).
   - Add `app.m3llm.cafe` block → `reverse_proxy open-webui:8080` (the current OWUI config, moved to the app subdomain).
   - Add a `m3llm.cafe/s/*` redirect rule → `redir https://app.m3llm.cafe{s/uri}` (preserve share links).
3. **docker-compose.yml** — add a volume mount for `./landing:/srv/landing:ro` to the `caddy` service.
4. **.env** — change `WEBUI_URL` from `https://m3llm.cafe` to `https://app.m3llm.cafe` (affects OAuth callbacks, share-link base URL, CORS origins).

---

## 3. Page Layout — 6 sections

The page is a single vertical scroll. All sections are centered with a max-width container (~960px desktop, full-width mobile with 1rem padding).

### Section 1 — Hero card

Centered, top of page. Contains:

- **m3llm avatar** — the `m3llm-coffee.svg` (or `m3llm-coffee-animated.gif` for a lively feel), ~96px, circular.
- **Motto headline** — large, bold, the brand motto (see §4 Copy).
- **Fake chat input** — a styled `contenteditable`-look div (or real `<input>`) with the placeholder text. **Non-functional for sending** — typing + Enter (or clicking) redirects to `https://app.m3llm.cafe/auth?tab=signup`. Visually mimics the real `#chat-input`: cream surface, rounded corners, Deep Mocha send button icon on the right.
- **2 CTAs** below the input:
  - **Primary** "إشترك الآن" / "Créer un compte" → `https://app.m3llm.cafe/auth?tab=signup` (Deep Mocha bg, Floral White text in light mode; Pale Oak bg, Dark Coffee text in dark mode).
  - **Secondary** "تسجيل الدخول" / "Se connecter" → `https://app.m3llm.cafe/auth?tab=login` (outline/ghost button, neutral gray border).

### Section 2 — Value proposition strip

3 pills side-by-side (stack vertically on mobile). Each pill: inline SVG icon + title + 1-line description.

| Pillar | Icon (inline SVG) | Title | Description |
|---|---|---|---|
| 1 | shield / globe | "Pas d'OpenAI / GAMAM" / "ما عندناش OpenAI / GAMAM" | "Non aligné à la politique étrangère américaine" / "ما متأثرينش بالسياسة الأمريكية" |
| 2 | server / map-pin | "Hébergé en Tunisie" / "مخدّم في تونس" | "Conçu par des Tunisiens" / "يصنعو تونسيين" |
| 3 | wrench / book | "Outils & Savoir" / "أدوات و معرفة" | "De vrais outils pour vos vrais besoins" / "أدوات حقيقية لحاجاتك الحقيقية" |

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

**Non-interactive** — clicking any card → `https://app.m3llm.cafe/auth?tab=signup`. The cards are visually identical to the real OWUI suggestion cards (same border, same hover, same 2-col grid) to maximize the "mimics the chat app" feel.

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

### 5.2 Typography

- **FR / Latin text:** system font stack (`-apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif`) — fast, no web font load.
- **Arabic text:** Harmattan font (already used in OWUI via `@font-face` in `app.css`). For the landing page, load Harmattan from Google Fonts CDN (`https://fonts.googleapis.com/css2?family=Harmattan:wght@400;700&display=swap`) to avoid bundling font files. Fallback: `system-ui, sans-serif`.
- **Headlines:** bold, large (`clamp(1.5rem, 5vw, 2.5rem)` for the motto).
- **Body:** `1rem` base, `1.5` line-height.

### 5.3 Spacing & layout

- **Max-width container:** `960px` desktop, full-width with `1rem` padding mobile.
- **Section vertical spacing:** `3rem` between sections (desktop), `2rem` mobile.
- **Card grid gaps:** `1rem` (desktop), `0.75rem` (mobile).
- **Border radius:** `0.75rem` for cards, `0.5rem` for buttons, `1.5rem` for the hero input (pill-shaped, matching OWUI).

### 5.4 Motion

- **Hover lift** on capability + persona cards: `transform: translateY(-2px)`, `box-shadow` increase, `transition: 0.15s ease`.
- **Input focus**: border color shifts to Deep Mocha (light) / Pale Oak (dark).
- **No autoplay video, no scroll animations** for v1 — keep it fast and static. (Artify's looping demo video is a v2 idea.)

---

## 6. Technical Implementation

### 6.1 `landing/index.html`

Single HTML file. All text nodes have both FR and AR variants in `data-fr` / `data-ar` attributes (or in a JS dictionary). The `app.js` script swaps text content based on the active language and toggles `dir` + `lang` on `<html>`.

**Structure:**
```html
<!DOCTYPE html>
<html lang="fr" dir="ltr">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>m3llm — votre assistant tunisien</title>
  <meta name="description" content="...">
  <link rel="stylesheet" href="/assets/app.css">
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link href="https://fonts.googleapis.com/css2?family=Harmattan:wght@400;700&display=swap" rel="stylesheet">
  <link rel="icon" href="/assets/favicon.ico">  <!-- copied from openweb-ui/static/static/ -->
</head>
<body>
  <!-- top-right lang toggle button -->
  <!-- Section 1: hero -->
  <!-- Section 2: value props -->
  <!-- Section 3: capabilities grid -->
  <!-- Section 4: persona cards -->
  <!-- Section 5: prompt suggestion grid -->
  <!-- Section 6: footer -->
  <!-- cookie banner -->
  <script src="/assets/app.js" defer></script>
</body>
</html>
```

### 6.2 `landing/assets/app.js`

Responsibilities:
1. **i18n** — load language from `localStorage['m3llm_lang']` or `navigator.language`; apply to all `[data-fr]`/`[data-ar]` elements; toggle `dir` + `lang` on `<html>`; persist choice.
2. **Redirect logic** — every interactive element (input, CTAs, capability cards, persona cards, suggestion cards) has a `data-redirect` attribute pointing to the target URL. A single delegated click handler + an Enter-key handler on the input → `window.location.href = target`. No actual message sending.
3. **Cookie banner** — show on first visit (no `localStorage['m3llm_cookie_ok']`), hide on accept, persist.
4. **Theme** (optional v1) — read `prefers-color-scheme`, apply `data-theme="dark"` on `<html>`.

### 6.3 `landing/assets/app.css`

All page-specific CSS. Uses CSS custom properties for the brand palette (light + dark via `[data-theme="dark"]` or `@media (prefers-color-scheme: dark)`). Responsive breakpoints: `768px` (tablet), `480px` (mobile).

### 6.4 Static assets to copy

- `favicon.ico`, `favicon.png`, `favicon.svg` → from `openweb-ui/static/static/`
- `m3llm-coffee.svg` (avatar in hero) → from `openweb-ui/static/static/`
- `m3llm-chechia.svg` (optional alt avatar) → from `openweb-ui/static/static/`

These are copied into `landing/assets/` at repo creation time (plain `cp`, committed to the repo). They are served by Caddy `file_server` alongside `app.css` / `app.js`. No symlinks — symlinks break across the Docker volume mount boundary.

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

1. Navigate to `https://www.m3llm.cafe` — page loads, hero visible, no console errors.
2. Click the language toggle — all text swaps FR ↔ AR, `dir` flips, Harmattan font loads for AR.
3. Type in the hero input + press Enter → redirects to `https://app.m3llm.cafe/auth?tab=signup`.
4. Click "Créer un compte" / "إشترك الآن" → redirects to signup.
5. Click "Se connecter" / "تسجيل الدخول" → redirects to login.
6. Click any capability card → redirects to signup.
7. Click any persona card → redirects to signup.
8. Click any prompt suggestion card → redirects to signup.
9. Scroll to footer — 4 columns visible, links present, social icons present.
10. Cookie banner appears on first visit, disappears after "Accepter".
11. Mobile viewport (375px) — all sections stack, grids collapse to 2-col or 1-col, no horizontal scroll.
12. Dark mode (toggle system preference) — colors invert correctly, primary button is Pale Oak (not Deep Mocha).
13. `https://m3llm.cafe` → 301 redirects to `https://www.m3llm.cafe`.
14. `https://m3llm.cafe/s/<existing-share-id>` → 301 redirects to `https://app.m3llm.cafe/s/<existing-share-id>`.
15. `https://app.m3llm.cafe` → OpenWebUI loads normally (auth page for unauthenticated).

### 8.2 Automated checks

- HTML validates (W3C validator).
- CSS has no unused selectors (optional — purgecss).
- Lighthouse: Performance ≥ 90, Accessibility ≥ 90 (static page should easily pass).
- All redirect targets return 200 (not 404).

---

## 9. Risks & mitigations

| Risk | Mitigation |
|---|---|
| OAuth callback breaks after `WEBUI_URL` change | Update `WEBUI_URL=https://app.m3llm.cafe` in `.env` AND GitHub Secrets (deploy workflow injects it). Test Google OAuth login end-to-end after deploy. |
| Existing share links break | The `m3llm.cafe/s/*` → `app.m3llm.cafe/s/*` redirect preserves the path. Test with a known share ID. |
| Caddy TLS rate limit (new subdomains) | `www` and `app` are 2 new certs. ZeroSSL has generous limits; Caddy retries automatically. Monitor Caddy logs post-deploy. |
| SEO — apex `m3llm.cafe` no longer serves content | The 301 to `www` is SEO-correct. Submit updated sitemap if one exists (none currently). |
| Cookie banner blocks view on mobile | Slim banner (max 3rem height), bottom-fixed, dismissable. Does not block scroll. |

---

## 10. File inventory (what gets created/modified)

### New files
- `landing/index.html`
- `landing/assets/app.css`
- `landing/assets/app.js`
- `landing/assets/favicon.ico` (copied from `openweb-ui/static/static/`)
- `landing/assets/favicon.png` (copied)
- `landing/assets/favicon.svg` (copied)
- `landing/assets/m3llm-coffee.svg` (copied)

### Modified files
- `caddy/Caddyfile` — restructure subdomain blocks (apex redirect, www file_server, app reverse_proxy, /s/* redirect)
- `docker-compose.yml` — add `./landing:/srv/landing:ro` volume mount to `caddy` service
- `.env` — change `WEBUI_URL` to `https://app.m3llm.cafe`
- `.env.example` — same change for documentation
- `.github/workflows/deploy.yml` — ensure `.env` generation uses the new `WEBUI_URL` (if hardcoded in secrets)

### Untouched
- `openweb-ui/` — no changes to the OpenWebUI fork or overrides
- `scripts/build_openwebui.sh` — no rebuild needed
- `scripts/sync_plugins.py` — no changes
- `plugins/` — no changes
- `config/prompt-suggestions.json` — read-only reference for the 14 cards (content hardcoded in the landing page HTML, not fetched at runtime)