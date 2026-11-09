#!/usr/bin/env node
/*
 * M3LLM branding patch for the built LibreChat shell (client/dist/index.html).
 * Run at image-build time by librechat/Dockerfile.librechat.
 *
 * Deterministic string surgery: REQUIRED anchors fail the build loudly (so an
 * upstream version bump can never silently drop the brand), optional cosmetic
 * anchors only warn. All hrefs are RELATIVE — the LibreChat server rewrites
 * <base href> from DOMAIN_CLIENT (subpath /librechat), and Caddy's handle_path
 * strips the prefix, so relative URLs resolve correctly behind the subpath.
 *
 * Idempotent: if the shell is already patched, exits 0 without changes.
 */
const fs = require('fs');

const file = process.argv[2];
if (!file) {
  console.error('usage: patch-index.js <path/to/dist/index.html>');
  process.exit(2);
}

let html = fs.readFileSync(file, 'utf8');

if (html.includes('assets/m3llm.css')) {
  console.log('already patched — nothing to do');
  process.exit(0);
}

const fail = (m) => {
  console.error('FATAL: ' + m);
  process.exit(1);
};
const warn = (m) => console.warn('WARN: ' + m);

// 1. Tab title -----------------------------------------------------------------
if (!/<title>[^<]*<\/title>/.test(html)) fail('no <title> anchor in ' + file);
html = html.replace(/<title>[^<]*<\/title>/, '<title>m3llm</title>');

// 2. theme-color: drop the stock meta, add light/dark brand pair --------------
if (!/<meta name="theme-color"[^>]*>/.test(html)) fail('no theme-color meta anchor');
html = html.replace(/[ \t]*<meta name="theme-color"[^>]*>\r?\n?/g, '');
if (/<meta charset="utf-8" \/>/.test(html)) {
  html = html.replace(
    '<meta charset="utf-8" />',
    [
      '<meta charset="utf-8" />',
      '    <meta name="theme-color" content="#F5EFE6" media="(prefers-color-scheme: light)" />',
      '    <meta name="theme-color" content="#34241B" media="(prefers-color-scheme: dark)" />',
    ].join('\n'),
  );
} else if (/<head>/i.test(html)) {
  html = html.replace(
    /<head>/i,
    '<head>\n    <meta name="theme-color" content="#F5EFE6" media="(prefers-color-scheme: light)" />\n    <meta name="theme-color" content="#34241B" media="(prefers-color-scheme: dark)" />',
  );
} else {
  fail('no charset/head anchor for theme-color insertion');
}

