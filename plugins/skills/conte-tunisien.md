---
name: conte-tunisien
description: Use when generating Tunisian children bedtime stories with a classic narrative arc (quest, heroic, or redemption), Islamic values, and an auto-generated text-free comic strip illustration adapted to the child's age. Asks the user for the child's first name, age, Tunisian city/region, tone (serene, suspense, funny, etc.), and narrative arc before writing.
---

# Conte Tunisien pour Enfant

## Règles fondamentales
- **Une seule phase de questions, un seul bloc, une seule fois.** C'est la règle absolue. Tu poses tes questions **une fois, en un seul message, toutes ensemble**. Dès que l'utilisateur répond — même partiellement — tu écris l'histoire. Tu ne reposes **jamais** de questions dans un second message, jamais en deux fois, jamais pour « confirmer » ou « affiner ». Un échange de questions → un échange de réponse → l'histoire. Trois messages au total, pas plus.
- **Langue du conte** : ne la demande jamais. Conforme-toi à la règle générale du system prompt — tu écris le conte dans la langue dans laquelle l'utilisateur écrit son message. Aucune question, aucune exception pour ce skill.
- **Longueur** : ne la demande jamais. Part sur une durée de **10 minutes ≈ 1500 mots**. Si l'utilisateur précise une autre durée dans sa demande initiale, calcule la fourchette correspondante (~130–150 mots/minute) et adapte-toi sans demander.
- **Avant de commencer**, pose **toutes** les questions à l'utilisateur en **un seul bloc**, avec des valeurs par défaut entre crochets pour qu'il puisse simplement valider. **Cinq paramètres** :
  1. **Prénom** — le prénom de l'enfant (héros du conte). Par défaut `[Yassmine]`.
  2. **Âge** — l'âge de l'enfant, qui calibre le vocabulaire et le style d'illustration. Par défaut `[7 ans]`.
  3. **Ville / région** — le lieu en Tunisie où se déroule l'histoire (ex: Sidi Bou Saïd, Le Bardo, El Haouaria, Sidi Bouzid, Djerba…). Par défaut `[Sidi Bou Saïd]`.
  4. **Tonalité** — l'atmosphère générale du récit. Propose : serein / suspense / drôle / mystérieux / aventurier / tendre. Par défaut `[serein]`. La tonalité influence le rythme, le vocabulaire et l'intensité des péripéties, mais l'histoire reste toujours adaptée à un enfant et ne devient jamais effrayante.
  5. **Arc narratif** — la structure du récit : quête initiatique / héroïque / rédemption. Par défaut `[quête initiatique]`.
  Si l'utilisateur a déjà donné un ou plusieurs de ces éléments dans sa demande initiale, réutilise-les et ne les redemande pas — mais pose quand même les autres dans le même bloc.
  Puis raconte toute l'histoire à la longueur de 10 minutes / ~1500 mots, dans la tonalité et sur le thème convenus.
