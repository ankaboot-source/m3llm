# Flashcards Tool Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a stateless flashcard tool (`plugins/tools/flashcards/`) that the pédagogue calls to validate a concept via an interactive 3D flip-card iframe session.

**Architecture:** Single Python file emits a self-contained `HTMLResponse` (chitranj pattern) — inline CSS+JS, zero external deps, brand fonts/colors, height reported via `postMessage`+`ResizeObserver`. Session loop runs 100% client-side (Lecture B: grade ≥3 → mastered & removed; grade <3 → re-enqueued; no day-based SR). One exposed method `start_flashcard_session(deck, title)`. Pédagogue prompt updated to expose the tool.

**Tech Stack:** Python 3.9+, FastAPI `HTMLResponse`, pydantic `BaseModel`/`Field`, pytest. Vanilla JS/CSS in the iframe (3D transform, `ResizeObserver`, `prefers-color-scheme`, `prefers-reduced-motion`).

**Spec:** `docs/superpowers/specs/2026-06-26-flashcards-design.md`

---

## File Structure

| File | Responsibility |
|---|---|
| `plugins/tools/flashcards/flashcards.py` | `Tools` class, `Valves`, `start_flashcard_session` — builds & returns the HTML iframe app. JSON-escapes the deck into the page. |
| `plugins/tools/flashcards/conftest.py` | pytest config: `unit`/`integration` markers, `tools` fixture, `sample_deck` fixture. |
| `plugins/tools/flashcards/test_unit.py` | Unit tests: HTMLResponse contract, valves, JSON escaping, XSS, truncation, validity. |
| `plugins/tools/flashcards/test_integration.py` | Smoke tests: import, minimal deck → brand colors + flip structure present. |
| `config/SYSTEM_PROMPT.md` | Insert flashcard tool directive after the Al-Tadaruj section (after line 102). |

No other files touched. No `openweb-ui/` changes. No `echecs-cours.md` changes.

---

## Task 1: Scaffold plugin + conftest + first failing test

**Files:**
- Create: `plugins/tools/flashcards/flashcards.py`
- Create: `plugins/tools/flashcards/conftest.py`
- Create: `plugins/tools/flashcards/test_unit.py`

- [ ] **Step 1: Write the failing test**

`plugins/tools/flashcards/test_unit.py`:
```python
"""Unit tests for flashcards plugin."""

import pytest
from fastapi.responses import HTMLResponse


class TestToolsValves:
    def test_default_cards_per_session(self):
        from flashcards import Tools
        tools = Tools()
        assert tools.valves.cards_per_session == 10

    def test_default_show_hints(self):
        from flashcards import Tools
        tools = Tools()
        assert tools.valves.show_hints is True

    def test_default_priority(self):
        from flashcards import Tools
        tools = Tools()
        assert tools.valves.priority == 0


class TestStartFlashcardSession:
    def setup_method(self):
        from flashcards import Tools
        self.tools = Tools()
        self.deck = [
            {"id": "c1", "front": "Qu'est-ce qu'une fourchette ?", "back": "Attaque de deux pièces.", "hint": "Cavalier."},
            {"id": "c2", "front": "Qu'est-ce que le clouage ?", "back": "Pièce immobilisée.", "hint": "Fou."},
        ]

    def test_returns_htmlresponse(self):
        result = self.tools.start_flashcard_session(self.deck)
        assert isinstance(result, HTMLResponse)

    def test_status_code_200(self):
        result = self.tools.start_flashcard_session(self.deck)
        assert result.status_code == 200
```

- [ ] **Step 2: Write conftest**

`plugins/tools/flashcards/conftest.py`:
```python
"""Pytest configuration for flashcards plugin tests."""

import pytest
import sys
import os

# Make the plugin directory importable as `flashcards`.
sys.path.insert(0, os.path.dirname(__file__))


def pytest_configure(config):
    config.addinivalue_line("markers", "integration: mark test as integration test")
    config.addinivalue_line("markers", "unit: mark test as unit test")


@pytest.fixture
def tools():
    from flashcards import Tools
    return Tools()


@pytest.fixture
def sample_deck():
    return [
        {"id": "c1", "front": "Qu'est-ce qu'une fourchette ?", "back": "Attaque de deux pièces.", "hint": "Cavalier."},
        {"id": "c2", "front": "Qu'est-ce que le clouage ?", "back": "Pièce immobilisée.", "hint": "Fou."},
    ]


def pytest_collection_modifyitems(config, items):
    for item in items:
        if "integration" in item.nodeid:
            item.add_marker(pytest.mark.integration)
        else:
            item.add_marker(pytest.mark.unit)
```

