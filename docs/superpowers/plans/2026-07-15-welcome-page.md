# m3llm Welcome Page Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a static bilingual (FR / Tunisian Arabic) landing page at `m3llm.cafe/welcome` that mimics the m3llm chat app and redirects all interactions to signup/login, with a Caddy cookie-based root redirect for first-time visitors.

**Architecture:** Pure static HTML + CSS + JS served by Caddy `file_server` under `/welcome` (path-based, no new subdomains). Caddy redirects unauthenticated root visits (`/`) to `/welcome` unless a `m3llm_welcome` cookie is present. No Docker rebuild, no `.env` change, no OpenWebUI fork patches.

**Tech Stack:** Vanilla HTML5, CSS3 (custom properties, flexbox/grid, `prefers-color-scheme`), vanilla JS (IntersectionObserver, localStorage, cookie). No build step, no framework, no dependencies. Harmattan font via Google Fonts CDN.

**Spec:** `docs/superpowers/specs/2026-07-15-welcome-page-design.md`

---

## File Structure

| File | Responsibility |
|---|---|
| `landing/index.html` | Single page, 6 sections. All text nodes carry `data-fr` + `data-ar` attributes for i18n. Asset paths use `/welcome/assets/` prefix. |
| `landing/assets/app.css` | Brand palette (CSS custom properties), layout, responsive (768px + 480px breakpoints), dark mode (`prefers-color-scheme`), dark inversion block, fade-and-rise animation, Harmattan font loading. |
| `landing/assets/app.js` | i18n toggle (FR ↔ AR, RTL flip, localStorage), delegated redirect handler (all `data-redirect` elements), welcome cookie setter, cookie consent banner, IntersectionObserver for fade-and-rise. |
| `landing/assets/favicon.ico` | Copied from `openweb-ui/static/static/favicon.ico`. |
| `landing/assets/favicon.png` | Copied from `openweb-ui/static/static/favicon.png`. |
| `landing/assets/favicon.svg` | Copied from `openweb-ui/static/static/favicon.svg`. |
| `landing/assets/m3llm-coffee.svg` | Copied from `openweb-ui/static/static/m3llm-coffee.svg` (hero avatar). |
| `caddy/Caddyfile` | Add `@static` + `@root_not_welcomed` matchers before the existing `reverse_proxy` in the `m3llm.cafe` block. |
| `docker-compose.yml` | Add `./landing:/srv/landing:ro` volume mount to the `caddy` service. |

---

## Task 1: Copy static assets

**Files:**
- Create: `landing/assets/favicon.ico` (copy from `openweb-ui/static/static/favicon.ico`)
- Create: `landing/assets/favicon.png` (copy from `openweb-ui/static/static/favicon.png`)
- Create: `landing/assets/favicon.svg` (copy from `openweb-ui/static/static/favicon.svg`)
- Create: `landing/assets/m3llm-coffee.svg` (copy from `openweb-ui/static/static/m3llm-coffee.svg`)

- [ ] **Step 1: Create the landing/assets/ directory**

```bash
mkdir -p landing/assets
```

- [ ] **Step 2: Copy the favicon files and hero avatar**

```bash
cp openweb-ui/static/static/favicon.ico landing/assets/favicon.ico
cp openweb-ui/static/static/favicon.png landing/assets/favicon.png
cp openweb-ui/static/static/favicon.svg landing/assets/favicon.svg
cp openweb-ui/static/static/m3llm-coffee.svg landing/assets/m3llm-coffee.svg
```

- [ ] **Step 3: Verify the files exist**

```bash
ls -la landing/assets/
```

Expected: 4 files listed (`favicon.ico`, `favicon.png`, `favicon.svg`, `m3llm-coffee.svg`).

- [ ] **Step 4: Commit**

```bash
git add landing/assets/favicon.ico landing/assets/favicon.png landing/assets/favicon.svg landing/assets/m3llm-coffee.svg
git commit -m "feat(welcome): copy static assets (favicon, avatar) into landing/"
```

---

## Task 2: Create `landing/index.html`

**Files:**
- Create: `landing/index.html`

This is the full page structure with all 6 sections. Every text node carries `data-fr` and `data-ar` attributes. All interactive elements carry `data-redirect` attributes pointing to the auth page. Asset paths use `/welcome/assets/` prefix.

- [ ] **Step 1: Write the complete `landing/index.html`**