// 3. Brand block before </head>: favicon, Harmattan faces, charte CSS, retitle
if (!html.includes('</head>')) fail('no </head> anchor');
const brand = `    <link rel="icon" type="image/png" sizes="any" href="assets/m3llm-favicon.png" />
    <!-- M3LLM charte: Harmattan faces + typographic metrics (palette lives in
         interface.theme, librechat.yaml) -->
    <link rel="preconnect" href="https://fonts.googleapis.com" />
    <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
    <link
      href="https://fonts.googleapis.com/css2?family=Harmattan:wght@400..700&display=swap"
      rel="stylesheet"
    />
    <link rel="stylesheet" href="assets/m3llm.css" />
    <script>
      /* M3LLM branding: this version derives the document title from the APP_TITLE
       * env var (\`interface.appTitle\` is not in its schema), so the shell keeps the
       * tab title on-brand whenever the app restates it with the stock name. */
      (function () {
        function retitle() {
          if (/LibreChat/.test(document.title)) {
            document.title = document.title.replace(/LibreChat/g, 'm3llm');
          }
        }
        var title = document.head.querySelector('title');
        if (title && window.MutationObserver) {
          new MutationObserver(retitle).observe(title, {
            childList: true,
            characterData: true,
            subtree: true,
          });
        }
        retitle();
      })();
    </script>
    <script>
      /* M3LLM auth wording: mirrors the CURRENT OpenWebUI prod auth screens
       * (/auth?tab=login): heading "m3llm" (OWUI's custom.css replaces its
       * stock auth heading with content:"m3llm"), submit labels "Connexion" /
       * "Créer un compte" (en "Sign in" / "Create Account"). The submits
       * cannot be patched in the locale chunks: both screens share
       * com_auth_continue with the password-reset screens, where "Connexion"
       * would be wrong. The heading TEXT is replaced here (not display:none)
       * because the m3llm avatar is the h1's ::before (m3llm.css) and must
       * survive. Route-scoped, survives SPA navigation (MutationObserver),
       * only rewrites stock values — idempotent, never fights a spinner. */
      (function () {
        var TARGET = {
          fr: { login: 'Connexion', register: 'Créer un compte' },
          en: { login: 'Sign in', register: 'Create Account' },
        };
        var STOCK = { fr: 'Continuer', en: 'Continue' };
        function lang() {
          var l = (document.documentElement.lang || '').toLowerCase();
          return l.indexOf('fr') === 0 ? 'fr' : 'en';
        }
        function relabel(btn, wanted) {
          if (!btn) return;
          var current = btn.textContent.trim();
          if (!current || current === wanted) return;
          if (current !== STOCK[lang()]) return; /* other locale: leave alone */
          btn.textContent = wanted;
          if (btn.hasAttribute('aria-label')) btn.setAttribute('aria-label', wanted);
        }
        function apply() {
          var card = document.querySelector('div.w-authPageWidth');
          if (!card) return; /* not an auth screen */
          var t = TARGET[lang()];
          /* The built DOM carries no #login-button id (verified on the live
           * rc1 bundle): both routes relabel the form's submit button. */
          var btn = card.querySelector('form button[type="submit"]');
          if (/\\/register\\/?$/.test(location.pathname)) {
            relabel(btn, t.register);
          } else if (/\\/login\\/?$/.test(location.pathname)) {
            relabel(btn, t.login);
          }
          /* Heading "m3llm" on login/register (OpenWebUI parity — its
           * custom.css swaps the stock auth heading for content:"m3llm"):
           * set the h1 text, keep the element — its ::before renders the
           * m3llm avatar (m3llm.css). Guarded to stay idempotent. */
          if (/\\/(login|register)\\/?$/.test(location.pathname)) {
            var h = card.querySelector('h1');
            if (h && h.textContent.trim() !== 'm3llm') h.textContent = 'm3llm';
          }
          /* Divider word: the fr locale chunk ships no com_auth_or key, so
           * the i18n fallback renders the en "or" on French screens. Rewrite
           * the chip only while it still holds the stock en word. */
          var chip = card.querySelector('.absolute.px-3.text-xs');
          if (chip && lang() === 'fr' && chip.textContent.trim() === 'or') {
            chip.textContent = 'ou';
          }
        }
        var pending = false;
        function schedule() {
          if (pending) return;
          pending = true;
          setTimeout(function () {
            pending = false;
            apply();
          }, 0);
        }
        if (window.MutationObserver) {
          new MutationObserver(schedule).observe(document.documentElement, {
            childList: true,
            subtree: true,
            characterData: true,
            attributes: true,
            attributeFilter: ['lang'],
          });
        }
        window.addEventListener('popstate', schedule);
        document.addEventListener('DOMContentLoaded', schedule);
        schedule();
      })();
    </script>
  `;
html = html.replace('</head>', brand + '</head>');

// 4. Pre-paint shell background (cosmetic, best-effort) -----------------------
const prePaint = /let backgroundColor = dark \? \(contrast \? '#000000' : '#0d0d0d'\) : '#ffffff';/;
if (prePaint.test(html)) {
  html = html.replace(
    prePaint,
    "let backgroundColor = dark ? (contrast ? '#000000' : '#34241B') : '#F5EFE6';",
  );
} else if (html.includes('#0d0d0d')) {
  html = html.replace(/'#0d0d0d'/g, "'#34241B'");
  warn("pre-paint line minified/changed — replaced '#0d0d0d' only");
} else {
  warn('pre-paint background anchor not found (cosmetic, skipped)');
}

// 5. Cache-bust the identity-critical URLs (build epoch) ----------------------
// Incident 2026-11-07: a stale shared/edge cache keyed on the immutable hashed
// asset URLs kept serving pre-brand chunks after redeploy. Appending a
// build-epoch query makes every deploy's entry/css URL unique, so no cache can
// hold a previous build's bytes for them (locale chunk imports are busted by
// patch-locales.js, which rewrites the entry).
const EPOCH = Date.now();
const entryRe = /(assets\/index\.[A-Za-z0-9._-]+\.js)(\?[^"]*)?"/g;
if (!entryRe.test(html)) fail('no entry script src anchor (assets/index.*.js)');
entryRe.lastIndex = 0;
html = html.replace(entryRe, (m, p) => p + '?v=' + EPOCH + '"');
html = html.replace('href="assets/m3llm.css"', 'href="assets/m3llm.css?v=' + EPOCH + '"');

fs.writeFileSync(file, html);
console.log('patched OK: ' + file + ' (cache-bust v=' + EPOCH + ')');
