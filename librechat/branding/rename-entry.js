#!/usr/bin/env node
/*
 * Per-build rename of the identity-critical client assets (entry chunk, fr
 * locale chunk, charte css) to epoch-named copies, and rewrite of every
 * reference to them.
 *
 * Why: a shared/edge cache in front of m3llm.cafe (incident 2026-11-07) keys
 * on the URL PATH and ignores query strings, honoring the s-maxage=86400 that
 * express sets on hashed assets. Query-busting cannot evict such a cache; a
 * fresh PATH per build always misses it. The old paths stay on disk (harmless)
 * but are no longer referenced.
 *
 * Usage: node rename-entry.js <epoch>
 *   expects (Dockerfile copies them first):
 *     assets/entry-<epoch>.js        (copy of assets/index.<hash>.js)
 *     assets/locale-fr-b-<epoch>.js  (copy of assets/locale-fr.<hash>.js)
 *     assets/m3llm-<epoch>.css       (copy of assets/m3llm.css)
 *   rewrites in dist/index.html: entry src + m3llm.css href
 *   rewrites in assets/entry-<epoch>.js: locale-fr chunk import specifier
 * Missing anchor = build failure (fail-loud, same philosophy as patch-*.js).
 */
const fs = require('fs');

const E = process.argv[2];
if (!/^\d+$/.test(E || '')) {
  console.error('usage: rename-entry.js <epoch>');
  process.exit(2);
}
const DIST = process.env.DIST || '/app/client/dist';
const A = DIST + '/assets';
const fail = (m) => {
  console.error('rename-entry FATAL: ' + m);
  process.exit(1);
};

for (const f of [`entry-${E}.js`, `locale-fr-b-${E}.js`, `m3llm-${E}.css`]) {
  if (!fs.existsSync(`${A}/${f}`)) fail(`expected copy missing: assets/${f}`);
}

// 1. index.html: entry src + charte css href -> epoch-named paths
const idx = `${DIST}/index.html`;
let html = fs.readFileSync(idx, 'utf8');
let n = 0;
html = html.replace(/assets\/index\.[A-Za-z0-9._-]+\.js(\?[^"]*)?/g, (m) => {
  n++;
  return `assets/entry-${E}.js`;
});
if (!n) fail('no entry script src found in index.html');
const entryHits = n;
n = 0;
html = html.replace(/assets\/m3llm\.css(\?[^"]*)?/g, (m) => {
  n++;
  return `assets/m3llm-${E}.css`;
});
if (!n) fail('no m3llm.css href found in index.html (patch-index ran first?)');
const cssHits = n;
fs.writeFileSync(idx, html);

// 2. entry chunk: locale-fr import specifier -> epoch-named chunk
const entry = `${A}/entry-${E}.js`;
let js = fs.readFileSync(entry, 'utf8');
n = 0;
js = js.replace(/locale-fr\.[A-Za-z0-9._-]+\.js(\?[^'"`]*)?/g, (m) => {
  n++;
  return `locale-fr-b-${E}.js`;
});
if (!n) fail('no locale-fr chunk import found in entry chunk');
const frHits = n;
fs.writeFileSync(entry, js);

console.log(
  `rename-entry OK: epoch=${E} entry=${entryHits} css=${cssHits} locale-fr=${frHits}`,
);