```html
<!DOCTYPE html>
<html lang="fr" dir="ltr">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="description" content="m3llm — مساعدك الذكي بالعامية التونسية. في خدمة المستخدم، فقط.">
  <meta name="robots" content="index, follow">
  <title data-fr="m3llm — votre assistant tunisien" data-ar="m3llm — مساعدك التونسي">m3llm — votre assistant tunisien</title>
  <link rel="stylesheet" href="/welcome/assets/app.css">
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Harmattan:wght@400;700&display=swap" rel="stylesheet">
  <link rel="icon" href="/welcome/assets/favicon.ico">
  <link rel="icon" type="image/svg+xml" href="/welcome/assets/favicon.svg">
  <link rel="apple-touch-icon" href="/welcome/assets/favicon.png">
</head>
<body>
  <!-- Language toggle (top-right fixed) -->
  <button id="lang-toggle" class="lang-toggle" aria-label="Switch language" data-fr="ع" data-ar="FR">ع</button>

  <!-- Section 1: Hero -->
  <section class="section hero reveal" id="hero">
    <div class="container hero-content">
      <img src="/welcome/assets/m3llm-coffee.svg" alt="m3llm" class="hero-avatar" width="96" height="96">
      <h1 class="motto" data-fr="Au service de l'utilisateur, uniquement" data-ar="في خدمة المستخدم، فقط">Au service de l'utilisateur, uniquement</h1>
      <div class="hero-input-wrapper">
        <input type="text" id="hero-input" class="hero-input"
               data-fr="Vas-y, je peux t'aider ?" data-ar="تفضّل، نجم نعاونك؟"
               data-redirect="https://m3llm.cafe/auth?tab=signup"
               placeholder="Vas-y, je peux t'aider ?"
               autocomplete="off" aria-label="Chat input">
        <button class="hero-send" data-redirect="https://m3llm.cafe/auth?tab=signup" aria-label="Send">
          <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><line x1="22" y1="2" x2="11" y2="13"></line><polygon points="22 2 15 22 11 13 2 9 22 2"></polygon></svg>
        </button>
      </div>
      <div class="hero-ctas">
        <a class="btn btn-primary" data-redirect="https://m3llm.cafe/auth?tab=signup"
           data-fr="Créer un compte" data-ar="إشترك الآن">Créer un compte</a>
        <a class="btn btn-secondary" data-redirect="https://m3llm.cafe/auth?tab=login"
           data-fr="Se connecter" data-ar="تسجيل الدخول">Se connecter</a>
      </div>
    </div>
  </section>

  <!-- Section 2: Value proposition strip (dark inversion block) -->
  <section class="section value-props reveal" id="value-props">
    <div class="container value-props-grid">
      <div class="value-prop">
        <svg class="value-prop-icon" width="32" height="32" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"></path></svg>
        <h3 data-fr="Pas d'OpenAI / GAMAM" data-ar="ما عندناش OpenAI / GAMAM">Pas d'OpenAI / GAMAM</h3>
        <p data-fr="Non aligné à la politique étrangère américaine" data-ar="ما متأثرينش بالسياسة الأمريكية">Non aligné à la politique étrangère américaine</p>
      </div>
      <div class="value-prop">
        <svg class="value-prop-icon" width="32" height="32" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><rect x="2" y="2" width="20" height="8" rx="2" ry="2"></rect><rect x="2" y="14" width="20" height="8" rx="2" ry="2"></rect><line x1="6" y1="6" x2="6.01" y2="6"></line><line x1="6" y1="18" x2="6.01" y2="18"></line></svg>
        <h3 data-fr="Hébergé en Tunisie" data-ar="مخدّم في تونس">Hébergé en Tunisie</h3>
        <p data-fr="Conçu par des Tunisiens" data-ar="يصنعو تونسيين">Conçu par des Tunisiens</p>
      </div>
      <div class="value-prop">
        <svg class="value-prop-icon" width="32" height="32" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M14.7 6.3a1 1 0 0 0 0 1.4l1.6 1.6a1 1 0 0 0 1.4 0l3.77-3.77a6 6 0 0 1-7.94 7.94l-6.91 6.91a2.12 2.12 0 0 1-3-3l6.91-6.91a6 6 0 0 1 7.94-7.94l-3.76 3.76z"></path></svg>
        <h3 data-fr="Outils & Savoir" data-ar="أدوات و معرفة">Outils & Savoir</h3>
        <p data-fr="De vrais outils pour vos vrais besoins" data-ar="أدوات حقيقية لحاجاتك الحقيقية">De vrais outils pour vos vrais besoins</p>
      </div>
    </div>
  </section>

  <!-- Section 3: Capabilities icon grid -->
  <section class="section capabilities reveal" id="capabilities">
    <div class="container">
      <h2 class="section-heading" data-fr="Capacités" data-ar="قدرات m3llm">Capacités</h2>
      <div class="capabilities-grid">
        <a class="cap-card" data-redirect="https://m3llm.cafe/auth?tab=signup">
          <span class="cap-emoji">🔬</span>
          <span class="cap-meta"><span data-fr="Gratuit" data-ar="مجاني">Gratuit</span> , <span data-fr="En arabe tunisien" data-ar="بالعربية التونسية">En arabe tunisien</span></span>
          <span class="cap-title" data-fr="Sciences" data-ar="بحث علمي">Sciences</span>
          <span class="cap-tagline">Recherche d'articles + PDF</span>
        </a>
        <a class="cap-card" data-redirect="https://m3llm.cafe/auth?tab=signup">
          <span class="cap-emoji">🌱</span>
          <span class="cap-meta"><span data-fr="Gratuit" data-ar="مجاني">Gratuit</span> , <span data-fr="En arabe tunisien" data-ar="بالعربية التونسية">En arabe tunisien</span></span>
          <span class="cap-title" data-fr="Jardinage" data-ar="بستنة">Jardinage</span>
          <span class="cap-tagline">Conseils adaptés à la Tunisie</span>
        </a>
        <a class="cap-card" data-redirect="https://m3llm.cafe/auth?tab=signup">
          <span class="cap-emoji">📝</span>
          <span class="cap-meta"><span data-fr="Gratuit" data-ar="مجاني">Gratuit</span> , <span data-fr="En arabe tunisien" data-ar="بالعربية التونسية">En arabe tunisien</span></span>
          <span class="cap-title" data-fr="Emploi" data-ar="سيرة ذاتية">Emploi</span>
          <span class="cap-tagline">CV + lettre de motivation en PDF</span>
        </a>
        <a class="cap-card" data-redirect="https://m3llm.cafe/auth?tab=signup">
          <span class="cap-emoji">📰</span>
          <span class="cap-meta"><span data-fr="Gratuit" data-ar="مجاني">Gratuit</span> , <span data-fr="En arabe tunisien" data-ar="بالعربية التونسية">En arabe tunisien</span></span>
          <span class="cap-title" data-fr="Actualités" data-ar="أخبار">Actualités</span>
          <span class="cap-tagline">Tunisie puis international</span>
        </a>
        <a class="cap-card" data-redirect="https://m3llm.cafe/auth?tab=signup">
          <span class="cap-emoji">🃏</span>
          <span class="cap-meta"><span data-fr="Gratuit" data-ar="مجاني">Gratuit</span> , <span data-fr="En arabe tunisien" data-ar="بالعربية التونسية">En arabe tunisien</span></span>
          <span class="cap-title" data-fr="Flashcards" data-ar="بطاقات تعليمية">Flashcards</span>
          <span class="cap-tagline">Révisions interactives</span>
        </a>
        <a class="cap-card" data-redirect="https://m3llm.cafe/auth?tab=signup">
          <span class="cap-emoji">📊</span>
          <span class="cap-meta"><span data-fr="Gratuit" data-ar="مجاني">Gratuit</span> , <span data-fr="En arabe tunisien" data-ar="بالعربية التونسية">En arabe tunisien</span></span>
          <span class="cap-title" data-fr="Visuels" data-ar="رسوم بيانية">Visuels</span>
          <span class="cap-tagline">Tableaux, graphiques, schémas</span>
        </a>
        <a class="cap-card" data-redirect="https://m3llm.cafe/auth?tab=signup">
          <span class="cap-emoji">🕌</span>
          <span class="cap-meta"><span data-fr="Gratuit" data-ar="مجاني">Gratuit</span> , <span data-fr="En arabe tunisien" data-ar="بالعربية التونسية">En arabe tunisien</span></span>
          <span class="cap-title" data-fr="Islam" data-ar="أوقات الصلاة">Islam</span>
          <span class="cap-tagline">Horaires, Coran, Hadith</span>
        </a>
        <a class="cap-card" data-redirect="https://m3llm.cafe/auth?tab=signup">
          <span class="cap-emoji">🌦️</span>
          <span class="cap-meta"><span data-fr="Gratuit" data-ar="مجاني">Gratuit</span> , <span data-fr="En arabe tunisien" data-ar="بالعربية التونسية">En arabe tunisien</span></span>
          <span class="cap-title" data-fr="Météo" data-ar="الطقس">Météo</span>
          <span class="cap-tagline">Prévisions + conditions de baignade</span>
        </a>
      </div>
    </div>
  </section>

  <!-- Section 4: Persona cards -->
  <section class="section personas reveal" id="personas">
    <div class="container">
      <h2 class="section-heading" data-fr="À qui ça sert ?" data-ar="من يمكنه الاستفادة؟">À qui ça sert ?</h2>
      <div class="personas-grid">
        <a class="persona-card" data-redirect="https://m3llm.cafe/auth?tab=signup">
          <span class="persona-emoji">🎒</span>
          <h3 data-fr="L'élève" data-ar="الطالب">L'élève</h3>
          <p data-fr="Prépare ton Bac avec devoirs, fiches et flashcards tunisiens." data-ar="جهّز الباكالوريا بفروض و بطاقات تعليمية تونسية.">Prépare ton Bac avec devoirs, fiches et flashcards tunisiens.</p>
        </a>
        <a class="persona-card" data-redirect="https://m3llm.cafe/auth?tab=signup">
          <span class="persona-emoji">👩‍🏫</span>
          <h3 data-fr="L'enseignant" data-ar="الأستاذ">L'enseignant</h3>
          <p data-fr="Génère devoirs et fiches de révision alignés au programme officiel." data-ar="أنتج فروض و بطاقات مراجعة على قدر البرنامج الرسمي.">Génère devoirs et fiches de révision alignés au programme officiel.</p>
        </a>
        <a class="persona-card" data-redirect="https://m3llm.cafe/auth?tab=signup">
          <span class="persona-emoji">💼</span>
          <h3 data-fr="Le professionnel" data-ar="المهني">Le professionnel</h3>
          <p data-fr="CV et lettre de motivation en PDF, recherche d'offres sur les sites tunisiens." data-ar="CV و خطاب الترشّح في PDF، و قلة على عروض الشغل التونسية.">CV et lettre de motivation en PDF, recherche d'offres sur les sites tunisiens.</p>
        </a>
        <a class="persona-card" data-redirect="https://m3llm.cafe/auth?tab=signup">
          <span class="persona-emoji">🧑‍👧</span>
          <h3 data-fr="Le parent" data-ar="الولي">Le parent</h3>
          <p data-fr="Aide tes enfants dans leurs devoirs et suis leur progression." data-ar="اعاون ولدك في الفروض و تابع تطوّرو.">Aide tes enfants dans leurs devoirs et suis leur progression.</p>
        </a>
      </div>
    </div>
  </section>

  <!-- Section 5: Prompt suggestion grid (14 cards) -->
  <section class="section prompts reveal" id="prompts">
    <div class="container">
      <h2 class="section-heading" data-fr="Essayez maintenant" data-ar="جرّب الآن">Essayez maintenant</h2>
      <div class="prompts-grid">
        <a class="prompt-card" data-redirect="https://m3llm.cafe/auth?tab=signup">
          <span class="prompt-title">♟️ Echecs</span>
          <span class="prompt-teaser">Propose-moi un puzzle d'échecs. Au choix : (1) un puzzle aléatoire...</span>
          <span class="prompt-hint" data-fr="Inscrivez-vous pour essayer" data-ar="إشترك باش تجرب">Inscrivez-vous pour essayer</span>
        </a>
        <a class="prompt-card" data-redirect="https://m3llm.cafe/auth?tab=signup">
          <span class="prompt-title">🌱 Jardinage</span>
          <span class="prompt-teaser">Donne-moi des conseils de jardinage précis pour [type de culture]...</span>
          <span class="prompt-hint" data-fr="Inscrivez-vous pour essayer" data-ar="إشترك باش تجرب">Inscrivez-vous pour essayer</span>
        </a>
        <a class="prompt-card" data-redirect="https://m3llm.cafe/auth?tab=signup">
          <span class="prompt-title">🎓 Sciences</span>
          <span class="prompt-teaser">Recherche les articles scientifiques les plus récents sur [sujet]...</span>
          <span class="prompt-hint" data-fr="Inscrivez-vous pour essayer" data-ar="إشترك باش تجرب">Inscrivez-vous pour essayer</span>
        </a>
        <a class="prompt-card" data-redirect="https://m3llm.cafe/auth?tab=signup">
          <span class="prompt-title">📿 Islam</span>
          <span class="prompt-teaser">Donne-moi les horaires de prières exacts pour aujourd'hui...</span>
          <span class="prompt-hint" data-fr="Inscrivez-vous pour essayer" data-ar="إشترك باش تجرب">Inscrivez-vous pour essayer</span>
        </a>
        <a class="prompt-card" data-redirect="https://m3llm.cafe/auth?tab=signup">
          <span class="prompt-title">⚽ Football</span>
          <span class="prompt-teaser">Donne-moi les dernières nouvelles du football tunisien...</span>
          <span class="prompt-hint" data-fr="Inscrivez-vous pour essayer" data-ar="إشترك باش تجرب">Inscrivez-vous pour essayer</span>
        </a>
        <a class="prompt-card" data-redirect="https://m3llm.cafe/auth?tab=signup">
          <span class="prompt-title">📰 Actualités</span>
          <span class="prompt-teaser">Donne-moi les actualités principales par catégorie...</span>
          <span class="prompt-hint" data-fr="Inscrivez-vous pour essayer" data-ar="إشترك باش تجرب">Inscrivez-vous pour essayer</span>
        </a>
        <a class="prompt-card" data-redirect="https://m3llm.cafe/auth?tab=signup">
          <span class="prompt-title">🫀 Santé</span>
          <span class="prompt-teaser">Propose-moi un conseil ou un remède préventif simple et naturel...</span>
          <span class="prompt-hint" data-fr="Inscrivez-vous pour essayer" data-ar="إشترك باش تجرب">Inscrivez-vous pour essayer</span>
        </a>
        <a class="prompt-card" data-redirect="https://m3llm.cafe/auth?tab=signup">
          <span class="prompt-title">🌚 Raconte-moi une histoire</span>
          <span class="prompt-teaser">Raconte-moi une histoire pour enfant tunisien.</span>
          <span class="prompt-hint" data-fr="Inscrivez-vous pour essayer" data-ar="إشترك باش تجرب">Inscrivez-vous pour essayer</span>
        </a>
        <a class="prompt-card" data-redirect="https://m3llm.cafe/auth?tab=signup">
          <span class="prompt-title">🍽️ Cuisine</span>
          <span class="prompt-teaser">Je veux cuisiner tunisien. Pose-moi les bonnes questions...</span>
          <span class="prompt-hint" data-fr="Inscrivez-vous pour essayer" data-ar="إشترك باش تجرب">Inscrivez-vous pour essayer</span>
        </a>
        <a class="prompt-card" data-redirect="https://m3llm.cafe/auth?tab=signup">
          <span class="prompt-title">🛍️ Bonnes Affaires</span>
          <span class="prompt-teaser">Trouve-moi une bonne affaire de [catégorie] près de ma localisation...</span>
          <span class="prompt-hint" data-fr="Inscrivez-vous pour essayer" data-ar="إشترك باش تجرب">Inscrivez-vous pour essayer</span>
        </a>
        <a class="prompt-card" data-redirect="https://m3llm.cafe/auth?tab=signup">
          <span class="prompt-title">💻 Code</span>
          <span class="prompt-teaser">Aide-moi à développer une application web ou mobile...</span>
          <span class="prompt-hint" data-fr="Inscrivez-vous pour essayer" data-ar="إشترك باش تجرب">Inscrivez-vous pour essayer</span>
        </a>
        <a class="prompt-card" data-redirect="https://m3llm.cafe/auth?tab=signup">
          <span class="prompt-title">👔 Emploi</span>
          <span class="prompt-teaser">Je cherche un emploi : dis-moi quel poste, quelle ville...</span>
          <span class="prompt-hint" data-fr="Inscrivez-vous pour essayer" data-ar="إشترك باش تجرب">Inscrivez-vous pour essayer</span>
        </a>
        <a class="prompt-card" data-redirect="https://m3llm.cafe/auth?tab=signup">
          <span class="prompt-title">📚 Études</span>
          <span class="prompt-teaser">Aide-moi à organiser mes études tunisiennes. Je suis en [classe]...</span>
          <span class="prompt-hint" data-fr="Inscrivez-vous pour essayer" data-ar="إشترك باش تجرب">Inscrivez-vous pour essayer</span>
        </a>
        <a class="prompt-card" data-redirect="https://m3llm.cafe/auth?tab=signup">
          <span class="prompt-title">🏤 Administration</span>
          <span class="prompt-teaser">Je veux réussir une démarche administrative tunisienne...</span>
          <span class="prompt-hint" data-fr="Inscrivez-vous pour essayer" data-ar="إشترك باش تجرب">Inscrivez-vous pour essayer</span>
        </a>
      </div>
    </div>
  </section>

  <!-- Section 6: Footer -->
  <footer class="footer reveal" id="footer">
    <div class="container footer-grid">
      <div class="footer-col footer-brand">
        <span class="footer-logo">m3llm</span>
        <p class="footer-tagline" data-fr="Au service de l'utilisateur, uniquement" data-ar="في خدمة المستخدم، فقط">Au service de l'utilisateur, uniquement</p>
        <p class="footer-copyright">© 2026 m3llm</p>
      </div>
      <div class="footer-col">
        <h4 data-fr="Outils" data-ar="أدوات">Outils</h4>
        <a href="#capabilities" data-fr="Sciences" data-ar="بحث علمي">Sciences</a>
        <a href="#capabilities" data-fr="Jardinage" data-ar="بستنة">Jardinage</a>
        <a href="#capabilities" data-fr="Emploi" data-ar="سيرة ذاتية">Emploi</a>
        <a href="#capabilities" data-fr="Actualités" data-ar="أخبار">Actualités</a>
        <a href="#capabilities" data-fr="Flashcards" data-ar="بطاقات تعليمية">Flashcards</a>
        <a href="#capabilities" data-fr="Visuels" data-ar="رسوم بيانية">Visuels</a>
        <a href="#capabilities" data-fr="Islam" data-ar="أوقات الصلاة">Islam</a>
        <a href="#capabilities" data-fr="Météo" data-ar="الطقس">Météo</a>
      </div>
      <div class="footer-col">
        <h4 data-fr="Société" data-ar="الشركة">Société</h4>
        <a href="#" data-fr="À propos" data-ar="معلومات عنا">À propos</a>
        <a href="#" data-fr="FAQ" data-ar="الأسئلة الشائعة">FAQ</a>
        <a href="#" data-fr="Contact" data-ar="إتصل بنا">Contact</a>
        <a href="#" data-fr="Conditions" data-ar="شروط الاستعمال">Conditions</a>
        <a href="#" data-fr="Confidentialité" data-ar="سياسة الخصوصية">Confidentialité</a>
      </div>
      <div class="footer-col footer-social">
        <h4 data-fr="Suivez-nous" data-ar="تابعونا">Suivez-nous</h4>
        <div class="social-icons">
          <a href="#" aria-label="Facebook"><svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M18 2h-3a5 5 0 0 0-5 5v3H7v4h3v8h4v-8h3l1-4h-4V7a1 1 0 0 1 1-1h3z"></path></svg></a>
          <a href="#" aria-label="X"><svg width="24" height="24" viewBox="0 0 24 24" fill="currentColor"><path d="M18.244 2.25h3.308l-7.227 8.26 8.502 11.24H16.17l-5.214-6.817L4.99 21.75H1.68l7.73-8.835L1.254 2.25H8.08l4.713 6.231zm-1.161 17.52h1.833L7.084 4.126H5.117z"></path></svg></a>
          <a href="#" aria-label="Instagram"><svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><rect x="2" y="2" width="20" height="20" rx="5" ry="5"></rect><path d="M16 11.37A4 4 0 1 1 12.63 8 4 4 0 0 1 16 11.37z"></path><line x1="17.5" y1="6.5" x2="17.51" y2="6.5"></line></svg></a>
        </div>
        <button class="footer-lang-btn" id="footer-lang-toggle" data-fr="ع" data-ar="FR">ع</button>
      </div>
    </div>
  </footer>

  <!-- Cookie consent banner -->
  <div id="cookie-banner" class="cookie-banner" hidden>
    <p data-fr="Nous utilisons des cookies pour améliorer votre expérience. Acceptez-vous ?" data-ar="نستعمل ملفات تعريف الارتباط لتحسين تجربتك. هل توافق؟">Nous utilisons des cookies pour améliorer votre expérience. Acceptez-vous ?</p>
    <button id="cookie-accept" class="btn btn-primary" data-fr="Accepter" data-ar="موافق">Accepter</button>
  </div>

  <script src="/welcome/assets/app.js" defer></script>
</body>
</html>
```