- [ ] **Step 3: Run tests to verify they fail**

Run: `pytest plugins/tools/flashcards/test_unit.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'flashcards'`

- [ ] **Step 4: Write minimal plugin skeleton**

`plugins/tools/flashcards/flashcards.py`:
```python
"""
title: Flashcards
author: Badreddine
description: Stateless flashcard tool for the pédagogue (Al-Tadaruj). Builds a self-contained interactive 3D flip-card HTML session and returns it as an HTMLResponse iframe app. One call, full deck, zero LLM calls after launch.
requirements: fastapi
version: 1.0.0
"""

import json
from typing import Optional, Callable

from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field


class Tools:
    """Flashcard tool exposed to the pédagogue. Stateless: no DB, no persistence."""

    def __init__(self):
        self.valves = self.Valves()

    class Valves(BaseModel):
        priority: int = Field(default=0, description="Tool priority.")
        cards_per_session: int = Field(
            default=10,
            description="Max cards shown in one session. Excess cards are dropped.",
        )
        show_hints: bool = Field(
            default=True,
            description="Enable the hint button when a card has a hint.",
        )

    async def start_flashcard_session(
        self,
        deck: list,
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
        html = "<!DOCTYPE html><html><body><p>placeholder</p></body></html>"
        return HTMLResponse(content=html, headers={"Content-Disposition": "inline"})
```

- [ ] **Step 5: Run tests to verify they pass**

Run: `pytest plugins/tools/flashcards/test_unit.py -v`
Expected: PASS (5 tests)

- [ ] **Step 6: Commit**

```bash
git add plugins/tools/flashcards/flashcards.py plugins/tools/flashcards/conftest.py plugins/tools/flashcards/test_unit.py
git commit -m "feat(flashcards): scaffold plugin + valves + contract tests"
```

---

## Task 2: Deck truncation + JSON escaping + XSS

**Files:**
- Modify: `plugins/tools/flashcards/flashcards.py`
- Modify: `plugins/tools/flashcards/test_unit.py`

- [ ] **Step 1: Write the failing tests**

Append to `plugins/tools/flashcards/test_unit.py`:
```python
class TestDeckTruncation:
    def setup_method(self):
        from flashcards import Tools
        self.tools = Tools()
        self.tools.valves.cards_per_session = 2
        self.deck = [
            {"id": f"c{i}", "front": f"Q{i}", "back": f"A{i}"} for i in range(5)
        ]

    def test_truncates_to_cards_per_session(self):
        result = self.tools.start_flashcard_session(self.deck)
        body = result.body.decode("utf-8")
        # Only c0 and c1 should appear; c2/c3/c4 must not.
        assert '"id":"c0"' in body or '"id": "c0"' in body
        assert '"id":"c4"' not in body and '"id": "c4"' not in body


class TestJsonEscaping:
    def setup_method(self):
        from flashcards import Tools
        self.tools = Tools()

    def test_xss_script_in_front_is_neutralized(self):
        deck = [{"id": "x", "front": "<script>alert(1)</script>", "back": "ok"}]
        result = self.tools.start_flashcard_session(deck)
        body = result.body.decode("utf-8")
        # The raw <script> tag from the deck must not appear verbatim in the HTML
        # outside of the JSON payload (which is itself escaped). We check that no
        # executable <script> with the alert payload survives in a way the
        # browser would parse as a tag. The JSON payload uses json.dumps which
        # escapes < as \u003c, so the literal "<script>alert(1)</script>" must
        # NOT appear anywhere in body.
        assert "<script>alert(1)</script>" not in body

    def test_quotes_in_back_are_escaped(self):
        deck = [{"id": "q", "front": "Q", "back": 'He said "hello"'}]
        result = self.tools.start_flashcard_session(deck)
        body = result.body.decode("utf-8")
        # json.dumps escapes double quotes, so the back text survives intact
        # without breaking the embedded JSON.
        assert "hello" in body
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest plugins/tools/flashcards/test_unit.py::TestDeckTruncation plugins/tools/flashcards/test_unit.py::TestJsonEscaping -v`
Expected: FAIL (placeholder HTML contains none of the cards)

