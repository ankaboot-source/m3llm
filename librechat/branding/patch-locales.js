#!/usr/bin/env node
/*
 * m3llm wording patch for the built LibreChat client locale chunks.
 *
 * The login/signup screens must carry the m3llm identity exactly like the
 * OpenWebUI prod auth screens do (logo + wording). The CURRENT OWUI screens
 * (/auth?tab=login) carry NO heading text — only the logo above the form —
 * so patch-index.js blanks the heading at runtime; the heading values patched
 * here are neutral fallbacks matching the OWUI button copy. Labels use
 * metropolitan French ("E-mail", not the stock "Adresse courriel"), the Google
 * button and the account-toggle links mirror OpenWebUI's copy.
 *
 * Locales ship as JS chunks (en inlined in the entry chunk, one locale-<lng>
 * chunk per other language). This performs KEY-SCOPED value surgery:
 *   <key>:"<any stock value>"  ->  <key>:"<m3llm value>"
 * Key-scoping (not value-anchoring) is deliberate: stock translations drift
 * between upstream tags (v0.8.9-rc1 fr copy differs from main), while i18n keys
 * are the stable contract. Same-valued keys elsewhere (com_ui_settings_label_*)
 * stay untouched. Missing key = build failure (same philosophy as
 * patch-index.js): a silent no-op would ship off-brand copy.
 *
 * Usage: node patch-locales.js [assetsDir]   (default /app/client/dist/assets)
 */
const fs = require('fs');
const path = require('path');

const dir = process.argv[2] || '/app/client/dist/assets';

// [i18n key, m3llm/OpenWebUI-aligned value] — fr chunks and en chunk both
// carry these keys; each occurrence is rewritten in whichever chunk holds it.
const PAIRS = [
  // Headings: the current OpenWebUI auth screens show no heading text, so
  // patch-index.js blanks the h1 at runtime (the m3llm avatar is its
  // ::before). These neutral fallbacks match the OWUI button copy and never
  // resurface the rejected "…à m3llm" product-name wording.
  ['com_auth_welcome_back', 'Connexion', 'Sign in'],
  ['com_auth_create_account', 'Créer un compte', 'Create Account'],
  // metropolitan French label (OpenWebUI: "E-mail"), en shortened to match
  ['com_auth_email_address', 'E-mail', 'Email'],
  // account-toggle links mirror OpenWebUI copy
  ['com_auth_sign_up', 'Inscrivez-vous', 'Sign up'],
  ['com_auth_already_have_account', 'Avez-vous déjà un compte ?', 'Already have an account?'],
  ['com_auth_no_account', "Vous n'avez pas de compte ?", "Don't have an account?"],
  // Google button: OpenWebUI fr says "Continuer avec Google"
  ['com_auth_google_login', 'Continuer avec Google', 'Continue with Google'],
  // Divider word lowercase, like OpenWebUI ("ou" / "or"); the charte css
  // (m3llm.css §7) removes the stock uppercasing of the chip.
  ['com_auth_or', 'ou', 'or'],
  // Register screen: the e-mail label must match the login one (OpenWebUI
  // uses a single "E-mail" string for both screens).
  ['com_auth_email', 'E-mail', 'Email'],
  // Register name field: OWUI labels it "Nom d'utilisateur" (en "Name").
  ['com_auth_full_name', "Nom d'utilisateur", 'Name'],
  // Optional-username hint: "Identifiant" keeps it distinct from the name
  // label above; the en copy already says "(optional)".
  ['com_auth_username', 'Identifiant (facultatif)', 'Username (optional)'],
  // Register toggle link: OpenWebUI's "Sign in" (fr "Connexion"), not "Login".
  ['com_auth_login', 'Connexion', 'Sign in'],
];

function fail(msg) {
  console.error('patch-locales FATAL: ' + msg);
  process.exit(1);
}

if (!fs.existsSync(dir)) fail('assets dir not found: ' + dir);
const files = fs
  .readdirSync(dir)
  .filter((f) => f.endsWith('.js'))
  .map((f) => path.join(dir, f));
if (!files.length) fail('no .js chunks in ' + dir);

