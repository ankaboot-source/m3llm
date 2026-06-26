# Flashcards Tool — Design Spec

**Date:** 2026-06-26
**Status:** Approved (Sections 1-3)
**Author:** Orchestrator + user (brainstorming)

## Goal

Add a flashcard tool to m3llm, callable by the pédagogue (Al-Tadaruj universal pedagogy) to validate a concept before ascending to the next. Interactive: the user plays a full session inside an OpenWebUI Rich UI iframe without any further conversation with the LLM.

## Constraints (from brainstorming)

- **No code from scratch for non-trivial parts** — base on existing JS libraries where they genuinely add value. After research and user arbitration, the only candidate JS lib (`supermemo` for SM-2) was **dropped** because the chosen session model (Lecture B: single-session, immediate mastery, no day-based scheduling) makes the SR algorithm unnecessary. The flip-card rendering is standard CSS (3D transform), not an invention. The iframe is therefore 100% self-contained, offline, zero external deps — consistent with the chitranj pattern.
- **Stateless Python-side** — no DB, no migrations, no persistence. Session state lives in iframe JS for the session duration only.
- **Interactive** — flip/grade/hint/next/restart/export all run client-side in the iframe. Zero LLM calls after launch.
- **HTMLResponse custom** (chitranj pattern) — full `<!DOCTYPE html>` with inline CSS+JS, embedded in an iframe by OpenWebUI, height reported via `postMessage` + `ResizeObserver`.
- **Brand identity** (AGENTS.md palette + fonts from `openweb-ui/src/app.css`).
- **No new HTML files** — only CSS overrides exist; this tool emits HTML at runtime, it does not patch `app.html`.
- **Scope: pédagogue universaliste.** The chess coach (`echecs-cours.md`) is NOT modified — it keeps chitranj as its validation channel. Only `config/SYSTEM_PROMPT.md` is updated to expose the tool.

## Section 1 — Plugin Architecture & Interface

### Location

`plugins/tools/flashcards/flashcards.py` (single file, following scisearch/chitranj convention).

### Plugin class

```python
class Tools:
    def __init__(self):
        self.valves = self.Valves()

    class Valves(BaseModel):
        priority: int = Field(default=0, description=...)
        cards_per_session: int = Field(default=10, description="Max cards shown in one session. Excess cards are dropped.")
        show_hints: bool = Field(default=True, description="Enable the hint button when a card has a hint.")
```

No API keys. No `get_flashcard_help` method — the tool is self-documenting via module docstring + Field descriptions + method docstring (scisearch/chitranj pattern).

### Single exposed method

```python
async def start_flashcard_session(
    self,
    deck: list[dict],
    title: str = "",
    __event_emitter__: Optional[Callable] = None,
) -> HTMLResponse:
    """Build a self-contained interactive flashcard session and return it as an HTML iframe app.

    Args:
        deck: List of cards. Each card: {"id": str, "front": str, "back": str, "hint": str?}.
              The LLM constructs this from the concept being validated.
        title: Optional session title shown in the header.

    Returns:
        HTMLResponse: full HTML document (inline CSS+JS) embedded as an iframe by OpenWebUI.
    """
```

One-shot: the LLM calls it once with the full deck; the returned HTML contains all cards + the session logic. No further LLM calls are needed to play.

### Deck format (LLM-constructed, passed once)

```json
[
  {"id": "card1", "front": "Qu'est-ce qu'une fourchette au échecs ?", "back": "Une attaque simultanée sur deux pièces.", "hint": "Pense au cavalier."},
  {"id": "card2", "front": "...", "back": "..."}
]
```

- `id` (str, required) — stable identifier for the export.
- `front` (str, required) — question/recto.
- `back` (str, required) — answer/verso.
- `hint` (str, optional) — revealed by the hint button when `show_hints=True`.

### LLM pedagogical role

- **Before the session:** build the deck from the concept being validated (4-10 cards typical).
- **After the session (optional):** if the user pastes back the exported results JSON, read `mastered:false` entries to decide the spiral return (العودة الحلزونية) on unacquired concepts.

## Section 2 — UI/UX of the flip-card