- [ ] **Step 2: Verify the file was created**

```bash
wc -l landing/index.html
```

Expected: ~200 lines.

- [ ] **Step 3: Commit**

```bash
git add landing/index.html
git commit -m "feat(welcome): create landing page HTML with 6 sections + bilingual data attributes"
```

---

## Task 3: Create `landing/assets/app.css`

**Files:**
- Create: `landing/assets/app.css`

Complete CSS with brand palette, layout, responsive breakpoints, dark mode, dark inversion block, fade-and-rise animation, Harmattan font.

- [ ] **Step 1: Write the complete `landing/assets/app.css`**

```css
/* ===== m3llm Welcome Page — app.css ===== */

/* --- Brand palette (CSS custom properties) --- */
:root {
  --floral-white: #fff8ed;
  --linen: #f5efe6;
  --soft-linen: #ebe4da;
  --pale-oak: #d4c4b4;
  --deep-mocha: #4a3a30;
  --dark-coffee: #3d2b20;

  /* Semantic tokens (light mode) */
  --bg: var(--floral-white);
  --surface: var(--linen);
  --surface-alt: var(--soft-linen);
  --text: var(--dark-coffee);
  --text-muted: #6b5b50;
  --primary-btn-bg: var(--deep-mocha);
  --primary-btn-text: var(--floral-white);
  --secondary-btn-border: #b0a090;
  --secondary-btn-text: var(--dark-coffee);
  --border: #d4c4b4;
  --inversion-bg: var(--deep-mocha);
  --inversion-text: var(--floral-white);
  --inversion-icon: var(--floral-white);
}

@media (prefers-color-scheme: dark) {
  :root {
    --bg: #171717;
    --surface: #262626;
    --surface-alt: #333333;
    --text: var(--floral-white);
    --text-muted: #a09080;
    --primary-btn-bg: var(--pale-oak);
    --primary-btn-text: var(--dark-coffee);
    --secondary-btn-border: #555555;
    --secondary-btn-text: var(--floral-white);
    --border: #404040;
    /* Dark inversion block flips to light-on-dark → dark-on-light in dark mode */
    --inversion-bg: var(--floral-white);
    --inversion-text: var(--dark-coffee);
    --inversion-icon: var(--dark-coffee);
  }
}

/* --- Reset --- */
*, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }
html { scroll-behavior: smooth; }
body {
  font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
  background: var(--bg);
  color: var(--text);
  line-height: 1.5;
  -webkit-font-smoothing: antialiased;
}
/* Arabic mode uses Harmattan for all text */
html[lang="ar"] body { font-family: 'Harmattan', system-ui, sans-serif; }
a { color: inherit; text-decoration: none; }

/* --- Layout --- */
.container { max-width: 960px; margin: 0 auto; padding: 0 1rem; }
.section { padding: 3rem 0; }
@media (max-width: 768px) { .section { padding: 2rem 0; } }

/* --- Typography --- */
.motto {
  font-family: 'Harmattan', system-ui, sans-serif;
  font-weight: 400;
  font-size: clamp(1.75rem, 5vw, 3rem);
  letter-spacing: -0.02em;
  text-wrap: balance;
  text-align: center;
  margin: 1rem 0 2rem;
  color: var(--text);
}
.section-heading {
  font-size: clamp(1.25rem, 3vw, 1.75rem);
  font-weight: 700;
  text-wrap: balance;
  text-align: center;
  margin-bottom: 2rem;
  color: var(--text);
}

/* --- Language toggle (top-right fixed) --- */
.lang-toggle {
  position: fixed;
  top: 1rem;
  right: 1rem;
  z-index: 100;
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 0.5rem;
  padding: 0.4rem 0.8rem;
  font-size: 1rem;
  font-weight: 700;
  cursor: pointer;
  color: var(--text);
  transition: background 0.15s ease;
}
.lang-toggle:hover { background: var(--surface-alt); }

/* --- Section 1: Hero --- */
.hero { display: flex; align-items: center; justify-content: center; min-height: 70vh; }
.hero-content { display: flex; flex-direction: column; align-items: center; text-align: center; }
.hero-avatar { width: 96px; height: 96px; border-radius: 50%; }
.hero-input-wrapper {
  display: flex;
  align-items: center;
  width: 100%;
  max-width: 560px;
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 1.5rem;
  padding: 0.5rem 0.5rem 0.5rem 1.25rem;
  margin: 0 auto 1.5rem;
  transition: border-color 0.15s ease;
}
.hero-input-wrapper:focus-within { border-color: var(--deep-mocha); }
@media (prefers-color-scheme: dark) { .hero-input-wrapper:focus-within { border-color: var(--pale-oak); } }
.hero-input {
  flex: 1;
  border: none;
  background: transparent;
  font-size: 1rem;
  color: var(--text);
  outline: none;
}
.hero-input::placeholder { color: var(--text-muted); }
.hero-send {
  background: var(--primary-btn-bg);
  border: none;
  border-radius: 50%;
  width: 36px;
  height: 36px;
  display: flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  color: var(--primary-btn-text);
  flex-shrink: 0;
}
.hero-ctas { display: flex; gap: 1rem; flex-wrap: wrap; justify-content: center; }

/* --- Buttons --- */
.btn {
  display: inline-block;
  padding: 0.75rem 1.5rem;
  border-radius: 0.5rem;
  font-size: 1rem;
  font-weight: 600;
  cursor: pointer;
  transition: opacity 0.15s ease, background 0.15s ease;
  text-align: center;
}
.btn-primary { background: var(--primary-btn-bg); color: var(--primary-btn-text); border: none; }
.btn-primary:hover { opacity: 0.9; }
.btn-secondary { background: transparent; color: var(--secondary-btn-text); border: 1px solid var(--secondary-btn-border); }
.btn-secondary:hover { background: var(--surface); }

/* --- Section 2: Value props (dark inversion block) --- */
.value-props { background: var(--inversion-bg); color: var(--inversion-text); }
.value-props-grid { display: flex; gap: 2rem; justify-content: center; flex-wrap: wrap; }
.value-prop { flex: 1; min-width: 200px; max-width: 280px; text-align: center; }
.value-prop-icon { color: var(--inversion-icon); margin-bottom: 0.5rem; }
.value-prop h3 { font-size: 1.1rem; font-weight: 700; margin-bottom: 0.25rem; }
.value-prop p { font-size: 0.9rem; opacity: 0.85; }
@media (max-width: 768px) { .value-props-grid { flex-direction: column; align-items: center; } }

/* --- Section 3: Capabilities grid --- */
.capabilities-grid {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 1rem;
}
@media (max-width: 768px) { .capabilities-grid { grid-template-columns: repeat(2, 1fr); } }
@media (max-width: 480px) { .capabilities-grid { grid-template-columns: repeat(2, 1fr); gap: 0.75rem; } }
.cap-card {
  display: flex;
  flex-direction: column;
  align-items: center;
  text-align: center;
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 0.75rem;
  padding: 1.25rem 0.75rem;
  cursor: pointer;
  transition: transform 0.15s ease, box-shadow 0.15s ease;
}
.cap-card:hover { transform: translateY(-2px); box-shadow: 0 4px 12px rgba(0,0,0,0.08); }
.cap-emoji { font-size: 2rem; margin-bottom: 0.5rem; }
.cap-meta { font-size: 0.75rem; color: var(--text-muted); margin-bottom: 0.25rem; }
.cap-title { font-size: 1rem; font-weight: 700; margin-bottom: 0.25rem; }
.cap-tagline { font-size: 0.8rem; color: var(--text-muted); }

/* --- Section 4: Persona cards --- */
.personas-grid {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 1rem;
}
@media (max-width: 768px) { .personas-grid { grid-template-columns: repeat(2, 1fr); } }
@media (max-width: 480px) { .personas-grid { grid-template-columns: repeat(2, 1fr); gap: 0.75rem; } }
.persona-card {
  display: flex;
  flex-direction: column;
  align-items: center;
  text-align: center;
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 0.75rem;
  padding: 1.5rem 1rem;
  cursor: pointer;
  transition: transform 0.15s ease, box-shadow 0.15s ease;
}
.persona-card:hover { transform: translateY(-2px); box-shadow: 0 4px 12px rgba(0,0,0,0.08); }
.persona-emoji { font-size: 2.5rem; margin-bottom: 0.5rem; }
.persona-card h3 { font-size: 1.1rem; font-weight: 700; margin-bottom: 0.5rem; }
.persona-card p { font-size: 0.85rem; color: var(--text-muted); }

/* --- Section 5: Prompt suggestion grid --- */
.prompts-grid {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 1rem;
}
@media (max-width: 480px) { .prompts-grid { gap: 0.75rem; } }
.prompt-card {
  display: flex;
  flex-direction: column;
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 0.75rem;
  padding: 1rem 1.25rem;
  cursor: pointer;
  transition: transform 0.15s ease, box-shadow 0.15s ease;
}
.prompt-card:hover { transform: translateY(-2px); box-shadow: 0 4px 12px rgba(0,0,0,0.08); }
.prompt-title { font-size: 1rem; font-weight: 700; margin-bottom: 0.25rem; }
.prompt-teaser { font-size: 0.85rem; color: var(--text-muted); margin-bottom: 0.5rem; }
.prompt-hint { font-size: 0.75rem; color: var(--text-muted); opacity: 0.7; }
@media (hover: hover) { .prompt-hint { opacity: 0; transition: opacity 0.15s ease; } .prompt-card:hover .prompt-hint { opacity: 0.7; } }

/* --- Section 6: Footer --- */
.footer { background: var(--surface); border-top: 1px solid var(--border); padding: 3rem 0 2rem; }
.footer-grid { display: grid; grid-template-columns: 2fr 1fr 1fr 1fr; gap: 2rem; }
@media (max-width: 768px) { .footer-grid { grid-template-columns: 1fr; gap: 1.5rem; } }
.footer-brand .footer-logo { font-size: 1.5rem; font-weight: 700; color: var(--text); }
.footer-brand .footer-tagline { font-size: 0.85rem; color: var(--text-muted); margin: 0.5rem 0; }
.footer-brand .footer-copyright { font-size: 0.8rem; color: var(--text-muted); margin-top: 1rem; }
.footer-col h4 { font-size: 0.9rem; font-weight: 700; margin-bottom: 0.75rem; color: var(--text); }
.footer-col a { display: block; font-size: 0.85rem; color: var(--text-muted); margin-bottom: 0.4rem; transition: color 0.15s ease; }
.footer-col a:hover { color: var(--text); }
.footer-social .social-icons { display: flex; gap: 0.75rem; margin-bottom: 1rem; }
.footer-social .social-icons a { color: var(--text-muted); transition: color 0.15s ease; }
.footer-social .social-icons a:hover { color: var(--text); }
.footer-lang-btn {
  background: transparent;
  border: 1px solid var(--border);
  border-radius: 0.5rem;
  padding: 0.3rem 0.6rem;
  font-size: 0.85rem;
  font-weight: 700;
  cursor: pointer;
  color: var(--text);
}

/* --- Cookie banner --- */
.cookie-banner {
  position: fixed;
  bottom: 0;
  left: 0;
  right: 0;
  z-index: 200;
  background: var(--surface);
  border-top: 1px solid var(--border);
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 1rem;
  padding: 0.75rem 1rem;
  max-height: 3rem;
}
.cookie-banner p { font-size: 0.85rem; color: var(--text); margin: 0; }
.cookie-banner .btn { padding: 0.4rem 1rem; font-size: 0.85rem; }
@media (max-width: 480px) {
  .cookie-banner { flex-direction: column; max-height: none; padding: 1rem; text-align: center; }
}

/* --- Fade-and-rise entrance animation --- */
.reveal {
  opacity: 0;
  transform: translateY(8px);
  transition: opacity 0.7s ease, transform 0.7s ease;
}
.reveal.visible {
  opacity: 1;
  transform: translateY(0);
}

/* --- RTL adjustments --- */
html[dir="rtl"] .lang-toggle { right: auto; left: 1rem; }
html[dir="rtl"] .hero-input-wrapper { padding: 0.5rem 1.25rem 0.5rem 0.5rem; }
html[dir="rtl"] .hero-send { order: -1; }
```