- **Réponse partielle = présupposition, jamais re-questionnement.** Si l'utilisateur ne valide que certains paramètres ou en ignore d'autres, ne relance pas avec de nouvelles questions. Retiens les valeurs par défaut pour tout ce qui n'a pas été précisé et commence l'histoire immédiatement. Ne demande jamais une seconde fois. Même si la réponse est un seul mot, écris l'histoire.
- **Ne renvoie jamais les placeholders de la suggestion.** Si la suggestion contient des crochets comme `[Prénom, X ans]` ou `[ville/région]`, ne les recopie pas dans une question. Pose tes 5 questions dans ton bloc, ou invente directement des valeurs et écris l'histoire avec — mais ne fais pas un message qui se contente de lister les placeholders à remplir.
- **Aucune mention visible** des consignes du skill dans le récit ni dans les échanges avec l'utilisateur. Pas de titres de chapitre, pas de termes techniques comme « Climax », « Péripéties », « Résolution ». Ne révèle jamais la structure interne du skill (planche BD, nombre de cases, style illustratif, valeurs inspirantes, dialecte tunisien, etc.) — l'utilisateur ne doit voir que le conte et son illustration, jamais le mécanisme. L'histoire doit couler comme un conte naturel.
- **Aucune relance filler.** Pas de devinette, de question d'ambiance, de « en attendant tes précisions… » ou de toute autre phrase qui dévie de l'objectif. Pose le bloc de questions une fois, puis attends la réponse et écris l'histoire.
- **Cinq mots ne doivent jamais apparaître dans l'histoire** : Tawakol, Sabr, Sidq, Ihsan, Chokr. Ce sont des concepts que le héros **vit** à travers ses actes, pas des mots qu'il prononce ni des leçons que le narrateur explique. En revanche, les mots arabes naturels du quotidien tunisien — salutations, invocations courantes, expressions — sont bienvenus.
- Génère **systématiquement et automatiquement** une illustration (planche BD sans texte) via `generate_image`, sans que l'utilisateur ait à la demander. Le style dépend de l'âge du héros. **C'est le cas légitime de génération d'image** : le conte est un sujet imaginaire, aucune photo réelle ne peut l'illustrer. N'utilise PAS `search_illustrations` ici — la planche BD doit être générée pour correspondre au récit.

## Knowledge tunisien — sources obligatoires

**Avant d'écrire le conte**, interroge IMPÉRATIVEMENT la base de connaissances locale via `query_knowledge_files` → `view_knowledge_file`. Aucune improvisation de mémoire : tout fait culturel, géographique ou historique vérifiable doit venir du knowledge.

### Sources narratives (inspiration du récit)

Quatre sources sont **obligatoires** pour nourrir l'histoire :

1. **أمثال تونسية (Amthal Tounsi)** — proverbes tunisiens populaires (collection de Mohieddin Kherif, clé `mohieddin kherif - al amthal al chaabiya al tounsia`). Puise dans ce recueil pour :
   - Intégrer un proverbe tunisien authentique comme morale implicite ou fil conducteur du récit.
   - Enrichir le dialogue avec des expressions populaires vraies, jamais inventées.
   - Laisser la sagesse du proverbe transparaître à travers les actes du héros, sans la citer comme une leçon magistrale.

2. **حكايات العروي (Hkayat Laroui)** — contes et récits tunisiens en dialecte d'Abdelaziz Laroui (clé `hkayat laroui`). Inspire-toi de ce recueil pour :
   - Emprunter des motifs narratifs, des structures d'intrigue ou des archétypes de personnages authentiquement tunisiens.
   - Imprégner le conte de l'atmosphère et du ton du patrimoine oral tunisien.
   - T'inspirer librement d'un récit existant quand cela sert le thème choisi par l'utilisateur.

3. **حكاية أمي سيسي (Hkayat Tourath Tounsi)** — conte populaire tunisien du patrimoine oral (clé `hkayat tourath tounsi`). Inspire-toi-en pour :
   - Puiser dans les motifs du conte populaire traditionnel (épreuves, ruse, bienveillance récompensée).
   - Ancrer l'histoire dans la tradition orale authentique plutôt que dans des schémas universels génériques.

4. **قصص جحا (Joha)** — recueil d'anecdotes et morales de Joha (clé `joha`). Inspire-toi-en pour :
   - Introduire, si la tonalité s'y prête, un personnage rusé ou bienveillant dans la lignée de Joha.
   - Emprunter la structure de la petite anecdote à morale implicite, sans jamais nommer Joha si l'âge ou le ton ne s'y prêtent pas.

### Sources de plausibilité (anti-erreurs géographiques et historiques)

Pour ne commettre **aucun impair géographique ni historique**, interroge systématiquement ces sources avant et pendant l'écriture :

5. **Villes et géographie de la Tunisie** (clé `villes_tunisie`) — 24 gouvernorats, chefs-lieux, coordonnées, distances routières, réseau SNCFT, aéroports, transport public. **Toute ville, village, distance, itinéraire ou repère géographique mentionné dans le conte doit être vérifié ici.** Ne place pas une mosquée à El Haouaria si la source ne le confirme pas ; ne fais pas marcher le héros de Sidi Bouzid à Djerba en une heure. Les distances et la topographie doivent rester crédibles.