### Layout (single viewport, no scroll during play)

```
┌─────────────────────────────────────┐
│  Header: title + progress bar + N/M │
├─────────────────────────────────────┤
│                                     │
│         3D flip card (~320×200)     │
│         (recto → flip → verso)      │
│                                     │
├─────────────────────────────────────┤
│  Footer: instruction / hint btn    │
│  After flip: grade buttons 0-5      │
└─────────────────────────────────────┘
```

Final screen: session summary + `[Recommencer]` `[Exporter résultats]` buttons.

### Flip 3D CSS

- `perspective: 1000px` on the card container.
- `.card-inner { transform-style: preserve-3d; transition: transform 0.6s cubic-bezier(0.4,0,0.2,1); }`
- `.card.flipped .card-inner { transform: rotateY(180deg); }`
- `.card-face { backface-visibility: hidden; position: absolute; inset: 0; }`
- `.card-back { transform: rotateY(180deg); }`
- `prefers-reduced-motion` → instant flip (transition: none).

### Brand colors (detected via `prefers-color-scheme`)

| Element | Light | Dark |
|---|---|---|
| iframe bg | Linen `#f5efe6` | `#171717` |
| card face | Floral White `#fff8ed` | `#262626` |
| text | Dark Coffee `#3d2b20` | Floral White `#fff8ed` |
| border | Pale Oak `#d4c4b4` | Dark Coffee `#3d2b20` |

### Brand fonts (self-hosted in OpenWebUI at `/assets/fonts/`)

- UI / labels / title: `'Lexend Deca', 'Archivo', sans-serif`
- Card text (FR + AR): `'Harmattan', 'Vazirmatn', sans-serif`
- Fallback: `system-ui` if offline.

### Grade buttons — brand color mapping (gradient dark=bad → light=good)

| Grade | Light bg / text | Dark bg / text |
|---|---|---|
| G0 | Dark Coffee `#3d2b20` / Floral White | `#171717` / Pale Oak |
| G1 | Deep Mocha `#4a3a30` / Floral White | `#262626` / Pale Oak |
| G2 | mid mocha `#6b5345` / Floral White | `#3d2b20` / Pale Oak |
| G3 | Pale Oak `#d4c4b4` / Dark Coffee | `#d4c4b4` / Dark Coffee |
| G4 | Soft Linen `#ebe4da` / Dark Coffee | `#ebe4da` / Dark Coffee |
| G5 | Floral White `#fff8ed` / Dark Coffee | `#fff8ed` / Dark Coffee |

Dark-mode rule (AGENTS.md): never use Deep Mocha / Dark Coffee as a button bg on `#171717` (low contrast). Dark mode inverts the dark end of the gradient to neutral-dark `#262626`/`#3d2b20` with Pale Oak text.

### Primary / secondary buttons

- **Recommencer** (primary): Deep Mocha `#4a3a30` bg + Floral White text (light) / Pale Oak `#d4c4b4` bg + Dark Coffee text (dark) — standard inversion.
- **Exporter résultats** (secondary): Pale Oak border + transparent bg, Dark Coffee text (light) / Pale Oak border + transparent bg, Floral White text (dark).

### RTL & typography

- `dir="auto"` on both card faces (auto-detects Arabic vs French).
- Fluid card text size: `clamp(1rem, 4vw, 1.5rem)`.

### Keyboard shortcuts

- `Space` / `←` — flip the card.
- `0`-`5` — grade the current card (after flip).
- `H` — reveal hint.
- `R` — restart session.
- `Esc` — export results.

### Accessibility

- Card: `role="button"`, `aria-label="Carte, cliquez pour retourner"`, `tabindex="0"`.
- Grade buttons: `aria-pressed` toggled when selected.
- Focus outline: Pale Oak `#d4c4b4` (visible on both light and dark).
- `prefers-reduced-motion` → instant flip.

### Height reporting (chitranj pattern, see `chitranj.py:1540-1559`)