- [ ] **Step 2: Verify the file was created**

```bash
wc -l landing/assets/app.css
```

Expected: ~230 lines.

- [ ] **Step 3: Commit**

```bash
git add landing/assets/app.css
git commit -m "feat(welcome): create app.css with brand palette, dark mode, responsive layout"
```

---

## Task 4: Create `landing/assets/app.js`

**Files:**
- Create: `landing/assets/app.js`

Handles: i18n (FR ↔ AR toggle, RTL flip, localStorage), delegated redirect handler, welcome cookie setter, cookie consent banner, IntersectionObserver for fade-and-rise.

- [ ] **Step 1: Write the complete `landing/assets/app.js`**

```javascript
/* ===== m3llm Welcome Page — app.js ===== */

(function () {
  'use strict';

  /* --- 1. i18n: language toggle --- */
  var LANG_KEY = 'm3llm_lang';

  function getLang() {
    var stored = localStorage.getItem(LANG_KEY);
    if (stored) return stored;
    return (navigator.language || '').startsWith('ar') ? 'ar' : 'fr';
  }

  function applyLang(lang) {
    var html = document.documentElement;
    html.lang = lang;
    html.dir = lang === 'ar' ? 'rtl' : 'ltr';

    var els = document.querySelectorAll('[data-fr][data-ar]');
    els.forEach(function (el) {
      var text = el.getAttribute('data-' + lang);
      if (text) el.textContent = text;
      // Update placeholder for input elements
      if (el.tagName === 'INPUT' && el.hasAttribute('placeholder')) {
        el.setAttribute('placeholder', text || el.getAttribute('data-' + lang));
      }
    });

    // Update lang toggle button label (shows the OTHER language)
    var toggles = document.querySelectorAll('#lang-toggle, #footer-lang-toggle');
    toggles.forEach(function (btn) {
      btn.textContent = lang === 'fr' ? 'ع' : 'FR';
    });

    localStorage.setItem(LANG_KEY, lang);
  }

  function toggleLang() {
    var current = getLang();
    applyLang(current === 'fr' ? 'ar' : 'fr');
  }

  /* --- 2. Redirect logic (delegated click + Enter on input) --- */
  function redirectTo(e) {
    var target = e.currentTarget;
    var url = target.getAttribute('data-redirect');
    if (url) {
      e.preventDefault();
      window.location.href = url;
    }
  }

  function setupRedirects() {
    // All elements with data-redirect
    var redirectEls = document.querySelectorAll('[data-redirect]');
    redirectEls.forEach(function (el) {
      el.addEventListener('click', redirectTo);
    });

    // Enter key on hero input
    var heroInput = document.getElementById('hero-input');
    if (heroInput) {
      heroInput.addEventListener('keydown', function (e) {
        if (e.key === 'Enter') {
          e.preventDefault();
          var url = heroInput.getAttribute('data-redirect');
          if (url) window.location.href = url;
        }
      });
    }
  }

  /* --- 3. Welcome cookie (tells Caddy the user has seen the welcome page) --- */
  function setWelcomeCookie() {
    document.cookie = 'm3llm_welcome=1; max-age=31536000; path=/; SameSite=Lax';
  }

  /* --- 4. Cookie consent banner --- */
  var COOKIE_OK_KEY = 'm3llm_cookie_ok';

  function setupCookieBanner() {
    var banner = document.getElementById('cookie-banner');
    var acceptBtn = document.getElementById('cookie-accept');
    if (!banner || !acceptBtn) return;

    if (localStorage.getItem(COOKIE_OK_KEY)) {
      banner.hidden = true;
      return;
    }

    banner.hidden = false;
    acceptBtn.addEventListener('click', function () {
      localStorage.setItem(COOKIE_OK_KEY, '1');
      banner.hidden = true;
    });
  }

  /* --- 5. Fade-and-rise entrance (IntersectionObserver) --- */
  function setupReveal() {
    var reveals = document.querySelectorAll('.reveal');
    if (!reveals.length) return;

    // Stagger delay per section
    var delay = 0;
    reveals.forEach(function (el) {
      el.style.transitionDelay = delay + 's';
      delay += 0.1;
    });

    if (!('IntersectionObserver' in window)) {
      // Fallback: show everything immediately
      reveals.forEach(function (el) { el.classList.add('visible'); });
      return;
    }

    var observer = new IntersectionObserver(function (entries) {
      entries.forEach(function (entry) {
        if (entry.isIntersecting) {
          entry.target.classList.add('visible');
          observer.unobserve(entry.target); // once-only
        }
      });
    }, { threshold: 0.1, rootMargin: '0px 0px -50px 0px' });

    reveals.forEach(function (el) { observer.observe(el); });
  }

  /* --- 6. Theme detection (system preference only, v1) --- */
  function setupTheme() {
    // CSS handles dark mode via @media (prefers-color-scheme: dark).
    // No JS needed for v1 — the media query does it all.
    // This function is a placeholder for v2 manual toggle.
  }

  /* --- Init --- */
  function init() {
    applyLang(getLang());

    var langToggle = document.getElementById('lang-toggle');
    if (langToggle) langToggle.addEventListener('click', toggleLang);

    var footerLangToggle = document.getElementById('footer-lang-toggle');
    if (footerLangToggle) footerLangToggle.addEventListener('click', toggleLang);

    setupRedirects();
    setWelcomeCookie();
    setupCookieBanner();
    setupReveal();
    setupTheme();
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})();
```

