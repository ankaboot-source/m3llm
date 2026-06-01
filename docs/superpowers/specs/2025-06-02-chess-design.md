# Design : Plugin Chess pour OpenWEBUI (m3llm) — Chitranj

**Date** : 2025-06-02
**Author** : OpenCode AI Agent
**Status** : Implémenté — 24 tests passants (17 unit + 7 integration)

## Table des matières

1. [Contexte et Objectif](#1-contexte-et-objectif)
2. [Architecture](#2-architecture)
3. [Moteur d'Échecs](#3-moteur-déchecs)
4. [Rendu Visuel](#4-rendu-visuel)
5. [Outils exposés au LLM](#5-outils-exposés-au-llm)
6. [Gestion d'État (Stateless)](#6-gestion-détat-stateless)
7. [Validation & Erreurs](#7-validation--erreurs)
8. [Tests](#8-tests)
9. [Dépendances](#9-dépendances)

---

## 1. Contexte et Objectif

Ajouter un plugin d'échecs interactif au projet m3llm (OpenWEBUI) permettant à un joueur humain de jouer contre le moteur Stockfish via le chat. Le joueur entre ses coups en notation algébrique (ex: `g1h7`), le moteur calcule la réponse optimale, et un visuel de l'échiquier est généré et affiché pour continuer la partie.

---

## 2. Architecture

### Emplacement

```
plugins/tools/chess/
├── chitranj.py           # Module principal (4 outils + moteur + rendu SVG)
├── sunfish.py            # Moteur fallback pure-Python (Sunfish)
├── test_unit.py          # 17 tests mocks (sans Stockfish)
├── test_integration.py   # 7 tests end-to-end (avec Sunfish/Stockfish)
├── pyproject.toml        # Métadonnées plugin
└── README.md             # Usage et installation
```

### Pattern

Identique aux plugins existants (`gardener`, `scisearch`) :
- Classe `Valves` (Pydantic `BaseModel`) pour les paramètres configurables.
- Méthodes `async` pour les outils.
- Session `requests` si besoin d'appels HTTP.
- Gestion des erreurs via `error_handler`.

---

## 3. Moteur d'Échecs

### Technologie

- **Backend** : `python-chess` (module `chess.engine`) pour la communication UCI avec Stockfish.
- **Binaire** : Stockfish exécutable, trouvé via `$PATH` ou configuré via `Valves.stockfish_path`.
- **Fallback** : `Sunfish` (moteur pur Python vendorisé dans `sunfish.py`) si Stockfish n'est pas disponible. Pas de dépendance binaire requise en mode fallback.

### Adaptabilité du Niveau

Stockfish supporte `UCI_LimitStrength` + `UCI_Elo` (1 à ~3500). Le paramètre utilisateur `difficulty` (1-20) est mappé linéairement sur l'échelle ELO :

```python
def difficulty_to_elo(difficulty: int) -> int:
    """Map difficulty 1-20 to ELO range 500-3500"""
    return 500 + (difficulty - 1) * (3000 // 19)
```

### Temps de Réflexion

- **Coup** : `Limit(time=1.0)` pour une réponse rapide (max 1 seconde).
- **Analyse** : `Limit(depth=15)` pour une analyse plus profonde (max 3 secondes).

### Singleton Engine

Le moteur Stockfish est instancié une seule fois (singleton) pour éviter les démarrages répétés du processus.

---

## 4. Rendu Visuel

### Technologie

- **SVG** généré avec `chess.svg` (module intégré à `python-chess`).
- Aucune dépendance image supplémentaire (pas de Pillow, pas de sprites PNG).
- Rendu vectoriel, parfaitement net à toute taille.

### Sortie

Le SVG est encodé en **base64** et retourné dans la réponse du tool. OpenWEBUI l'affiche nativement via markdown `![board](data:image/svg+xml;base64,...)`. Ajustement via surcharge CSS si besoin, mais le markdown standard fonctionne.

---

## 5. Outils exposés au LLM

### A. `start_chess_game(difficulty: int = 10)`

**Description** : Démarre une nouvelle partie d'échecs contre Stockfish. Le joueur joue les Blancs, Stockfish les Noirs.

**Paramètres** :
| Param | Type | Défaut | Description |
|-------|------|--------|-------------|
| `difficulty` | `int` | `10` | Niveau de Stockfish (1-20). 1=débutant, 20=champion du monde. |

**Retour** (JSON) :
```json
{
  "fen": "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1",
  "image_b64": "iVBORw0KGgo...",
  "turn": "white",
  "message": "Nouvelle partie commencée ! Vous jouez les Blancs. Difficulté : 10. C'est à vous de jouer."
}
```

---

### B. `make_chess_move(fen: str, move: str, difficulty: int = 10)`

**Description** : Joue le coup de l'utilisateur contre Stockfish, retourne la réponse du moteur et l'état mis à jour.

**Paramètres** :
| Param | Type | Défaut | Description |
|-------|------|--------|-------------|
| `fen` | `str` | *obligatoire* | Position FEN actuelle. |
| `move` | `str` | *obligatoire* | Coup du joueur en notation **UCI** (ex: `g1h7`, `e1g1`, `a7a8q`). |
| `difficulty` | `int` | `10` | Niveau de Stockfish (1-20). |

**Retour** (JSON) :
```json
{
  "fen": "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1",
  "image_b64": "iVBORw0KGgo...",
  "user_move_san": "Nh7",
  "user_move_uci": "g1h7",
  "stockfish_move_san": "Qxh7#",
  "stockfish_move_uci": "d8h7",
  "status": "checkmate",
  "turn": "white",
  "evaluation": null,
  "message": "Échec et mat ! Stockfish a joué Qxh7#. Partie terminée."
}
```

**Valeurs de `status`** :
- `"ongoing"` : partie en cours.
- `"checkmate"` : échec et mat (joueur ou Stockfish).
- `"stalemate"` : pat.
- `"draw"` : nulle (triple répétition, règle des 50 coups, matériel insuffisant).
- `"invalid_move"` : coup illégal (erreur, retournée avec code HTTP-like).

---

### C. `analyze_position(fen: str, depth: int = 15)`

**Description** : Analyse une position donnée avec Stockfish et fournit l'évaluation + la meilleure suite de coups.

**Paramètres** :
| Param | Type | Défaut | Description |
|-------|------|--------|-------------|
| `fen` | `str` | *obligatoire* | Position FEN à analyser. |
| `depth` | `int` | `15` | Profondeur d'analyse (5-25). |

**Retour** (JSON) :
```json
{
  "fen": "rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq e3 0 1",
  "evaluation": "+0.3",
  "best_move_san": "e5",
  "best_move_uci": "e7e5",
  "principal_variation": ["e5", "Nf3", "Nc6", "Bb5"],
  "depth": 15,
  "message": "Évaluation : +0.3 (légère avantage Blanc). Meilleur coup pour les Noirs : e5."
}
```

---

### D. `get_hint(fen: str, difficulty: int = 10)`

**Description** : Suggère le meilleur coup pour le joueur dont c'est le tour, sans l'exécuter. Mode entraînement.

**Paramètres** :
| Param | Type | Défaut | Description |
|-------|------|--------|-------------|
| `fen` | `str` | *obligatoire* | Position FEN actuelle. |
| `difficulty` | `int` | `10` | Niveau de Stockfish pour l'indice. |

**Retour** (JSON) :
```json
{
  "fen": "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1",
  "suggested_move_san": "e4",
  "suggested_move_uci": "e2e4",
  "evaluation_after": "+0.3",
  "message": "Indice : le meilleur coup est e4 (+0.3)."
}
```

---

## 6. Gestion d'État (Stateless — Approche A)

Le plugin est **stateless**. L'état de la partie transite exclusivement via le **contexte conversationnel du LLM**.

### Flux de données

1. **Initialisation** : `start_chess_game()` retourne le FEN initial.
2. **Tour de jeu** :
   - Le joueur entre un coup textuel (ex: "g1h7").
   - Le LLM invoque `make_chess_move(fen=<dernier_fen>, move="g1h7")`.
   - Le tool valide, appelle Stockfish, génère l'image, retourne le **nouveau FEN**.
3. **Continuité** : Le LLM mémorise le nouveau FEN dans le contexte. Il le re-passe au tool lors du prochain coup du joueur.

### Avantages
- Zéro stockage côté serveur.
- Pas de nettoyage de sessions.
- Déploiement trivial et scalable.

### Limites
- Si le contexte LLM est tronqué/perdu, la partie est perdue (acceptable pour un jeu casual).
- Impossible de reprendre une partie après plusieurs heures si le contexte a été vidé.

---

## 7. Validation & Erreurs

### Coups Spéciaux (gérés par `python-chess`)

- **Promotion** : notation UCI complète, ex: `a7a8q` (dame), `a7a8n` (cavalier).
- **Roque** : UCI standard `e1g1` (petit roque blanc), `e1c1` (grand roque blanc).
- **Prise en passant** : automatique si le FEN contient la case `en passant`.

### Erreurs et Messages

Toutes les erreurs utilisateur transitent via `error_handler` pour messages bilingues FR/AR.

| Scénario | Type d'erreur | Message FR | Message AR |
|----------|---------------|------------|------------|
| Coup illégal | `ValueError` | "Coup illégal : {move}. Coups légaux : {legal_moves}" | "حركة غير قانونية" |
| Stockfish absent | `RuntimeError` | "Stockfish non trouvé. Installez-le avec : `apt install stockfish`" | "لم يتم العثور على Stockfish" |
| FEN invalide | `ValueError` | "Position FEN invalide" | "موقع FEN غير صالح" |
| Échec et mat | Information | "Échec et mat ! {winner} gagne." | "كش ملك!" |
| Pat | Information | "Pat ! Partie nulle." | "تعادل بالجمود" |
| Nulle (50 coups) | Information | "Nulle par la règle des 50 coups." | "تعادل بقاعدة الخمسين حركة" |

---

## 8. Tests

### `test_unit.py` — 17 tests (Mocks)

- Mock de `chess.engine.SimpleEngine` (pas besoin de binaire Stockfish).
- Validation de coups (légal, illégal).
- Génération SVG via `chess.svg` avec `lastmove`.
- Mapping `difficulty_to_elo` (clamping, min, max).
- Fallback vers Sunfish quand Stockfish est absent.
- Tests des 4 outils en mode mock (start, move, analyze, hint).

### `test_integration.py` — 7 tests (Moteur Réel)

Fonctionne avec **Sunfish** (fallback) ou **Stockfish** si installé.

- `start_chess_game` retourne FEN initial + SVG base64.
- `make_chess_move` joue un coup et reçoit une réponse légale du moteur.
- Gestion des coups illégaux (retour d'erreur structuré).
- `analyze_position` retourne une évaluation et un meilleur coup.
- `get_hint` retourne un coup légal pour la position.
- Détection d'échec et mat (fool's mate).
- Détection de pat (stalemate).

---

## 9. Dépendances

### Python Packages

```bash
pip install python-chess
```

Optionnel pour les tests :
```bash
pip install pytest pytest-asyncio
```

### Binaire Système (Optionnel)

Stockfish n'est **pas requis** — le plugin fonctionne entièrement avec le fallback Sunfish. Pour une force de jeu supérieure :

```bash
# Debian/Ubuntu/Arch
sudo apt install stockfish
# macOS
brew install stockfish
```

### Valves (Configuration Plugin)

```python
class Valves(BaseModel):
    stockfish_path: str = Field(default="stockfish", description="Chemin vers l'exécutable Stockfish")
    default_difficulty: int = Field(default=10, ge=1, le=20, description="Niveau de difficulté par défaut (1-20)")
    max_analysis_depth: int = Field(default=15, ge=5, le=25, description="Profondeur d'analyse max")
    board_size: int = Field(default=480, ge=240, le=960, description="Taille de l'image en pixels")
```

---

## Notes d'Implémentation

1. **Nom du module** : Le fichier principal s'appelle `chitranj.py` (pas `chess.py`) pour éviter un conflit avec le package `python-chess`.
2. **Performance** : Le rendu SVG est instantané. L'appel au moteur prend ~100ms (Sunfish) à ~1s (Stockfish). Acceptable pour un chat interactif.
3. **Fallback Sunfish** : Si Stockfish n'est pas trouvé, le plugin bascule automatiquement sur Sunfish (moteur pur Python, ~430 lignes dans `sunfish.py`). Aucune installation binaire requise.
4. **Statelessness** : L'état de la partie est entièrement géré par le FEN passé dans le contexte conversationnel du LLM. Pas de stockage côté serveur.
5. **Sécurité** : Le path Stockfish est validé (pas d'injection de commande). `subprocess` est utilisé via `python-chess`, pas d'appel `os.system`.
6. **Internationalisation** : Les messages de succès sont en français. Les erreurs critiques sont bilingues FR/AR via `error_handler`.
7. **Logging** : Logging standard Python (`logging.getLogger(__name__)`), pas de print.