- On load: `window.parent.postMessage({type:'iframe:height', height: document.body.scrollHeight}, '*')`.
- `ResizeObserver` on the card container → re-post on size change.
- Body padding `8px`; **no** `min-height: 100dvh` on body (avoids feedback loop with the ResizeObserver).

## Section 3 — Session logic & pédagogue integration

### 3.1 — Session loop (Lecture B: immediate mastery, no day-based scheduling)

**Per-card state** (in-memory JS, module closure):

```js
{ id, front, back, hint, grade: null, mastered: false, attempts: 0 }
```

**Flow:**

1. **Initial queue:** `cards_per_session` cards from the deck. If `deck.length > cards_per_session`, take the first `cards_per_session` (deterministic; the LLM is expected to order by priority). If `deck.length <= cards_per_session`, use all.
2. **For each card in the queue:**
   - Show recto.
   - User flips (Space/←/click) → verso + grade buttons 0-5.
   - User grades (0-5 / click):
     - `grade >= 3` → `mastered = true`, card removed from the queue.
     - `grade < 3`  → `attempts++`, card **re-enqueued at the end** of the queue for another pass in the same session.
   - Next card.
3. **Hint:** button / `H` reveals `card.hint` if `show_hints === true` and `card.hint` is non-empty. Does not affect the grade.
4. **End of session** (queue empty or all cards mastered): summary screen with:
   - Cards seen, cards mastered, average grade, attempts per card.
   - `[Recommencer]` — relaunch with the same deck, state reset.
   - `[Exporter résultats]` — generates a `data:` URI JSON download:

```json
{
  "title": "...",
  "timestamp": "ISO-8601",
  "cards": [
    {"id":"...", "front":"...", "back":"...", "grade":3, "mastered":true, "attempts":1}
  ]
}
```

The user may paste this JSON back into the chat; the pédagogue reads `mastered:false` entries to decide the spiral return (العودة الحلزونية) on unacquired concepts.

**No persistence, no days, no efactor.** "Spacing" comes from the conversation: the user relaunches a session later, and the pédagogue rebuilds the deck taking the previous JSON into account if reposted.

### 3.2 — Pédagogue integration (Al-Tadaruj)

**`config/SYSTEM_PROMPT.md`** (pédagogue section, ~lines 93-102) — targeted modification: add `start_flashcard_session` to the list of pedagogical tools with the directive:

> « Utilise `start_flashcard_session(deck, title)` pour valider un concept avant de passer au suivant (axiome التحقق قبل الصعود). Construis le deck à partir du concept en cours (4-10 cartes : front=question, back=réponse, hint=indice). Si l'utilisateur reposte le JSON exporté, utilise `mastered:false` pour décider du retour spiralé (العودة الحلزونية) sur les concepts non acquis. »

**No other prompt changes.** The chess coach (`config/prompts/echecs-cours.md`) is untouched — it keeps chitranj as its validation channel. The flashcard tool is available to the pédagogue universally (languages, sciences, cuisine, islam, agriculture, etc.).

### 3.3 — Tests

Convention: `test_unit.py` + `test_integration.py` per plugin.

**`plugins/tools/flashcards/test_unit.py`:**

- `start_flashcard_session` returns an `HTMLResponse` (status 200, content-type `text/html`).
- HTML contains the cards of the deck (correct JSON escaping inside the embedded payload).
- Valves respected: `cards_per_session` truncates the deck.
- XSS: a card with `<script>` in `front` is neutralized (escaped on the Python side before embedding).
- HTML validity: `<!DOCTYPE html>`, closed tags, no JS broken by special characters in front/back.

**`plugins/tools/flashcards/test_integration.py`** (smoke, no network):

- Module imports without error.
- Minimal deck → HTML contains the brand colors and the flip-card structure.

No browser-side JS test (no headless harness in the repo).

## Out of scope (YAGNI)

- No spaced-repetition scheduling (days/efactor) — dropped per Lecture B.
- No persistence, no DB, no migrations.
- No chess-coach-specific integration.
- No `get_flashcard_help` method.
- No external JS library / CDN dependency.
- No new HTML files in `openweb-ui/`.
- No multi-deck management, no deck import/export formats (Anki, etc.).
- No server-side stats or analytics.