- [ ] **Step 2: Verify the file was created**

```bash
wc -l landing/assets/app.js
```

Expected: ~130 lines.

- [ ] **Step 3: Commit**

```bash
git add landing/assets/app.js
git commit -m "feat(welcome): create app.js with i18n, redirect logic, welcome cookie, cookie banner"
```

---

## Task 5: Modify `caddy/Caddyfile`

**Files:**
- Modify: `caddy/Caddyfile` (insert new matchers between line 25 and line 27)

The new matchers go **after** the `@userSearch` handle block (line 25) and **before** the `reverse_proxy` block (line 27). They must be ordered: `@static` first (serves `/welcome` files), then `@root_not_welcomed` (redirects `/` to `/welcome`), then the existing `reverse_proxy` catch-all.

- [ ] **Step 1: Read the current Caddyfile to confirm line numbers**

```bash
sed -n '20,33p' caddy/Caddyfile
```

Expected output:
```
    # Share-by-link still works; only the "share with specific user" picker is affected.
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
}
```

- [ ] **Step 2: Insert the static handler and root redirect**

Replace the block from `handle @userSearch {` closing brace through the blank line before `reverse_proxy` with the new matchers inserted. The exact edit:

**Old string** (lines 23-27):
```
    handle @userSearch {
        respond "Forbidden" 403
    }

    reverse_proxy open-webui:8080 {
```

