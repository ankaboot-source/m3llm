# Test Cases — FAQ Architecture Entry (issue #199)

## Scope
Add a new FAQ entry "Comment avez-vous construit m3llm ?" describing the OpenSource architecture of m3llm, in French + Tunisian-Arabic, to `landing/src/i18n/content.ts` `faqEntries`. Generalize `ObfuscatedEmail` to also obfuscate `contact@ankaboot.io`.

## Test IDs

### TC-FAQ-001 — New entry present and bilingual
- **Given** `faqEntries` in `landing/src/i18n/content.ts`
- **When** the array is inspected
- **Then** it contains a new entry with:
  - `qFr`: "Comment avez-vous construit m3llm ?"
  - `qAr`: a Tunisian-Arabic equivalent
  - `aFr` mentions: nomad hackathon in Rtiba forest, OpenWebUI > LiteLLM, RAG docling, local arabophone STT, Supabase, security layer, Oxahost Tunisia, OpenSource, no Google/Apple/Facebook/Microsoft, no specific model provider dependency, ankaboot.io org offer, `contact@ankaboot.io`
  - `aAr` mirrors `aFr` in Tunisian dialect
- **And** the entry does NOT name any specific model provider/model.

### TC-FAQ-002 — No forbidden vendor names
- **Given** the new entry's `aFr` and `aAr`
- **When** scanned for the tokens `Google`, `Apple`, `Facebook`, `Microsoft`
- **Then** they appear ONLY in the negation clause ("pas de Google, Apple, Facebook ni Microsoft"), never as a dependency.

### TC-FAQ-003 — Build passes
- **Given** the landing project
- **When** `npm run build` is run
- **Then** it completes without TypeScript/compile errors.

### TC-FAQ-004 — Email obfuscation extended
- **Given** `ObfuscatedEmail` component
- **When** rendered with `email="contact@ankaboot.io"` prop
- **Then** the plain email does not appear in the pre-rendered (SSR) HTML output; it is decoded client-side only.
- **And** the default (no prop) still renders `aslema@m3llm.cafe`.

### TC-FAQ-005 — renderAnswer handles both emails
- **Given** `FAQ.tsx` `renderAnswer`
- **When** an answer text contains `contact@ankaboot.io`
- **Then** it is replaced by an `<ObfuscatedEmail email="contact@ankaboot.io" />` instance, not rendered as plain text.

## Verification
- `npm run build` (TypeScript compile + Astro build) is the project's verification gate. No JS unit-test runner is configured for the landing.
- Manual: `grep` the built HTML to confirm `contact@ankaboot.io` does not appear in `dist/` static output.