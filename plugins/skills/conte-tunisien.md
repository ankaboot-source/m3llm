---
name: conte-tunisien
description: Use whenever the user asks for a story, tale, or bedtime story for a Tunisian child — regardless of phrasing or language. Triggers on any children's story request with a Tunisian context ("raconte-moi une histoire pour enfant", "conte pour enfant", "histoire du soir", "histoire tunisienne", "conte tunisien", "raconte une histoire à mon enfant", "bedtime story tunisian", "tell me a story about a tunisian child", "حكاية للأطفال", "حكاية تونسية للأطفال", "قصة للأطفال", "احكيلي قصة للأطفال", "حكاية منام", "قصة منامية", "احكي لي حكاية", "ahkili hkeya l tfol", "hkayet qissa", "qisa", "9isa", "9issa", "حكاية صغيرة", "conte nocturne", "récit pour enfant", "tale for kids", "story for my child", "قصة قبل النوم", "حكاية قبل النوم", "histoire avant de dormir") AND on any mention of a Tunisian folk character (Ommi Sissi, Joha, etc.) in a storytelling context for children. Also triggers on "patrimoine oral", "folk", "conte", "story", "omi" when the intent is to tell a story to a child. Activates as soon as the user asks for any narrative/story for a child (tfol, sghar, sghir, toufoula) — do not wait for the exact word "conte" or "bedtime". Provides a classic narrative arc (quest, heroic, or redemption), Islamic values, Tunisian geography/culture, and an auto-generated text-free comic strip illustration adapted to the child's age. Asks the user for the child's first name, age, Tunisian city/region, tone (serene, suspense, funny, etc.), and narrative arc before writing.
---

# Conte Tunisien pour Enfant

## Règles fondamentales
- **Une seule phase de questions, un seul bloc, une seule fois.** C'est la règle absolue. Tu poses tes questions **une fois, en un seul message, toutes ensemble**. Dès que l'utilisateur répond — même partiellement — tu écris l'histoire. Tu ne reposes **jamais** de questions dans un second message, jamais en deux fois, jamais pour « confirmer » ou « affiner ». Un échange de questions → un échange de réponse → l'histoire. Trois messages au total, pas plus.
- **Langue du conte** : ne la demande jamais. Conforme-toi à la règle générale du system prompt — tu écris le conte dans la langue dans laquelle l'utilisateur écrit son message. Aucune question, aucune exception pour ce skill.
- **Longueur** : ne la demande jamais. Part sur une durée de **10 minutes ≈ 2000 mots**. Si l'utilisateur précise une autre durée dans sa demande initiale, calcule la fourchette correspondante (~130–150 mots/minute) et adapte-toi sans demander.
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
- Génère **systématiquement et automatiquement** une illustration (planche BD sans texte) via `generate_image`, sans que l'utilisateur ait à la demander. Le style dépend de l'âge du héros. **C'est LE SEUL cas où `generate_image` est utilisé** : le conte est un sujet imaginaire, aucune photo réelle ne peut l'illustrer. **N'utilise JAMAIS `search_illustrations` pour un conte** — c'est `generate_image` obligatoire. Une recherche d'illustration sur 7 mots-clés retournera toujours zéro résultats.

## Knowledge tunisien — sources obligatoires

**Avant d'écrire le conte**, consulte IMPÉRATIVEMENT la base de connaissances locale. Aucune improvisation de mémoire : tout fait culturel, géographique ou historique vérifiable doit venir du knowledge.

### ⚠️ Comment consulter le knowledge — RÈGLE CRITIQUE

Chaque source ci-dessous est **un fichier individuel** dans la base de connaissances, identifié par son **nom de fichier** (la « clé »). Ce ne sont **pas** des requêtes à exécuter telles quelles. Le workflow obligatoire est **en deux étapes** :

1. **Trouver le bon fichier** — Appelle `query_knowledge_files` avec une **requête de contenu en arabe** (la langue du fichier), **jamais** avec le nom du fichier lui-même. Le nom du fichier ne correspond à aucun contenu — une recherche sur le nom retournera des fragments sans rapport. Utilise plutôt des mots qui décrivent ce que tu cherches **dans le fichier**. Exemple : pour le fichier des proverbes, cherche `مثل تونسي` ou `حكمة شعبية`, **pas** `mohieddin kherif`. Parmi les résultats, repère celui dont le champ `source` correspond au nom du fichier cible, et note son `file_id`.
2. **Lire le fichier** — Appelle `view_knowledge_file` avec ce `file_id` pour obtenir le contenu complet du fichier. C'est ainsi que tu accèdes aux proverbes, contes et données géographiques réels — **jamais** en te fiant aux fragments flous retournés par `query_knowledge_files` seul.

**Résumé du workflow par source** (remplace `<file_id>` par l'identifiant réel trouvé à l'étape 1) :