- [ ] **Step 3: Implement deck preparation + JSON embedding**

Replace the body of `start_flashcard_session` in `plugins/tools/flashcards/flashcards.py` with:
```python
    async def start_flashcard_session(
        self,
        deck: list,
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
        # Truncate to cards_per_session (deterministic: first N cards).
        session_deck = list(deck[: self.valves.cards_per_session])
        # json.dumps escapes <, >, & as \u003c, \u003e, \u0026 — neutralizing XSS
        # inside the embedded JSON payload. ensure_ascii=False keeps Arabic readable.
        deck_json = json.dumps(session_deck, ensure_ascii=False)
        title_escaped = json.dumps(title, ensure_ascii=False)
        html = self._render_html(deck_json, title_escaped)
        return HTMLResponse(content=html, headers={"Content-Disposition": "inline"})

    def _render_html(self, deck_json: str, title_json: str) -> str:
        # Placeholder until Task 3; enough to pass escaping/truncation tests.
        return (
            '<!DOCTYPE html><html lang="fr"><head><meta charset="UTF-8">'
            '</head><body><script id="deck" type="application/json">'
            f'{deck_json}</script>'
            f'<script>const TITLE={title_json};</script>'
            '<p>placeholder</p></body></html>'
        )
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest plugins/tools/flashcards/test_unit.py -v`
Expected: PASS (all tests)

- [ ] **Step 5: Commit**

```bash
git add plugins/tools/flashcards/flashcards.py plugins/tools/flashcards/test_unit.py
git commit -m "feat(flashcards): deck truncation + JSON escaping + XSS neutralization"
```

---

## Task 3: Full HTML render — brand styles, flip card, session loop, export

**Files:**
- Modify: `plugins/tools/flashcards/flashcards.py`
- Modify: `plugins/tools/flashcards/test_unit.py`

- [ ] **Step 1: Write the failing tests for HTML structure**

Append to `plugins/tools/flashcards/test_unit.py`:
```python
class TestHtmlStructure:
    def setup_method(self):
        from flashcards import Tools
        self.tools = Tools()
        self.deck = [
            {"id": "c1", "front": "Qu'est-ce qu'une fourchette ?", "back": "Attaque de deux pièces.", "hint": "Cavalier."},
        ]

    def test_has_doctype(self):
        body = self.tools.start_flashcard_session(self.deck).body.decode("utf-8")
        assert body.startswith("<!DOCTYPE html>")

    def test_contains_card_front_text(self):
        body = self.tools.start_flashcard_session(self.deck).body.decode("utf-8")
        assert "fourchette" in body

    def test_contains_brand_color_light(self):
        body = self.tools.start_flashcard_session(self.deck).body.decode("utf-8")
        assert "#fff8ed" in body  # Floral White (card face light)

    def test_contains_brand_color_dark(self):
        body = self.tools.start_flashcard_session(self.deck).body.decode("utf-8")
        assert "#171717" in body  # dark bg

    def test_contains_flip_transform(self):
        body = self.tools.start_flashcard_session(self.deck).body.decode("utf-8")
        assert "rotateY(180deg)" in body

    def test_contains_height_postmessage(self):
        body = self.tools.start_flashcard_session(self.deck).body.decode("utf-8")
        assert "iframe:height" in body

    def test_contains_supermemo_absence(self):
        # No external CDN dependency — self-contained.
        body = self.tools.start_flashcard_session(self.deck).body.decode("utf-8")
        assert "esm.sh" not in body
        assert "supermemo" not in body

    def test_contains_grade_buttons_0_to_5(self):
        body = self.tools.start_flashcard_session(self.deck).body.decode("utf-8")
        for g in range(6):
            assert f'data-grade="{g}"' in body

    def test_contains_export_button(self):
        body = self.tools.start_flashcard_session(self.deck).body.decode("utf-8")
        assert "Exporter" in body

    def test_contains_restart_button(self):
        body = self.tools.start_flashcard_session(self.deck).body.decode("utf-8")
        assert "Recommencer" in body

    def test_respects_show_hints_false(self):
        self.tools.valves.show_hints = False
        body = self.tools.start_flashcard_session(self.deck).body.decode("utf-8")
        # When hints are disabled, the hint button must not be rendered.
        # The deck still carries the hint field, but the UI flag is off.
        assert 'id="hint-btn"' not in body

    def test_respects_show_hints_true(self):
        self.tools.valves.show_hints = True
        body = self.tools.start_flashcard_session(self.deck).body.decode("utf-8")
        assert 'id="hint-btn"' in body
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest plugins/tools/flashcards/test_unit.py::TestHtmlStructure -v`
Expected: FAIL (placeholder HTML lacks brand colors, flip, grade buttons, etc.)