**New string:**
```
    handle @userSearch {
        respond "Forbidden" 403
    }

    # Static landing page at /welcome
    @static path /welcome /welcome/*
    handle @static {
        root * /srv/landing
        uri strip_prefix /welcome
        file_server
    }

    # Redirect root to /welcome for first-time visitors (no m3llm_welcome cookie)
    @root_not_welcomed {
        path /
        not header Cookie *m3llm_welcome*
    }
    redir @root_not_welcomed /welcome 302

    reverse_proxy open-webui:8080 {
```

- [ ] **Step 3: Verify the Caddyfile is valid**

```bash
docker run --rm -v "$(pwd)/caddy/Caddyfile:/etc/caddy/Caddyfile:ro" caddy:2-alpine caddy validate --config /etc/caddy/Caddyfile
```

Expected: `valid configuration` (no errors).

- [ ] **Step 4: Commit**

```bash
git add caddy/Caddyfile
git commit -m "feat(welcome): add Caddy static handler for /welcome + root redirect"
```

---

## Task 6: Modify `docker-compose.yml`

**Files:**
- Modify: `docker-compose.yml` (add volume mount to `caddy` service, after line 40)

- [ ] **Step 1: Read the current caddy volumes to confirm line numbers**

```bash
sed -n '35,42p' docker-compose.yml
```

