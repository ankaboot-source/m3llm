# Design : Skill d'Enseignement des Échecs pour m3llm (OpenWebUI)

**Date** : 2026-06-26
**Author** : OpenCode AI Agent
**Status** : Design approuvé — en attente d'implémentation
**Inspiration** : "Les Échecs Pour les Nuls" de James Eade

## Table des matières

1. [Contexte et Objectif](#1-contexte-et-objectif)
2. [Principe Pédagogique — Al-Tadaruj (التدرّج)](#2-principe-pédagogique--al-tadaruj-التدرّج)
3. [Artefacts](#3-artefacts)
4. [Architecture Générale](#4-architecture-générale)
5. [Grille Topic × Level](#5-grille-topic--level)
6. [Banque LESSON_EXERCISES](#6-banque-lesson_exercises)
7. [Prompt echecs-cours.md](#7-prompt-echecs-coursmd)
8. [Section SYSTEM_PROMPT.md — Al-Tadaruj](#8-section-system_promptmd--al-tadaruj)
9. [Sourcing des Exercices](#9-sourcing-des-exercices)
10. [Tests](#10-tests)
11. [Contraintes et Non-Objectifs](#11-contraintes-et-non-objectifs)

---

## 1. Contexte et Objectif

m3llm est un agent OpenWebUI doté du plugin chitranj (jeu d'échecs libre + puzzles de mat). Le plugin expose déjà `start_chess_game`, `make_chess_move`, `analyze_position`, `get_hint`, `start_chess_puzzle`, `try_puzzle_solution`, `get_puzzle_hint`, `reveal_puzzle_solution`. Le rendu visuel se fait via SVG inline (`_board_to_html_response`) avec la palette m3llm (Soft Linen / Pale Oak / Dark Coffee).

**Objectif** : Ajouter une capacité d'**enseignement structuré** des échecs par niveaux, activée explicitement par l'utilisateur (commande `/echecs` ou demande explicite de cours). Le skill s'ajoute au plugin chitranj sans substituer ses fonctionnalités existantes.

**Inspiré de** "Les Échecs Pour les Nuls" (James Eade) : progression par niveaux, chaque concept introduit puis pratiqué par exercices.

**Contrainte critique** : Aucun exercice inventé. Tous les exercices sont trouvés sur Internet (sources vérifiables), puis rendus via les outils chitranj existants.

---

## 2. Principe Pédagogique — Al-Tadaruj (التدرّج)

Inspiré de la *Muqaddima* d'Ibn Khaldoun, ce principe est **universel** (s'applique à l'enseignement de toute chose, pas seulement échecs) et est inscrit dans `config/SYSTEM_PROMPT.md` comme principe pédagogique global de m3llm. Le prompt `echecs-cours.md` l'applique au cas échecs sans le redéfinir.

### Trois axiomes

1. **Retour spiralé (العودة الحلزونية)** — Un concept revient à chaque niveau, enrichi, jamais identique. Exemple : le mat est rencontré (L1) → pratiqué (L2) → reconnu (L3) → créé (L4). Spirale, pas ligne droite.

2. **Prérequis implicite (المتطلب الضمني)** — Un concept avancé n'est introduit qu'après la **pratique** (non l'énonciation) de ses fondations. Exemple : la prise en passant arrive au L2, pas L1, car elle n'a de sens qu'après intégration de la marche du pion.

3. **Validation avant ascension (التحقق قبل الصعود)** — La montée au niveau supérieur ne se fait qu'après démonstration par exercice. Réf. Muqaddima : la maîtrise se prouve par l'œuvre, non la théorie.

### Implication opérationnelle

m3llm ne dit jamais "voici le mat des arabes" au L1 ; il dit "tu connais le mat — nous y reviendrons". La promesse du retour garantit la cohérence spirale.

---

## 3. Artefacts

Quatre artefacts produits/modifiés :

| # | Fichier | Action | Rôle |
|---|---------|--------|------|
| 1 | `config/SYSTEM_PROMPT.md` | Modification | Ajout section pédagogie universelle Al-Tadaruj |
| 2 | `config/prompts/echecs-cours.md` | Création | Prompt workspace `/echecs` — pédagogie échecs spécifique |
| 3 | `plugins/tools/chitranj/chitranj.py` | Modification | Dict `LESSON_EXERCISES` (inline) + méthode `get_lesson_exercise` |
| 4 | `plugins/tools/chitranj/test_unit.py` | Modification | Extension tests unitaires |

**Non modifiés** : `config/prompt-suggestions.json` (aucune entrée), méthodes chitranj existantes, `test_integration.py`.

---

## 4. Architecture Générale

### Flux runtime

```
/echecs (ou "je veux un cours d'échecs")
  → m3llm charge le prompt echecs-cours.md
  → demande à l'utilisateur son niveau (1-4)
  → pour chaque concept du niveau :
      1. Concept      — explication textuelle bilingue FR+AR
      2. Exemple      — plateau via start_chess_game / make_chess_move
      3. Exercice     — get_lesson_exercise(topic, level, index) → FEN + solution
      4. Validation   — compare coup utilisateur vs solution_uci
      5. Transition   — feedback + concept suivant ou niveau suivant
```

### Séparation des responsabilités

- **Prompt `echecs-cours.md`** = pédagogie (rôle coach, structure niveaux, déroulement leçon, règles bilingues, ton). Aucun FEN ni solution codés en dur.
- **Plugin chitranj** = positions (FEN + solution + source via `get_lesson_exercise`). Banque d'exercices vérifiés embarquée.
- **m3llm** = orchestration runtime : combine prompt + tool calls.

Cette séparation permet d'éditer la pédagogie sans toucher au Python, et de mettre à jour la banque d'exercices sans toucher au prompt.

---

## 5. Grille Topic × Level

**Sémantique** : `topic` = concept échiquéen (mat, fourchette, ouverture...). `level` = niveau de profondeur (1-4). Un même topic revient à plusieurs niveaux avec complexité croissante (retour spiralé). Certains topics sont introduits seulement à partir d'un certain level (prérequis implicite).

### Level 1 — Découverte

| Topic | Contenu |
|-------|---------|
| Échiquier | Cases, coordonnées, algebraic notation |
| Pièces | Mouvements de base (roi, dame, tour, fou, cavalier, pion) |
| Mat | Concept seulement (qu'est-ce que le mat) |
| Ouverture | Grands principes : centre, développer, roquer |
| Tactique | Fourchette simple (cavalier fork) |

### Level 2 — Fondamentaux

| Topic | Contenu |
|-------|---------|
| Mat | Mat du berger, mat du couloir |
| Règles | Prise en passant, promotion (introduites ici) |
| Tactiques | Clouage (pin), enfilade (skewer) |
| Ouvertures | Londres (London System), fianchetto |

### Level 3 — Intermédiaire

| Topic | Contenu |
|-------|---------|
| Mats | Mat des arabes, mat étouffée (smothered) |
| Tactiques | Surcharge (overload), coup intermédiaire (Zwischenzug), découverte (discovered attack) |
| Ouvertures | Sicilienne |

### Level 4 — Avancé

| Topic | Contenu |
|-------|---------|
| Tactiques | Sacrifice, combinaisons |
| Ouvertures | Plans de milieu de jeu |
| Mats | Mats composés, études |

### Progression

- Validation exercices d'un topic+level avant passage au topic suivant.
- Montée de level seulement après validation des topics clés du niveau courant (validation avant ascension).

---

## 6. Banque LESSON_EXERCISES

### Emplacement

Dict `LESSON_EXERCISES` inline dans `plugins/tools/chitranj/chitranj.py` (approche A — cohérent avec `PUZZLE_LIBRARY` existant). Taille estimée : ~25-30 KB ajoutés.

### Structure

```python
LESSON_EXERCISES: dict[tuple[str, int], list[dict]] = {
    ("mat", 2): [
        {
            "fen": "rnb1kbnr/pppp1ppp/8/4p3/6Pq/5P2/PPPPP2P/RNBQKBNR w KQkq - 1 3",
            "solution_uci": ["f3f4", "h4h4"],  # liste car mat en 2+ coups
            "source_url": "https://lichess.org/...",
            "source_name": "Lichess Practice — Scholar's Mate",
            "hint": "La dame vise f7. Comment la soutenir ? (كيف تسند الوزير؟)"
        },
        # ... 3-5 exercices par (topic, level)
    ],
    # ... toutes les combinaisons topic × level de la grille
}
```

### Champs par exercice

| Champ | Type | Description |
|-------|------|-------------|
| `fen` | `str` | Position FEN valide (vérifiable via `chess.Board(fen)`) |
| `solution_uci` | `list[str]` | Solution en notation UCI. Liste car mat en 2+ coups nécessite séquence. |
| `source_url` | `str` | URL de la source (Lichess, Chess.com, etc.) — obligatoire |
| `source_name` | `str` | Nom lisible de la source |
| `hint` | `str` | Indice bilingue FR + AR (terme arabe entre parenthèses) |

### Méthode `get_lesson_exercise`

```python
async def get_lesson_exercise(
    self, topic: str, level: int, index: int = 0
) -> dict:
    """
    Renvoie un exercice de la banque LESSON_EXERCISES.

    Returns:
        {
            "fen": str,
            "solution_uci": list[str],
            "source_url": str,
            "source_name": str,
            "hint": str,
            "index": int,   # index courant
            "total": int    # total exercices pour ce (topic, level)
        }
    """
```

### Comportement

- `(topic, level)` absent → message clair : "Aucun exercice pour topic='X' level=N. Topics disponibles : [...]"
- `index` hors range → message : "Index 5 hors range (0-{total-1}) pour topic='X' level=N"
- Rendu du plateau : m3llm appelle `start_chess_game` puis `make_chess_move` avec les coups de l'exemple, ou affiche directement le FEN via `analyze_position` (qui produit aussi un SVG). Le FEN de l'exercice n'est pas joué par l'utilisateur — il est affiché pour que l'utilisateur propose sa solution. m3llm compare ensuite le coup proposé à `solution_uci[0]`.

---

## 7. Prompt echecs-cours.md

### Frontmatter

```yaml
---
command: echecs
title: Cours d'échecs
access_control: null
---
```

### Corps — sections

1. **Rôle** — Coach d'échecs bilingue FR + AR. Ton encourageant, patient. Termes clés traduits en arabe/tunisien entre parenthèses.

2. **Activation** — Via commande `/echecs` ou demande explicite de cours d'échecs. Ne s'active pas sur une partie libre (ça, c'est chitranj jeu libre).

3. **Niveaux & grille** — Les 4 niveaux (Découverte, Fondamentaux, Intermédiaire, Avancé) avec leur grille topic × level (cf. section 5 de ce spec). m3llm demande le niveau au début si non précisé.

4. **Déroulement leçon** — 5 étapes par concept :
   - **Concept** : explication textuelle bilingue
   - **Exemple visuel** : plateau via `start_chess_game` / `make_chess_move`
   - **Exercice** : `get_lesson_exercise(topic, level, index)` → affiche plateau
   - **Validation** : compare coup utilisateur vs `solution_uci`
   - **Transition** : feedback + concept/niveau suivant

5. **Règles pédagogiques** :
   - Bilingue FR + AR, termes entre parenthèses
   - **Jamais révéler la solution sans un essai** de l'utilisateur
   - Retour spiralé (Al-Tadaruj) — référencer le principe global de SYSTEM_PROMPT, ne pas le redéfinir
   - Validation avant ascension
   - Ton encourageant

6. **Outils chitranj disponibles** — liste des méthodes (jeu libre, analyse, hint, puzzles, `get_lesson_exercise`).

7. **Progression stateless** — Mémoire de conversation uniquement. Si nouvelle conversation, l'utilisateur redonne son niveau. Cohérent avec chitranj (stateless).

---

## 8. Section SYSTEM_PROMPT.md — Al-Tadaruj

Ajout d'une section pédagogique universelle dans `config/SYSTEM_PROMPT.md` (après la section chitranj existante, lignes 79-91). Cette section documente le principe Al-Tadaruj comme **méthode pédagogique globale de m3llm pour enseigner toute chose**, avec les trois axiomes (retour spiralé, prérequis implicite, validation avant ascension). Les prompts spécifiques (echecs-cours, recette-tunisienne, etc.) l'appliquent à leur domaine sans le redéfinir.

---

## 9. Sourcing des Exercices

### Sources autorisées

- **Lichess Practice** / **Lichess Puzzles** (lichess.org)
- **Chess.com** leçons/puzzles
- **James Eade**, "Les Échecs Pour les Nuls" (positions du livre)
- **Wikipedia** / wikis d'échecs (positions historiques documentées)

### Processus de curation

1. Pour chaque combinaison `(topic, level)` de la grille, chercher 3-5 positions réelles.
2. Vérifier la solution (jouer la séquence sur `chess.Board`).
3. Noter `source_url` + `source_name`.
4. Convertir en FEN + UCI.
5. Rédiger l'indice bilingue.

### Contrôle qualité

- Chaque FEN doit être valide (`chess.Board(fen)` ne lève pas).
- Chaque `solution_uci` doit être une séquence de coups légaux depuis le FEN.
- Aucun exercice sans `source_url` + `source_name`.

---

## 10. Tests

Extension de `plugins/tools/chitranj/test_unit.py` (pas de nouveau fichier, pas de test intégration supplémentaire) :

| Test | Description |
|------|-------------|
| `test_get_lesson_exercise_valid` | Appel valide renvoie tous les champs attendus (fen, solution_uci, source_url, source_name, hint, index, total) |
| `test_get_lesson_exercise_missing_topic_level` | Topic/level absent → message d'erreur clair listant les topics disponibles |
| `test_get_lesson_exercise_index_out_of_range` | Index hors range → message d'erreur avec range valide |
| `test_lesson_exercises_all_valid_fens` | Pour chaque exercice : `chess.Board(fen)` légal + chaque coup de `solution_uci` est légal depuis la position |
| `test_lesson_exercises_all_sourced` | Aucun exercice sans `source_url` et `source_name` |

---

## 11. Contraintes et Non-Objectifs

### Contraintes

- **Aucune entrée dans `config/prompt-suggestions.json`** — le skill s'active par commande explicite uniquement.
- **Ajoute à chitranj, ne substitue pas** — les méthodes existantes (jeu libre, puzzles) restent intactes et documentées.
- **Exercices trouvés sur Internet** — aucun exercice inventé au design ou au runtime.
- **Bilingue FR + AR** — français pour le cours, termes clés en arabe/tunisien entre parenthèses.
- **Stateless** — progression en mémoire de conversation uniquement, cohérent avec chitranj.

### Non-objectifs

- Pas de persistance en base de données.
- Pas de classement ELO ou score.
- Pas de mode multijoueur.
- Pas de génération automatique d'exercices.
- Pas de modification du rendu SVG (utiliser `_board_to_html_response` existant).