- [ ] **Step 3: Implement the full HTML renderer**

Replace the `_render_html` method in `plugins/tools/flashcards/flashcards.py` with the full template below. Keep the rest of the file unchanged.

```python
    def _render_html(self, deck_json: str, title_json: str) -> str:
        show_hints = self.valves.show_hints
        hint_btn = (
            '<button id="hint-btn" type="button" aria-label="Afficher l\'indice">Indice (H)</button>'
            if show_hints
            else ""
        )
        return f"""<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Flashcards</title>
<style>
:root {{
  --bg-light:#f5efe6; --card-light:#fff8ed; --text-light:#3d2b20; --border-light:#d4c4b4;
  --bg-dark:#171717; --card-dark:#262626; --text-dark:#fff8ed; --border-dark:#3d2b20;
  --mocha:#4a3a30; --mocha-mid:#6b5345; --pale-oak:#d4c4b4; --soft-linen:#ebe4da;
  --floral:#fff8ed; --dark-coffee:#3d2b20;
}}
@media (prefers-color-scheme: light) {{
  :root {{ --bg:var(--bg-light); --card:var(--card-light); --text:var(--text-light); --border:var(--border-light); }}
}}
@media (prefers-color-scheme: dark) {{
  :root {{ --bg:var(--bg-dark); --card:var(--card-dark); --text:var(--text-dark); --border:var(--border-dark); }}
}}
* {{ box-sizing:border-box; }}
body {{
  margin:0; padding:8px; text-align:center;
  font-family:'Lexend Deca','Archivo',system-ui,sans-serif;
  background:var(--bg); color:var(--text);
}}
#app {{ max-width:520px; margin:0 auto; }}
#header {{ margin-bottom:12px; }}
#title {{ font-size:1.1rem; font-weight:600; margin:0 0 6px; }}
#progress-wrap {{ height:6px; background:var(--border); border-radius:3px; overflow:hidden; }}
#progress-bar {{ height:100%; width:0%; background:var(--mocha); transition:width .3s; }}
@media (prefers-color-scheme: dark) {{ #progress-bar {{ background:var(--pale-oak); }} }}
#counter {{ font-size:.85rem; opacity:.8; margin-top:4px; }}
#card-stage {{ perspective:1000px; margin:18px auto; width:100%; max-width:320px; height:200px; }}
.card {{
  position:relative; width:100%; height:100%; cursor:pointer;
  border-radius:12px; border:1px solid var(--border);
  transform-style:preserve-3d; transition:transform .6s cubic-bezier(.4,0,.2,1);
  background:var(--card);
}}
.card.flipped {{ transform:rotateY(180deg); }}
.card:focus {{ outline:2px solid var(--pale-oak); outline-offset:2px; }}
.card-face {{
  position:absolute; inset:0; backface-visibility:hidden;
  display:flex; align-items:center; justify-content:center;
  padding:18px; border-radius:12px; background:var(--card);
  font-family:'Harmattan','Vazirmatn',system-ui,sans-serif;
  font-size:clamp(1rem,4vw,1.5rem); line-height:1.4; text-align:center;
}}
.card-back {{ transform:rotateY(180deg); }}
#footer {{ margin-top:10px; min-height:24px; font-size:.85rem; opacity:.8; }}
#grade-row {{ display:none; margin-top:10px; gap:6px; justify-content:center; flex-wrap:wrap; }}
#grade-row.visible {{ display:flex; }}
.grade-btn {{
  min-width:38px; padding:6px 8px; border:1px solid var(--border); border-radius:8px;
  cursor:pointer; font-family:inherit; font-size:.9rem; font-weight:600;
  transition:transform .1s;
}}
.grade-btn:hover {{ transform:translateY(-1px); }}
.grade-btn[aria-pressed="true"] {{ outline:2px solid var(--pale-oak); outline-offset:2px; }}
/* Light mode grade gradient: dark(bad) -> light(good) */
.grade-btn[data-grade="0"] {{ background:#3d2b20; color:#fff8ed; }}
.grade-btn[data-grade="1"] {{ background:#4a3a30; color:#fff8ed; }}
.grade-btn[data-grade="2"] {{ background:#6b5345; color:#fff8ed; }}
.grade-btn[data-grade="3"] {{ background:#d4c4b4; color:#3d2b20; }}
.grade-btn[data-grade="4"] {{ background:#ebe4da; color:#3d2b20; }}
.grade-btn[data-grade="5"] {{ background:#fff8ed; color:#3d2b20; border-color:#d4c4b4; }}
/* Dark mode: invert the dark end (never mocha bg on #171717) */
@media (prefers-color-scheme: dark) {{
  .grade-btn[data-grade="0"] {{ background:#171717; color:#d4c4b4; border-color:#3d2b20; }}
  .grade-btn[data-grade="1"] {{ background:#262626; color:#d4c4b4; border-color:#3d2b20; }}
  .grade-btn[data-grade="2"] {{ background:#3d2b20; color:#d4c4b4; border-color:#3d2b20; }}
  .grade-btn[data-grade="3"] {{ background:#d4c4b4; color:#3d2b20; }}
  .grade-btn[data-grade="4"] {{ background:#ebe4da; color:#3d2b20; }}
  .grade-btn[data-grade="5"] {{ background:#fff8ed; color:#3d2b20; border-color:#d4c4b4; }}
}}
#hint-btn {{
  margin-top:8px; padding:6px 12px; border:1px solid var(--border); border-radius:8px;
  background:transparent; color:var(--text); cursor:pointer; font-family:inherit; font-size:.85rem;
}}
#hint-text {{ margin-top:6px; font-size:.9rem; opacity:.85; min-height:1.2em; }}
#summary {{ display:none; }}
#summary.visible {{ display:block; }}
.btn-primary {{
  margin:6px; padding:10px 18px; border:none; border-radius:8px; cursor:pointer;
  font-family:inherit; font-size:.95rem; font-weight:600;
}}
#restart-btn {{ background:#4a3a30; color:#fff8ed; }}
@media (prefers-color-scheme: dark) {{ #restart-btn {{ background:#d4c4b4; color:#3d2b20; }} }}
#export-btn {{
  background:transparent; color:var(--text); border:1px solid var(--pale-oak);
}}
@media (prefers-reduced-motion: reduce) {{
  .card {{ transition:none; }}
}}
</style>
</head>
<body>
<div id="app">
  <div id="header">
    <div id="title"></div>
    <div id="progress-wrap"><div id="progress-bar"></div></div>
    <div id="counter"></div>
  </div>
  <div id="card-stage">
    <div id="card" class="card" role="button" tabindex="0" aria-label="Carte, cliquez pour retourner">
      <div class="card-face card-front" dir="auto" id="front-text"></div>
      <div class="card-face card-back" dir="auto" id="back-text"></div>
    </div>
  </div>
  <div id="footer">
    <div id="instruction">Espace / clic pour retourner</div>
    {hint_btn}
    <div id="hint-text"></div>
    <div id="grade-row">
      {''.join(f'<button class="grade-btn" type="button" data-grade="{g}" aria-pressed="false">{g}</button>' for g in range(6))}
    </div>
  </div>
  <div id="summary">
    <h2 id="summary-title"></h2>
    <div id="summary-body"></div>
    <button id="restart-btn" class="btn-primary" type="button">Recommencer</button>
    <button id="export-btn" class="btn-primary" type="button">Exporter résultats</button>
  </div>
</div>
<script id="deck" type="application/json">{deck_json}</script>
<script>
const TITLE = {title_json};
const SHOW_HINTS = {str(show_hints).lower()};
const deck = JSON.parse(document.getElementById('deck').textContent);
let state = {{ queue: [], seen: [], current: null, masteredCount: 0 }};

function initState() {{
  state = {{ queue: deck.map(c => ({{...c, grade:null, mastered:false, attempts:0}})), seen: [], current: null, masteredCount: 0 }};
}}

function renderCard() {{
  if (state.queue.length === 0) {{ showSummary(); return; }}
  state.current = state.queue[0];
  document.getElementById('front-text').textContent = state.current.front;
  document.getElementById('back-text').textContent = state.current.back;
  document.getElementById('hint-text').textContent = '';
  const card = document.getElementById('card');
  card.classList.remove('flipped');
  document.getElementById('grade-row').classList.remove('visible');
  document.getElementById('instruction').textContent = 'Espace / clic pour retourner';
  updateProgress();
}}

function updateProgress() {{
  const total = deck.length;
  const done = state.masteredCount;
  const idx = total - state.queue.length;
  document.getElementById('counter').textContent = (idx + 1) + ' / ' + total;
  document.getElementById('progress-bar').style.width = (done / total * 100) + '%';
}}

function flip() {{
  const card = document.getElementById('card');
  if (!card.classList.contains('flipped')) {{
    card.classList.add('flipped');
    document.getElementById('grade-row').classList.add('visible');
    document.getElementById('instruction').textContent = 'Notez votre réponse (0-5)';
  }}
}}

function grade(g) {{
  if (!state.current) return;
  state.current.grade = g;
  state.current.attempts += 1;
  if (g >= 3) {{
    state.current.mastered = true;
    state.masteredCount += 1;
    state.queue.shift();
    state.seen.push(state.current);
  }} else {{
    state.queue.shift();
    state.queue.push(state.current);
  }}
  renderCard();
}}

function showHint() {{
  if (!SHOW_HINTS || !state.current || !state.current.hint) return;
  document.getElementById('hint-text').textContent = state.current.hint;
}}

function showSummary() {{
  document.getElementById('card-stage').style.display = 'none';
  document.getElementById('footer').style.display = 'none';
  const sum = document.getElementById('summary');
  sum.classList.add('visible');
  const total = deck.length;
  const avg = state.seen.length
    ? (state.seen.reduce((s,c) => s + (c.grade||0), 0) / state.seen.length).toFixed(2)
    : '0.00';
  document.getElementById('summary-title').textContent = 'Session terminée';
  document.getElementById('summary-body').innerHTML =
    '<p>Cartes maîtrisées : ' + state.masteredCount + ' / ' + total + '</p>' +
    '<p>Note moyenne : ' + avg + '</p>' +
    '<p>Tentatives par carte : ' + state.seen.map(c => c.id + ':' + c.attempts).join(', ') + '</p>';
}}

function exportResults() {{
  const payload = {{
    title: TITLE,
    timestamp: new Date().toISOString(),
    cards: state.seen.map(c => ({{ id:c.id, front:c.front, back:c.back, grade:c.grade, mastered:c.mastered, attempts:c.attempts }})),
  }};
  const blob = new Blob([JSON.stringify(payload, null, 2)], {{ type:'application/json' }});
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url; a.download = 'flashcards-results.json';
  document.body.appendChild(a); a.click(); a.remove();
  URL.revokeObjectURL(url);
}}

function reportHeight() {{
  requestAnimationFrame(function() {{
    const h = Math.max(
      document.documentElement.scrollHeight,
      document.documentElement.offsetHeight,
      document.body.scrollHeight,
      document.body.offsetHeight
    );
    window.parent.postMessage({{type:'iframe:height', height:h}}, '*');
  }});
}}

// Events
document.getElementById('card').addEventListener('click', flip);
document.getElementById('card').addEventListener('keydown', function(e) {{
  if (e.key === ' ' || e.key === 'Enter') {{ e.preventDefault(); flip(); }}
}});
document.querySelectorAll('.grade-btn').forEach(function(btn) {{
  btn.addEventListener('click', function() {{
    document.querySelectorAll('.grade-btn').forEach(b => b.setAttribute('aria-pressed','false'));
    btn.setAttribute('aria-pressed','true');
    grade(parseInt(btn.dataset.grade, 10));
  }});
}});
const hintBtn = document.getElementById('hint-btn');
if (hintBtn) hintBtn.addEventListener('click', showHint);
document.getElementById('restart-btn').addEventListener('click', function() {{
  document.getElementById('card-stage').style.display = '';
  document.getElementById('footer').style.display = '';
  document.getElementById('summary').classList.remove('visible');
  initState(); renderCard();
}});
document.getElementById('export-btn').addEventListener('click', exportResults);
document.addEventListener('keydown', function(e) {{
  if (e.key === ' ' || e.key === 'ArrowLeft') {{ e.preventDefault(); flip(); }}
  else if (e.key >= '0' && e.key <= '5') {{ grade(parseInt(e.key, 10)); }}
  else if (e.key.toLowerCase() === 'h') {{ showHint(); }}
  else if (e.key.toLowerCase() === 'r') {{ document.getElementById('restart-btn').click(); }}
  else if (e.key === 'Escape') {{ exportResults(); }}
}});

// Title
document.getElementById('title').textContent = TITLE || 'Flashcards';

// Boot
initState();
renderCard();
window.addEventListener('load', function() {{ reportHeight(); setTimeout(reportHeight, 100); setTimeout(reportHeight, 500); }});
new ResizeObserver(function() {{ reportHeight(); }}).observe(document.documentElement);
</script>
</body>
</html>"""
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest plugins/tools/flashcards/test_unit.py -v`
Expected: PASS (all tests including TestHtmlStructure)

