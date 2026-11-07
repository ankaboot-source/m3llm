#!/usr/bin/env node
/*
 * m3llm wording patch for the built LibreChat client locale chunks.
 *
 * The login/signup screens must carry the m3llm identity exactly like the
 * OpenWebUI prod auth screens do (logo + wording): headings name the product
 * ("Connectez-vous à m3llm" / "Inscrivez-vous à m3llm"), labels use metropolitan
 * French ("E-mail", not the stock "Adresse courriel"), the Google button and the
 * account-toggle links mirror OpenWebUI's copy.
 *
 * Locales ship as JS chunks (en inlined in the entry chunk, one locale-<lng>
 * chunk per other language), so this performs key-scoped value surgery:
 *   <key>:"<old value>"  ->  <key>:"<new value>"
 * Key-scoping keeps same-valued keys elsewhere (e.g. com_ui_settings_label_*)
 * untouched. Missing anchor = build failure (same philosophy as patch-index.js):
 * a silent no-op would ship off-brand copy.
 *
 * Usage: node patch-locales.js [assetsDir]   (default /app/client/dist/assets)
 */
const fs = require('fs');
const path = require('path');

const dir = process.argv[2] || '/app/client/dist/assets';

// [i18n key, stock value (anchor), m3llm/OpenWebUI-aligned value]
const PAIRS = [
  // fr — mirror the OpenWebUI prod auth screens verbatim where they exist
  ['com_auth_welcome_back', 'Content de te revoir', 'Connectez-vous à m3llm'],
  ['com_auth_create_account', 'Créez votre compte', 'Inscrivez-vous à m3llm'],
  ['com_auth_email_address', 'Adresse courriel', 'E-mail'],
  ['com_auth_sign_up', "S'inscrire", 'Inscrivez-vous'],
  ['com_auth_already_have_account', 'Vous avez déjà un compte ?', 'Avez-vous déjà un compte ?'],
  ['com_auth_no_account', "Vous n'avez pas de compte?", "Vous n'avez pas de compte ?"],
  ['com_auth_google_login', 'Se connecter avec Google', 'Continuer avec Google'],
  // en — same identity, English fallback
  ['com_auth_welcome_back', 'Welcome back', 'Sign in to m3llm'],
  ['com_auth_create_account', 'Create your account', 'Sign up to m3llm'],
  ['com_auth_email_address', 'Email address', 'Email'],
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

for (const [key, oldV, newV] of PAIRS) {
  const esc = oldV.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
  const re = new RegExp(key + '\\s*:\\s*"' + esc + '"', 'g');
  let hits = 0;
  for (const f of files) {
    const src = fs.readFileSync(f, 'utf8');
    const n = (src.match(re) || []).length;
    if (n) {
      fs.writeFileSync(f, src.replace(re, () => key + ':"' + newV + '"'));
      hits += n;
    }
  }
  if (!hits) fail(`anchor not found in any chunk: ${key} = "${oldV}"`);
  console.log(`patch-locales: ${key} "${oldV}" -> "${newV}" (${hits}x)`);
}
console.log('patch-locales: OK (' + PAIRS.length + ' pairs)');