Expected output:
```
    volumes:
      - ./caddy/Caddyfile:/etc/caddy/Caddyfile:ro
      - ./caddy/allowed-ips:/etc/caddy/allowed-ips:ro
      - caddy_data:/data
      - caddy_config:/config
      - /var/log/caddy:/var/log/caddy
    extra_hosts:
```

- [ ] **Step 2: Add the landing volume mount**

**Old string:**
```
      - /var/log/caddy:/var/log/caddy
    extra_hosts:
```

**New string:**
```
      - /var/log/caddy:/var/log/caddy
      - ./landing:/srv/landing:ro
    extra_hosts:
```

- [ ] **Step 3: Verify the docker-compose file is valid**

```bash
docker compose config --quiet
```

Expected: no output (valid), exit code 0.

- [ ] **Step 4: Commit**

```bash
git add docker-compose.yml
git commit -m "feat(welcome): mount landing/ directory into caddy container"
```

---

## Task 7: Local verification + deploy checklist

This task has no code to write — it's the verification gate before pushing to production.

- [ ] **Step 1: Verify all files are in place**

```bash
ls -la landing/ landing/assets/
```

Expected: `index.html` in `landing/`, and `app.css`, `app.js`, `favicon.ico`, `favicon.png`, `favicon.svg`, `m3llm-coffee.svg` in `landing/assets/`.