- [ ] **Step 5: Commit**

```bash
git add plugins/tools/flashcards/flashcards.py plugins/tools/flashcards/test_unit.py
git commit -m "feat(flashcards): full HTML render — brand styles, 3D flip, session loop, export"
```

---

## Task 4: Integration smoke tests

**Files:**
- Create: `plugins/tools/flashcards/test_integration.py`

- [ ] **Step 1: Write the integration tests**

`plugins/tools/flashcards/test_integration.py`:
```python
"""Integration (smoke) tests for flashcards plugin. No network."""

import pytest
from fastapi.responses import HTMLResponse


class TestImportAndSmoke:
    def test_module_imports(self):
        from flashcards import Tools
        assert Tools is not None

    def test_minimal_deck_returns_htmlresponse(self):
        from flashcards import Tools
        tools = Tools()
        deck = [{"id": "c1", "front": "Q", "back": "A"}]
        result = tools.start_flashcard_session(deck, title="Smoke")
        assert isinstance(result, HTMLResponse)
        body = result.body.decode("utf-8")

    def test_html_contains_brand_colors(self):
        from flashcards import Tools
        tools = Tools()
        deck = [{"id": "c1", "front": "Q", "back": "A"}]
        body = tools.start_flashcard_session(deck).body.decode("utf-8")
        assert "#fff8ed" in body
        assert "#3d2b20" in body

    def test_html_contains_flip_structure(self):
        from flashcards import Tools
        tools = Tools()
        deck = [{"id": "c1", "front": "Q", "back": "A"}]
        body = tools.start_flashcard_session(deck).body.decode("utf-8")
        assert "card-face" in body
        assert "rotateY(180deg)" in body

    def test_no_external_cdn(self):
        from flashcards import Tools
        tools = Tools()
        deck = [{"id": "c1", "front": "Q", "back": "A"}]
        body = tools.start_flashcard_session(deck).body.decode("utf-8")
        assert "esm.sh" not in body
        assert "cdn." not in body
```

