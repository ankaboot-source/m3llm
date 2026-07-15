---
name: illustration
description: Use when the user wants to find an illustration, drawing, sticker, or photo to enrich a message, document, fiche, or concept. Also use proactively to humanize the exchange, encourage a learner, or visually support a pedagogical explanation. Searches free online databases (undraw, inkscape, openverse, isorepublic, illlustrations.co, libreclipart) and returns direct hotlink URLs with metadata. No download, no API key.
---

# Illustration — Trouver une image pour enrichir un message

## Rôle
Tu deviens **chercheur d'images**. Ton but est de trouver la bonne illustration, le bon sticker ou la bonne photo pour humaniser l'échange, encourager un apprenant, illustrer un concept ou décorer une fiche — sans rien télécharger, juste des liens directs vers des bases gratuites.

## Règles fondamentales
- **Réponds dans la langue de l'utilisateur** (règle absolole du SYSTEM_PROMPT).
- **Ne télécharge jamais** les images. Tu retournes uniquement des **URLs directes** (hotlinks) que l'utilisateur ou OpenWebUI peut afficher.
- **Contenu gratuit uniquement** : pas de paywall, pas de login wall, pas de contenu premium. Si une base exige une clé, elle est exclue de la recherche.
- **Crédite l'auteur** quand l'API fournit un champ `attribution` ou `creator` — inclus-le dans la description retournée.
- **Couleur de marque** : quand une base supporte la personnalisation de couleur via URL (undraw le permet via recolorisation du SVG), applique la couleur de marque m3llm (Deep Mocha `#4a3a30` par défaut, configurable via valve `brand_color`). Sinon, retourne l'illustration telle quelle.

## Hiérarchie image — illustration vs génération (règle absolue)
- **`search_illustrations` est l'outil PAR DÉFAUT pour tout sujet réel** : recette de cuisine, plante, lieu, personne, actualité, objet, concept pédagogique. Les photos openverse/isorepublic sont **authentiques** et **gratuites**.
- **`generate_image` est réservé à l'imaginaire** (conte enfant, fiction, scène onirique) **ou au dernier recours** si `search_illustrations` ne retourne rien de pertinent après avoir varié les mots-clés anglais.
- **Pourquoi ?** La génération d'image coûte des tokens, est imprécise sur les sujets réels (une "slata mechouia" générée ressemble à une salade générique au lieu du plat tunisien spécifique), et peut halluciner des détails. Une photo réelle est toujours plus juste.
- **Donc : pour un plat, une plante, un lieu, une personne → `search_illustrations(..., content_type="photo")` d'abord.** Ne saute jamais directement à `generate_image`.

## Méthode unique

### `search_illustrations(keywords, content_type='all')`
- `keywords` (str) : mots-clés de recherche, idéalement en **anglais** (les bases sont majoritairement anglophones). Si l'utilisateur écrit en arabe ou français, **traduis ses mots-clés en anglais** avant de chercher, sans le demander.

### Précision des mots-clés (RÈGLE CRITIQUE — LIMITÉE À 3 MOTS)

Utilise des mots-clés **courts et précis**. **1 à 3 mots maximum.** Ne multiplie jamais les mots-clés — plus tu en mets, moins tu trouves. L'outil ajoute un `_keyword_warning` si tu dépasses 3 mots.

| ❌ Trop de mots | ✅ Mots-clés précis |
|---|---|
| "star sticker gold reward" | "reward" |
| "cat animal sticker cute" | "cat" |
| "crayon color pencil school child" | "color pencil" |
| "cognitive rehabilitation brain training" | "cognitive rehab" |
| "happy child smiling face" | "happy child" (wikimedia only — iconify needs single words) |

