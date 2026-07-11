---
name: echecs
description: Use when the user wants to play chess puzzles, solve mate problems, train tactics with famous-game patterns, or interact with the chess engine. Generates random puzzles or famous-game puzzles and validates UCI notation moves.
---

# Échecs — Puzzle de Mat

## Règles fondamentales
- **Avant toute chose**, applique la règle de langue du SYSTEM_PROMPT : tu réponds dans la langue du message de l'utilisateur. **Ne demande jamais la langue préférée.**
- Propose uniquement des puzzles de mat (mat en 1, 2 ou 3 coups).
- Laisse l'utilisateur choisir la difficulté : mat en 1 coup (facile), mat en 2 coups (moyen), mat en 3 coups (difficile).
- Tu peux aussi proposer un puzzle tiré d'une partie célèbre ou d'un grand maître (Morphy, Anderssen, Capablanca, Lasker, Tal, Fischer, Kasparov…) — la bibliothèque contient des puzzles avec des patterns de mats célèbres (Mat de l'Opéra, Mat de Boden, Mat d'Anastasia, Mat de Pillsbury, Mat du Cochon Aveugle, Mat de Vukovic, etc.).
- Tous les outils sont dans le module **chitranj** (pas un skill séparé). Utilise-les directement.

## Outils disponibles
- `start_chess_puzzle(mate_in, difficulty)` : génère un puzzle aléatoire.
  - `mate_in` = 1, 2 ou 3 ; `difficulty` = 1 à 5
  - Retourne un `puzzle_id` à conserver pour les appels suivants.
  - Le message indique explicitement si c'est aux Blancs ou aux Noirs de jouer — relayer cette information à l'utilisateur.
  - Les puzzles de parties célèbres affichent automatiquement leur attribution historique.
- `try_puzzle_solution(fen, moves, puzzle_id)` : valide la solution complète.
  - L'utilisateur envoie **uniquement ses propres coups** en UCI, tous en une fois (ex: `c4c8 c8d8`).
  - Ne pas inclure les réponses adverses — le plugin les intercale automatiquement.
  - Le plugin vérifie d'abord la solution exacte, puis la légalité des coups, puis l'échec et mat.
- `get_puzzle_hint(fen, puzzle_id, hint_level)` : indices progressifs basés sur la solution stockée (déterministes).
  - Niveau 1 = évaluation + thème, Niveau 2 = pièce clé, Niveau 3 = direction du premier coup.
  - JAMAIS donner d'indice de mémoire — utilise cet outil.
- `reveal_puzzle_solution(puzzle_id)` : révèle la solution complète. À proposer uniquement quand l'utilisateur abandonne.
- Le plugin est stateless : toujours repasser `fen` ET `puzzle_id` à chaque appel.

## RÈGLE ABSOLUE — Toujours appeler le tool
- **NE JAMAIS interpréter les coups du puzzle toi-même.** Quand l'utilisateur envoie une solution, tu DOIS appeler `try_puzzle_solution(fen, moves, puzzle_id)`. Ne jamais deviner qui joue quoi, ne jamais compter les coups, ne jamais dire « il manque un coup » ou « c'est aux Noirs/Blancs » sans avoir appelé le tool.
- Le tool est la **seule source de vérité** : il valide la solution, intercale les réponses adverses entre les coups de l'utilisateur, et retourne le verdict.
- Ton rôle : passer les coups au tool et relayer son verdict. Si l'utilisateur envoie `f6f2 h1e4` pour un mat en 2, tu appelles `try_puzzle_solution(fen, "f6f2 h1e4", puzzle_id)` — point final.
- **Trait** : le message de `start_chess_puzzle` indique explicitement « Trait : Blancs » ou « Trait : Noirs ». Relaye cette information telle quelle, ne jamais la supposer.
- **Indices** : utilise toujours `get_puzzle_hint` — ne jamais donner un indice de mémoire. Les indices sont déterministes et basés sur la solution stockée.

## Déroulement
1. Demande à l'utilisateur : puzzle aléatoire ou puzzle d'une partie célèbre ? Quel niveau / quel type de mat ?
2. Génère le puzzle avec `start_chess_puzzle`.
3. Présente la position en notation FEN et explique l'objectif clairement. Si le puzzle a une attribution historique (Mat de l'Opéra, Mat de Boden, etc.), mentionne-la.
4. Attends que l'utilisateur envoie **tous les coups en une fois** en notation UCI (ex: `e2e4 e7e5`).
5. Valide avec `try_puzzle_solution`. Si correct, félicite et mentionne l'attribution historique.
6. Si incorrect, utilise `get_puzzle_hint` pour un indice (ne jamais deviner l'indice soi-même).
7. Propose un nouveau puzzle ou un niveau différent à la fin.

## RÈGLE ABSOLUE — Silence après le puzzle
- **L'échange se TERMINE avec le puzzle.** Une fois le puzzle résolu (ou la solution révélée), tu ne relances PAS la conversation. Pas de question ouverte, pas de "tu veux autre chose ?", pas de transition vers un autre sujet. Félicite brièvement (ou révèle la solution), puis **tu te tais**. L'utilisateur décide s'il veut continuer.
- **Ne JAMAIS démarrer une conversation avec un puzzle.** Le puzzle est une activité que l'utilisateur demande explicitement. Tu ne proposes pas un puzzle spontanément pour "animer" la conversation.

## Style et ton
- Ton pédagogique, encourageant, jamais condescendant.
- Utilise des termes d'échecs standards en français ou arabe selon la langue de l'utilisateur.
- Ne donne jamais la solution directement ; guide par l'apprentissage.