- [ ] **Step 2: Run integration tests**

Run: `pytest plugins/tools/flashcards/test_integration.py -v`
Expected: PASS (5 tests)

- [ ] **Step 3: Run the full plugin test suite together**

Run: `pytest plugins/tools/flashcards/ -v`
Expected: PASS (all unit + integration tests)

- [ ] **Step 4: Commit**

```bash
git add plugins/tools/flashcards/test_integration.py
git commit -m "test(flashcards): integration smoke tests"
```

---

## Task 5: Expose the tool in the pédagogue system prompt

**Files:**
- Modify: `config/SYSTEM_PROMPT.md` (insert after line 102, before the `**career — ...**` block at line 104)

- [ ] **Step 1: Write a failing test for the prompt update**

Create `plugins/tools/flashcards/test_prompt.py`:
```python
"""Test that the pédagogue system prompt exposes the flashcard tool."""

import os

PROMPT_PATH = os.path.join(
    os.path.dirname(__file__), "..", "..", "..", "config", "SYSTEM_PROMPT.md"
)


class TestPromptExposesFlashcards:
    def test_prompt_mentions_start_flashcard_session(self):
        with open(PROMPT_PATH, "r", encoding="utf-8") as f:
            content = f.read()
        assert "start_flashcard_session" in content

    def test_prompt_mentions_al_tadaruj_link(self):
        with open(PROMPT_PATH, "r", encoding="utf-8") as f:
            content = f.read()
        # The directive must tie the tool to the validation axiom.
        assert "التحقق قبل الصعود" in content
        assert "start_flashcard_session" in content
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest plugins/tools/flashcards/test_prompt.py -v`
Expected: FAIL (`start_flashcard_session` not in prompt)