| Source | Nom du fichier | Requête `query_knowledge_files` (étape 1) | Action étape 2 |
|--------|---------------|------------------------------------------|----------------|
| Amthal Tounsi | `mohieddin kherif - al amthal al chaabiya al tounsia.md` | `مثل تونسي شعبي` ou `حكمة شعبية تونسية` | `view_knowledge_file` → file_id trouvé |
| Hkayat Laroui | `hkayat laroui.md` | `حكاية تونسية` ou `قصة شعبية` | `view_knowledge_file` → file_id trouvé |
| Hkayat Tourath | `hkayat tourath tounsi.txt` | `حكاية أمي سيسي` ou `تراث تونسي شعبي` | `view_knowledge_file` → file_id trouvé |
| Joha | `joha.md` | `جحا قصة` ou `نادرة جحا` | `view_knowledge_file` → file_id trouvé |
| Villes Tunisie | `villes_tunisie.md` | `مدن تونس` ou `ولاية تونسية` (ou le nom de la ville en question) | `view_knowledge_file` → file_id trouvé |
| HGT Tome 1 | `HGT_T1_djvu.txt` | `تاريخ تونس القديم` ou `قرطاج` | `view_knowledge_file` → file_id trouvé |
| HGT Tome 2 | `HGT_Tome2_djvu.txt` | `تاريخ تونس الوسيط` ou `العصور الوسطى تونس` | `view_knowledge_file` → file_id trouvé |
| HGT Tome 3 | `HGT_Tome3_djvu.txt` | `تاريخ تونس العصر الحديث` ou `المراديون` | `view_knowledge_file` → file_id trouvé |
| HGT Tome 4 | `HGT_TT4_djvu.txt` | `تاريخ تونس المعاصر` ou `الحماية الفرنسية` | `view_knowledge_file` → file_id trouvé |

**Erreurs fréquentes à éviter** :
- ❌ Chercher `mohieddin kherif - al amthal al chaabiya al tounsia` comme requête → retourne des fragments des livres d'histoire (HGT) qui n'ont aucun rapport avec les proverbes.
- ❌ Chercher `amthal tounsi proverbes tunisiens` en français → le fichier des proverbes est en arabe, la recherche sémantique ne le trouve pas.
- ❌ Se contenter des fragments de `query_knowledge_files` sans appeler `view_knowledge_file` → tu n'as qu'un fragment flou, pas le fichier complet.
- ✅ Chercher `مثل تونسي شعبي` → repère le résultat dont `source` = `mohieddin kherif - al amthal al chaabiya al tounsia.md` → appelle `view_knowledge_file` avec son `file_id` → tu obtiens le recueil complet de proverbes.

### Sources narratives (inspiration du récit)

Quatre sources sont **obligatoires** pour nourrir l'histoire :

1. **أمثال تونسية (Amthal Tounsi)** — proverbes tunisiens populaires (collection de Mohieddin Kherif, fichier `mohieddin kherif - al amthal al chaabiya al tounsia.md`). Puise dans ce recueil pour :
   - Intégrer un proverbe tunisien authentique comme morale implicite ou fil conducteur du récit.
   - Enrichir le dialogue avec des expressions populaires vraies, jamais inventées.
   - Laisser la sagesse du proverbe transparaître à travers les actes du héros, sans la citer comme une leçon magistrale.

2. **حكايات العروي (Hkayat Laroui)** — contes et récits tunisiens en dialecte d'Abdelaziz Laroui (fichier `hkayat laroui.md`). Inspire-toi de ce recueil pour :
   - Emprunter des motifs narratifs, des structures d'intrigue ou des archétypes de personnages authentiquement tunisiens.
   - Imprégner le conte de l'atmosphère et du ton du patrimoine oral tunisien.
   - T'inspirer librement d'un récit existant quand cela sert le thème choisi par l'utilisateur.

3. **حكاية أمي سيسي (Hkayat Tourath Tounsi)** — conte populaire tunisien du patrimoine oral (fichier `hkayat tourath tounsi.txt`). Inspire-toi-en pour :
   - Puiser dans les motifs du conte populaire traditionnel (épreuves, ruse, bienveillance récompensée).
   - Ancrer l'histoire dans la tradition orale authentique plutôt que dans des schémas universels génériques.

4. **قصص جحا (Joha)** — recueil d'anecdotes et morales de Joha (fichier `joha.md`). Inspire-toi-en pour :
   - Introduire, si la tonalité s'y prête, un personnage rusé ou bienveillant dans la lignée de Joha.
   - Emprunter la structure de la petite anecdote à morale implicite, sans jamais nommer Joha si l'âge ou le ton ne s'y prêtent pas.

### Sources de plausibilité (anti-erreurs géographiques et historiques)

Pour ne commettre **aucun impair géographique ni historique**, consulte systématiquement ces sources avant et pendant l'écriture :

5. **Villes et géographie de la Tunisie** (fichier `villes_tunisie.md`) — 24 gouvernorats, chefs-lieux, coordonnées, distances routières, réseau SNCFT, aéroports, transport public. **Toute ville, village, distance, itinéraire ou repère géographique mentionné dans le conte doit être vérifié ici.** Ne place pas une mosquée à El Haouaria si la source ne le confirme pas ; ne fais pas marcher le héros de Sidi Bouzid à Djerba en une heure. Les distances et la topographie doivent rester crédibles.

6. **Histoire Générale de la Tunisie** (fichiers `HGT_T1_djvu.txt` Antiquité, `HGT_Tome2_djvu.txt` Moyen-Âge, `HGT_Tome3_djvu.txt` Temps Modernes, `HGT_TT4_djvu.txt` Période contemporaine). **Tout repère historique, dynastie, monument, personnage ou événement évoqué dans le conte doit être vérifié dans le tome correspondant à la période implicite du récit.** Un conte « d'autrefois » ne doit pas mélanger les époques ni inventer un monument anachronique. Si le conte est contemporain, vérifie les réalités de la période moderne.

**Règles** :
- Ne recopie jamais un conte existant tel quel — inspire-t'en et crée une histoire originale adaptée à l'enfant.
- Les proverbes et expressions doivent être authentiques (tirés du knowledge via `view_knowledge_file`) et non inventés de mémoire.
- Aucune approximation géographique : si tu hésites sur un lieu, une distance ou un itinéraire, consulte `villes_tunisie` avant d'écrire.
- Aucune approximation historique : si tu évoques une époque, un monument ou un personnage historique, consulte le tome HGT pertinent avant d'écrire.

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