// Build-time anchors for the runtime auth-copy patch (patch-index.js) and the
// charte auth selectors (m3llm.css): both key on the `/oauth/` social-button
// href and on the `w-authPageWidth` tailwind token class (the built DOM has
// no #login-button/#google ids). CSS/DOM patches cannot fail loudly
// at runtime, so the build fails here if an upstream bump moves them.
for (const anchor of ['/oauth/', 'w-authPageWidth', 'px-3 text-xs', 'prompt-textarea']) {
  const hit = files.some((f) => fs.readFileSync(f, 'utf8').includes(anchor));
  if (!hit) fail('auth anchor not found in any chunk: ' + anchor);
}

// Chunk language routing: locale-fr.*.js = fr; any other locale-<lng>.*.js is
// SKIPPED (de/es/... keep their stock copy); a non-locale chunk holding the key
// is the en payload (inlined in the entry or vendor chunk by rolldown).
// rc1 serializes translation values as backtick template literals
// (com_auth_welcome_back:`Welcome back`); other builds may use " or '.
// Accept all three delimiters, always rewrite with backticks (no value
// contains a backtick or ${).
for (const [key, frV, enV] of PAIRS) {
  const re = new RegExp(key + '\\s*:\\s*(?:`([^`]*)`|"([^"]*)"|\'([^\']*)\')', 'g');
  let hits = 0;
  for (const f of files) {
    const base = path.basename(f);
    if (base.startsWith('locale-') && !base.startsWith('locale-fr')) continue;
    let src = fs.readFileSync(f, 'utf8');
    const isFr = base.startsWith('locale-fr');
    const newV = isFr ? frV : enV;
    const direct = src.match(re);
    if (direct) {
      fs.writeFileSync(
        f,
        src.replace(re, (m, b, d, s) => {
          const oldV = b !== undefined ? b : d !== undefined ? d : s;
          hits++;
          console.log(`patch-locales: ${base} ${key} "${oldV}" -> "${newV}"`);
          return key + ':`' + newV + '`';
        }),
      );
      continue;
    }
    // Lazy-getter indirection (rc1 locale chunks): key:()=>Var with the value
    // bound elsewhere as Var=`...` / Var="..." — resolve then patch the def.
    const thunk = src.match(new RegExp(key + '\\s*:\\s*\\(\\)\\s*=>\\s*([A-Za-z0-9_$]+)'));
    if (!thunk) continue;
    const varName = thunk[1].replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
    const reDef = new RegExp(
      '(^|[,;{}\\s])' + varName + '\\s*=\\s*(?:`([^`]*)`|"([^"]*)"|\'([^\']*)\')',
      'g',
    );
    let local = 0;
    src = src.replace(reDef, (m, pre, b, d, s) => {
      const oldV = b !== undefined ? b : d !== undefined ? d : s;
      local++;
      console.log(`patch-locales: ${base} ${key} (via ${thunk[1]}) "${oldV}" -> "${newV}"`);
      return pre + thunk[1] + '=`' + newV + '`';
    });
    if (local) {
      fs.writeFileSync(f, src);
      hits += local;
    }
  }
  if (!hits) fail(`key not found in any chunk: ${key}`);
}
// Cache-bust the fr locale chunk import inside the entry chunk: stale
// URL-keyed caches (incident 2026-11-07) must not be able to serve a previous
// build's fr strings. Same build-epoch idea as patch-index.js.
const epoch = Date.now();
let busted = 0;
for (const f of files) {
  const base = path.basename(f);
  if (base.startsWith('locale-')) continue;
  const src = fs.readFileSync(f, 'utf8');
  const re = /(locale-fr\.[A-Za-z0-9._-]+\.js)(\?[^'"`]*)?/g;
  if (!re.test(src)) continue;
  re.lastIndex = 0;
  fs.writeFileSync(f, src.replace(re, (m, p) => p + '?v=' + epoch));
  busted++;
  console.log(`patch-locales: cache-busted locale-fr import in ${base} (v=${epoch})`);
}
if (!busted) fail('no locale-fr chunk import found in any non-locale chunk');
console.log('patch-locales: OK (' + PAIRS.length + ' keys)');