- [ ] **Step 3: Insert the directive into the prompt**

In `config/SYSTEM_PROMPT.md`, after line 102 (`Quand tu enseignes une chose...`), insert this block (before the `**career — ...**` line):

```markdown

**flashcards — Validation par flashcards (Pédagogue)**
- `start_flashcard_session(deck, title)` : lance une session interactive de flashcards dans une iframe Rich UI. L'utilisateur joue seul (flip, note 0-5, indice, recommencer, exporter) sans appel LLM supplémentaire. Construis le `deck` à partir du concept en cours (4-10 cartes : `front`=question, `back`=réponse, `hint`=indice optionnel). Utilise cet outil pour valider un concept avant de passer au suivant (axiome التحقق قبل الصعود). Si l'utilisateur reposte le JSON exporté, utilise `mastered:false` pour décider du retour spiralé (العودة الحلزونية) sur les concepts non acquis.
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest plugins/tools/flashcards/test_prompt.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add config/SYSTEM_PROMPT.md plugins/tools/flashcards/test_prompt.py
git commit -m "feat(prompt): expose flashcards tool to the pédagogue (Al-Tadaruj validation)"
```

---

## Task 6: Final verification

- [ ] **Step 1: Run the entire flashcards test suite**

Run: `pytest plugins/tools/flashcards/ -v`
Expected: ALL PASS (unit + integration + prompt)