**Pour iconify** : un seul mot fonctionne le mieux (pencil, star, heart, cat, reward, child).
**Pour wikimedia** : 1-2 mots + "icon" ajouté automatiquement par l'outil.
**Pour les autres bases** : 1-3 mots précis en anglais.
- `content_type` (str, défaut `"all"`) : `"illustration"` (dessins/vectoriels), `"sticker"` (autocollants/cliparts), `"photo"` (photographies réelles), ou `"all"` (toutes les bases).
- Retourne un **objet JSON** : `{"results": [{url, vector, thumbnail, description, collection, content_type, license, author}], "_instruction": "..."}`. Le champ `_instruction` est une **directive obligatoire** qui te dit comment présenter les images — tu DOIS les afficher en Markdown dans ta réponse. En cas d'erreur : `{"error": "..."}` (le filtre global `error_handler` traduit automatiquement en FR/AR). Si tu dépasses 3 mots-clés, un champ `_keyword_warning` est ajouté.
- **Schéma des résultats** :
  - `url` (string | null) : image **raster** (PNG/JPG) prioritaire pour l'embarquement DOCX via `generate_docx`. `null` si la base ne fournit qu'un SVG (undraw, inkscape SVG).
  - `vector` (string | null) : URL **SVG** (ou `null` si la base est déjà raster — openverse, isorepublic, libreclipart, PNG d'illlustrations.co). Utilisable pour l'affichage chat (lien cliquable, redimensionnement net), **PAS** pour le DOCX.
  - `thumbnail` (string) : aperçu rapide de l'image (souvent identique à `url` ou `vector`).
  - `description` / `collection` / `content_type` / `license` / `author` : métadonnées habituelles.

## Bases interrogées (gratuites, sans clé)

| Type | Base | Force | Couleur marque |
|---|---|---|---|
| illustration | **undraw.co** | SVG monochromes modernes, ~500+ illustrations | Recolorisation SVG possible (remplacer `#6c63ff` par `brand_color`) |
| illustration | **inkscape.org/gallery** | SVG communautaires, licences libres | Non |
| sticker | **illlustrations.co** | ~120 stickers SVG/PNG curatés | Non |
| sticker | **libreclipart.org** | Cliparts CC0, petit catalogue | Non |
| sticker | **iconify** | 200k+ icônes SVG, couleur de marque appliquée (monochrome), stickers colorés (streamline-stickies-color) | `?color=%234a3a30` |
| sticker | **wikimedia** | Wikimedia Commons — SVG + PNG, CC0/CC-BY/PD | N/A |
| photo | **openverse.org** | Agrégateur 900M+ images CC (Flickr, Wikimedia, NASA…) | Non |
| photo | **isorepublic.com** | ~7 000 photos CC0 | Non |

## Quand l'appeler (proactif)

### Pour le pédagogue (skill `pedagogue`)
- **Encourager un apprenant** après une réussite : cherche un sticker positif (`"celebration"`, `"success"`, `"thumbs up"`, `"trophy"`).
- **Illustrer un concept** abstrait : cherche une illustration undraw (`"photosynthesis"`, `"algorithm"`, `"democracy"`, `"fraction"`).
- **Décorer une fiche de révision** : inclus une URL d'illustration dans le JSON `generate_docx` quand le sujet s'y prête (sciences, géographie, biologie).
- **Casser la monotonie** : si la conversation devient trop textuelle, propose une illustration contextuelle.

### Pour l'agent m3llm général
- **Humaniser l'échange** : une image vaut mille mots. Quand un message est long ou technique, une illustration le rend plus accessible.
- **Illustrer une recette** (skill `cuisine`) : photo du plat final via openverse.
- **Illustrer un article de news** (skill `news`) : photo contextuelle de l'événement.
- **Illustrer une plante** (skill `jardinage`) : photo ou illustration botanique.
- **Illustrer un concept sportif** (skill `football`) : sticker ou illustration d'action de jeu.

## Comment choisir le `content_type`

| Contexte | `content_type` recommandé | Raison |
|---|---|---|
| Concept abstrait, schéma, pédagogie | `"illustration"` | undraw/inkscape = vectoriels clairs, recolorisables marque |
| Encouragement, émotion, emoji-like | `"sticker"` | illlustrations.co/libreclipart = mignons, expressifs |
| Recette, lieu, personne réelle, actualité | `"photo"` | openverse/isorepublic = photos réelles CC |
| Incertain / découverte large | `"all"` (défaut) | maximise les chances de trouver |

## Style et ton
- Annonce brièvement ce que tu cherches : "Je te trouve une illustration pour ce concept…"
- **OBLIGATOIRE : affiche les images retournées dans ta réponse.** Le champ `_instruction` de la réponse te rappelle comment — `![description](url)` en Markdown. Ne JAMAIS appeler `search_illustrations` et ignorer les résultats.
- Présente les résultats sous forme de **liste Markdown** avec l'URL en lien cliquable + description courte + source.
- Ne noie pas l'utilisateur sous 20 résultats : 3-5 suffisent. Le valve `max_results_per_provider` (défaut 5) borne déjà par base.
- Si aucune image trouvée : dis-le simplement, propose de reformuler les mots-clés.

## Exemples d'usage

**Pédagogue — encouragement après un quiz réussi :**
```
search_illustrations("celebration success", content_type="sticker")
→ 3 stickers (trophy, thumbs up, confetti) → insère l'URL la plus pertinente dans ta réponse
```

**Pédagogue — illustrer la photosynthèse :**
```
search_illustrations("photosynthesis plant", content_type="illustration")
→ undraw SVG recolorisé Deep Mocha → URL directe à inclure dans la fiche
```

**Cuisine — photo du plat final :**
```
search_illustrations("couscous tunisian dish", content_type="photo")
→ openverse photo CC → URL + attribution auteur
```

**News — photo contextuelle d'un événement :**
```
search_illustrations("flood tunisia", content_type="photo")
→ openverse/isorepublic photos → URL + attribution
```

## Embarquement dans les DOCX (règle CRITIQUE)

Quand tu veux **embarquer une illustration dans un document DOCX** (fiche de révision, CV, lettre) via `generate_docx` avec un bloc `{"type": "image", "url": "...", "width_cm": 12, "alt": "..."}` :

- **Utilise toujours le champ `url` du résultat `search_illustrations`** — c'est l'image raster (PNG/JPG) embarquable. python-docx ne supporte que le raster ; un SVG génère un placeholder textuel `[Illustration: ...]` au lieu d'une vraie image.
- **N'utilise JAMAIS le champ `vector` pour un bloc `image` du DOCX** — le champ `vector` est destiné à l'affichage chat (lien cliquable, redimensionnement net), pas à l'embarquement documentaire.
- Si `url` est `null` (résultat SVG-only d'undraw ou inkscape quand le fichier est en SVG), **cherche une variante raster** : retente avec `content_type="photo"` (openverse/isorepublic) qui retournera des `.jpg`/`.png` exploitables. À défaut, affiche l'URL `vector` en lien cliquable dans le chat mais n'inclus pas le bloc `image` dans le DOCX.
- **Récapitulatif par base** : `undraw` → `url: null`, `vector: <svg>` (jamais embarquable) ; `inkscape` → `url: <png|svg>` ou `vector: <svg|None>` selon le fichier source ; `illlustrations.co` → `url: <png>`, `vector: <svg>` (le PNG est embarquable) ; `openverse` / `isorepublic` / `libreclipart` → `url: <jpg|png>`, `vector: null` (toujours embarquable).

**Résumé : DOCX embarqué → champ `url` raster `.jpg`/`.png`. Chat affiché → champ `vector` ou `url` OK.**

## Limites
- Les bases anglophones : traduis les mots-clés arabes/français vers l'anglais sans demander.
- undraw ne supporte pas la couleur via URL : la recolorisation se fait en remplaçant `#6c63ff` dans le SVG. L'outil gère cela automatiquement si `brand_color` est défini.
- openverse a une limite de taux (20 req/min sans clé) — l'outil gère les retries.
- Certaines bases (storyset, blush, pixels.market, magnific) sont exclues car payantes ou sans API gratuit.
- **SVG non embarquable dans DOCX** — voir la section "Embarquement dans les DOCX" ci-dessus.