- [ ] **Step 2: Verify the Caddyfile diff**

```bash
git diff HEAD~2 -- caddy/Caddyfile
```

Expected: the `@static` + `@root_not_welcomed` blocks inserted before `reverse_proxy`.

- [ ] **Step 3: Verify the docker-compose diff**

```bash
git diff HEAD~1 -- docker-compose.yml
```

Expected: `./landing:/srv/landing:ro` added to caddy volumes.

- [ ] **Step 4: Push to main (triggers deploy)**

```bash
git push origin main
```

- [ ] **Step 5: Wait for deploy to complete**

```bash
gh run list --workflow=deploy.yml --limit 1 --json status,conclusion,headSha
```

Wait until `status` is `completed` and `conclusion` is `success`.

- [ ] **Step 6: Browser E2E test — welcome page loads**

Navigate to `https://m3llm.cafe/welcome`. Verify:
- Hero section visible (avatar + motto + input + 2 CTAs)
- No console errors
- Page is bilingual (default FR or AR based on browser language)

- [ ] **Step 7: Browser E2E test — language toggle**

Click the top-right "ع" button. Verify:
- All text swaps to Tunisian Arabic
- `dir` attribute on `<html>` changes to `rtl`
- Harmattan font loads (Arabic text renders in Harmattan)
- Button label changes to "FR"
- Click "FR" → everything swaps back to FR, `dir` → `ltr`

- [ ] **Step 8: Browser E2E test — redirects**

- Type in the hero input + press Enter → redirects to `https://m3llm.cafe/auth?tab=signup`
- Go back to `/welcome`, click "Créer un compte" → redirects to signup
- Go back, click "Se connecter" → redirects to login
- Click any capability card → redirects to signup
- Click any persona card → redirects to signup
- Click any prompt suggestion card → redirects to signup

- [ ] **Step 9: Browser E2E test — root redirect**

- Clear all cookies for `m3llm.cafe` (browser devtools → Application → Cookies)
- Navigate to `https://m3llm.cafe/` → should 302 redirect to `https://m3llm.cafe/welcome`
- Navigate to `https://m3llm.cafe/` again (cookie now set) → should load OWUI (auth page for unauthenticated)

- [ ] **Step 10: Browser E2E test — OWUI still works**

- Navigate to `https://m3llm.cafe/api/v1/models` → should proxy to OWUI (401 or JSON, not 404)
- Navigate to `https://m3llm.cafe/auth` → OWUI auth page loads normally

- [ ] **Step 11: Browser E2E test — mobile responsive**

- Set viewport to 375px width
- Verify: all sections stack vertically, grids collapse to 2-col, no horizontal scroll
- Verify: cookie banner is visible and dismissable

- [ ] **Step 12: Browser E2E test — dark mode**

- Toggle system preference to dark mode
- Verify: background dark, text light, primary button is Pale Oak (not Deep Mocha)
- Verify: value-props section (dark inversion) flips to light bg + dark text

- [ ] **Step 13: Final commit (if any fixes were needed during testing)**

```bash
git add -A
git commit -m "fix(welcome): post-deploy fixes from E2E testing"
git push origin main
```