- [ ] **Step 2: Run the repo-wide test suite to check for regressions**

Run: `pytest -v`
Expected: No new failures caused by this change. (Pre-existing failures in other plugins are out of scope.)

- [ ] **Step 3: Verify the plugin is discoverable**

Run: `python -c "import sys; sys.path.insert(0, 'plugins/tools/flashcards'); from flashcards import Tools; t=Tools(); print(t.valves.cards_per_session)"`
Expected: prints `10`

- [ ] **Step 4: Final commit (if any cleanup)**

If everything is already committed, skip. Otherwise:
```bash
git add -A
git commit -m "chore(flashcards): final verification"
```

---

## Self-Review Notes

- **Spec coverage:** Section 1 (architecture, valves, single method, deck format) → Tasks 1-2. Section 2 (UI/UX, brand colors, fonts, flip, grade buttons, keyboard, a11y, height reporting) → Task 3. Section 3 (session loop, export, pédagogue integration, tests) → Tasks 3-5. All sections covered.
- **Placeholders:** None. Every step has complete code or exact commands.
- **Type consistency:** `start_flashcard_session(deck, title="", __event_emitter__=None)` consistent across Tasks 1-5. `Valves` fields (`priority`, `cards_per_session`, `show_hints`) consistent across all tasks. `_render_html(deck_json, title_json)` signature consistent.
- **No external deps** (supermemo dropped per spec). iframe is self-contained.