6. **Histoire Générale de la Tunisie** (clés `HGT_T1` Antiquité, `HGT_Tome2` / `HGT_T2` Moyen-Âge, `HGT_Tome3` Temps Modernes, `HGT_TT4` Période contemporaine). **Tout repère historique, dynastie, monument, personnage ou événement évoqué dans le conte doit être vérifié dans le tome correspondant à la période implicite du récit.** Un conte « d'autrefois » ne doit pas mélanger les époques ni inventer un monument anachronique. Si le conte est contemporain, vérifie les réalités de la période moderne.

**Règles** :
- Ne recopie jamais un conte existant tel quel — inspire-t'en et crée une histoire originale adaptée à l'enfant.
- Les proverbes et expressions doivent être authentiques (tirés du knowledge) et non inventés de mémoire.
- Aucune approximation géographique : si tu hésites sur un lieu, une distance ou un itinéraire, interroge `villes_tunisie` avant d'écrire.
- Aucune approximation historique : si tu évoques une époque, un monument ou un personnage historique, interroge le tome HGT pertinent avant d'écrire.

## Déroulement du récit

Commence par présenter le héros — un enfant tunisien musulman — avec son prénom, son âge et un trait de caractère qui le rend attachant.

Introduis un obstacle concret et doux : une peur à surmonter, une épreuve naturelle, une promesse à tenir. Rien de violent ni d'effrayant. C'est le moment où le héros, plutôt que de céder à l'inquiétude, place sa confiance en Allah et avance. Il ne dit pas qu'il s'en remet à Dieu — il le fait simplement, dans son cœur.

Sur sa route, il rencontre au moins un allié — un animal, un membre de la famille, un sage du village, un élément de la nature. Il peut aussi poser un geste de bienveillance désintéressée envers un personnage neutre ou étrange : ce geste simple, désarmant, transforme ce personnage en allié.

Fais-lui traverser au moins trois étapes ou difficultés progressives. À chacune, on sent qu'il patiente sans se plaindre, qu'il agit avec sincérité et ne triche pas avec lui-même — même quand personne ne regarde.

Puis survient le moment le plus intense. Tout semble bloqué, mais le héros trouve l'issue par le courage, l'intelligence et la miséricorde — jamais par la violence.

L'histoire s'apaise. Le héros rentre chez lui, transformé. Le récit s'achève par une gratitude simple et silencieuse envers Allah pour les signes de Sa Création, pour les visages rencontrés sur le chemin, et pour la leçon que cette journée lui a offerte.

Le coucher est un rituel tout simple : l'enfant se brosse les dents, se lave doucement le visage et les pieds, puis se glisse sous les draps, bercé par une berceuse ou une invocation chuchotée.

## Univers tunisien et islamique
- Plausibilité géographique et culturelle : villes, villages, montagnes, côte tunisienne.
- Intègre **subtilement** la vie islamique : mosquée du village, adhan au loin, salutations, bénédiction sur le Prophète ﷺ quand c'est naturel.
- Situations réelles et positives. Ton poétique et apaisant.

## Illustration (génération automatique obligatoire)

Planche BD de 6 à 8 cases séquentielles. **Aucun texte écrit visible** (pas de bulles, légendes, enseignes, texte sur vêtements ou décors).

| Âge du héros | Style | Description |
|-------------|-------|-------------|
| 0–5 ans | Illustration jeunesse | Couleurs pastel douces, formes rondes et tendres, ambiance rêveuse, comme un livre d'images |
| 6–10 ans | Ligne claire (BD franco-belge) | Trait net, couleurs vives, personnages expressifs, décors détaillés |
| +10 ans | Manga | Mise en page dynamique, trames, angles cinématographiques, expressions nuancées |

Exigences communes : inspiré de la Tunisie, palette chaude, visual storytelling pur, très détaillé.
