# Design : Plugin Chess pour OpenWEBUI (m3llm)

**Date** : 2025-06-02
**Autor** : OpenCode AI Agent
**Status** : Approuvé par l'utilisateur (Approche 2 "Modulaire Robuste" + outil `get_hint`)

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
├── chess.py              # Module principal (4 outils + moteur + rendu)
├── chess_pieces/         # Sprites PNG des pièces (16 fichiers, ~15 Ko)
│   ├── w_king.png
│   ├── w_queen.png
│   ├── ...
│   └── b_pawn.png
├── test_unit.py          # Tests mocks (sans Stockfish)
├── test_integration.py   # Tests end-to-end (avec Stockfish)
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

- **PNG 480x480** généré avec **Pillow** (PIL).
- Zéro dépendance externe au-delà de Pillow et des sprites embarqués.

### Palette

- **Cases claires** : `#F0D9B5`
- **Cases foncées** : `#B58863`
- **Dernier coup** : `#A6D96A` (vert semi-transparent)
- **Coordonnées** : `#666666` (gris, 12px font)
- **Fond de l'image** : `#302E2B` (fond sombre autour du plateau)

### Sprites

16 images PNG 60x60 embarquées dans `chess_pieces/` :
- `w_king.png`, `w_queen.png`, `w_rook.png`, `w_bishop.png`, `w_knight.png`, `w_pawn.png`
- `b_king.png`, `b_queen.png`, `b_rook.png`, `b_bishop.png`, `b_knight.png`, `b_pawn.png`

(Fallback : dessin Unicode si les sprites sont absents.)

### Dernier Coup

Les cases `from_square` et `to_square` du dernier coup sont surlignées en vert avec une opacité de 40%.

### Sortie

L'image est encodée en **base64** et retournée dans la réponse du tool. OpenWEBUI l'affiche nativement via markdown `![board](data:image/png;base64,...)`. Ajustement via surcharge CSS si besoin, mais le markdown standard fonctionne.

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

### `test_unit.py` (Mocks)

- Mock de `chess.engine.SimpleEngine` (pas besoin de binaire Stockfish).
- Tests de validation de coups (légal, illégal, promotion, roque).
- Tests de génération d'image avec un board `chess.Board` factice.
- Tests de mapping `difficulty_to_elo`.
- Tests de parsing FEN.

### `test_integration.py` (Stockfish Réel)

Nécessite `stockfish` installé sur le système.

- Vérifie que `start_chess_game` retourne un FEN valide + image base64 non vide.
- Joue une mini-partie complète : `1.e4 e5 2.Nf3 Nc6 3.Bb5 a6`.
- Vérifie que `make_chess_move` retourne le bon statut à chaque étape.
- Vérifie que `analyze_position` retourne une évaluation cohérente.
- Vérifie que `get_hint` retourne un coup légal.

---

## 9. Dépendances

### Python Packages

Ajouter aux dépendances du projet et à `AGENTS.md` :
```bash
pip install python-chess pillow
```

### Binaire Système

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

1. **Performance** : Le rendu Pillow + l'appel Stockfish prennent ~500ms-1s. Acceptable pour un chat interactif.
2. **Sécurité** : Le path Stockfish est validé (pas d'injection de commande). `subprocess` est utilisé via `python-chess`, pas d'appel `os.system`.
3. **Internationalisation** : Les messages de succès sont en français (langue principale du projet m3llm). Les erreurs critiques sont bilingues via `error_handler`.
4. **Logging** : Logging standard Python (`logging.getLogger(__name__)`), pas de print.
