"""
title: Flashcards
author: Badreddine
description: Interactive multiple-choice flashcard sessions — self-contained HTML iframe with brand-consistent 3D-flip UI. Build a deck of questions with options, flip to reveal the answer, validate understanding, export results.
requirements: fastapi
version: 1.0.0
"""

import html as html_mod
import json
from typing import Callable, Optional

from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field


class Tools:
    class Valves(BaseModel):
        priority: int = Field(
            default=0,
            description="Tool priority for the LLM (lower runs first).",
        )
        cards_per_session: int = Field(
            default=10,
            description="Maximum cards per session.",
        )
        show_hints: bool = Field(
            default=True,
            description="Enable the hint button when a card has a hint.",
        )

    def __init__(self):
        self.valves = self.Valves()

    async def start_flashcard_session(
        self,
        deck: list,
        title: str = "",
        __event_emitter__: Optional[Callable] = None,
    ) -> HTMLResponse:
        """Build a self-contained interactive multiple-choice flashcard session.

        Args:
            deck: List of cards. Each card:
                  {"id": str, "front": str, "options": [str, ...],
                   "correct_index": int, "back": str?, "hint": str?}.
                  The LLM constructs this from the concept being validated.
            title: Optional session title shown in the header.

        Returns:
            HTMLResponse: full HTML document (inline CSS+JS) embedded as an iframe by OpenWebUI.
        """
        session_deck = list(deck[: self.valves.cards_per_session])
        # Validate: each card must have a question (front) and at least 2 options.
        # Without this check, an LLM sending the old {front, back} format silently
        # produces a blank card with zero clickable options.
        errors = []
        for i, card in enumerate(session_deck):
            if not isinstance(card, dict):
                errors.append(f"Carte #{i + 1} : format invalide (objet attendu).")
                continue
            if not card.get("front"):
                errors.append(f"Carte #{i + 1} : champ 'front' (question) manquant.")
            opts = card.get("options")
            if not isinstance(opts, list) or len(opts) < 2:
                errors.append(
                    f"Carte #{i + 1} : champ 'options' invalide "
                    f"(attendu : liste de 2 à 6 chaînes, reçu : {opts!r})."
                )
                continue
            ci = card.get("correct_index")
            if not isinstance(ci, int) or ci < 0 or ci >= len(opts):
                errors.append(
                    f"Carte #{i + 1} : 'correct_index' invalide "
                    f"(attendu : entier entre 0 et {len(opts) - 1}, reçu : {ci!r})."
                )
        if errors:
            html = self._render_error_html(errors)
            return HTMLResponse(content=html, headers={"Content-Disposition": "inline"})
        # json.dumps doesn't escape < > & by default with ensure_ascii=False.
        # Escape < to \u003c to neutralize XSS in the embedded JSON (prevents
        # </script> from breaking out of the script tag).
        deck_json = json.dumps(session_deck, ensure_ascii=False).replace("<", "\\u003c")
        title_json = json.dumps(title, ensure_ascii=False).replace("<", "\\u003c")
        html = self._render_html(deck_json, title_json)
        return HTMLResponse(content=html, headers={"Content-Disposition": "inline"})

    def _render_error_html(self, errors: list) -> str:
        """Render a clear error page when the deck is malformed (missing options, etc.)."""
        # Build error list items safely via textContent (XSS-safe).
        items_html = "".join(
            f"<li>{html_mod.escape(e)}</li>" for e in errors
        )
        return f"""<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Flashcards — Erreur</title>
<style>
:root {{
  --bg-light: #f5efe6;
  --card-light: #fff8ed;
  --text-light: #3d2b20;
  --border-light: #d4c4b4;
  --error-bg: #3d2b20;
  --error-text: #fff8ed;
}}
@media (prefers-color-scheme: dark) {{
  :root {{
    --bg-light: #171717;
    --card-light: #262626;
    --text-light: #fff8ed;
    --border-light: #3d2b20;
  }}
}}
* {{ box-sizing: border-box; margin: 0; padding: 0; }}
html, body {{
  background: var(--bg-light);
  color: var(--text-light);
  font-family: 'Lexend Deca', 'Archivo', system-ui, sans-serif;
  padding: 8px;
}}
#app {{
  max-width: 720px;
  margin: 0 auto;
  display: flex;
  flex-direction: column;
  gap: 12px;
}}
#error-card {{
  background: var(--card-light);
  border: 2px solid var(--error-bg);
  border-radius: 12px;
  padding: 20px;
  display: flex;
  flex-direction: column;
  gap: 12px;
}}
#error-badge {{
  background: var(--error-bg);
  color: var(--error-text);
  padding: 8px 12px;
  border-radius: 6px;
  font-weight: 700;
  font-size: 1rem;
  display: inline-block;
  width: fit-content;
}}
#error-title {{
  font-size: 1.15rem;
  font-weight: 600;
}}
#error-intro {{
  font-size: 0.9rem;
  opacity: 0.85;
  line-height: 1.5;
}}
#error-list {{
  list-style: disc;
  padding-left: 20px;
  font-size: 0.9rem;
  line-height: 1.5;
}}
#error-example {{
  background: var(--bg-light);
  border: 1px solid var(--border-light);
  border-radius: 6px;
  padding: 12px;
  font-family: 'Harmattan', 'Vazirmatn', monospace, sans-serif;
  font-size: 0.85rem;
  white-space: pre-wrap;
  overflow-x: auto;
}}
</style>
</head>
<body>
<div id="app">
  <div id="error-card">
    <div id="error-badge">⚠ Erreur de deck</div>
    <div id="error-title">Le deck de flashcards est invalide</div>
    <div id="error-intro">
      Le LLM a envoyé un deck qui ne respecte pas le schéma QCM attendu.
      Chaque carte doit être un QCM (question + options + index de la bonne réponse).
    </div>
    <ul id="error-list">{items_html}</ul>
    <div id="error-example">Schéma attendu pour chaque carte :
{{
  "id": "c1",
  "front": "Question ?",
  "options": ["Choix A", "Choix B", "Choix C", "Choix D"],
  "correct_index": 1,
  "back": "Explication (optionnelle)",
  "hint": "Indice (optionnel)"
}}</div>
  </div>
</div>
</body>
</html>"""

    def _render_html(self, deck_json: str, title_json: str) -> str:
        show_hints = bool(self.valves.show_hints)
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
  --bg-light: #f5efe6;
  --card-light: #fff8ed;
  --text-light: #3d2b20;
  --border-light: #d4c4b4;
  --bg-dark: #171717;
  --card-dark: #262626;
  --text-dark: #fff8ed;
  --border-dark: #3d2b20;
  --mocha: #4a3a30;
  --mocha-mid: #6b5345;
  --pale-oak: #d4c4b4;
  --soft-linen: #ebe4da;
  --floral-white: #fff8ed;
  --dark-coffee: #3d2b20;
  --correct-bg: #ebe4da;
  --correct-border: #4a3a30;
  --correct-text: #3d2b20;
  --incorrect-bg: #3d2b20;
  --incorrect-border: #3d2b20;
  --incorrect-text: #fff8ed;
}}
@media (prefers-color-scheme: dark) {{
  :root {{
    --bg-light: #171717;
    --card-light: #262626;
    --text-light: #fff8ed;
    --border-light: #3d2b20;
    --correct-bg: #d4c4b4;
    --correct-border: #d4c4b4;
    --correct-text: #3d2b20;
    --incorrect-bg: #262626;
    --incorrect-border: #d4c4b4;
    --incorrect-text: #d4c4b4;
  }}
}}
* {{ box-sizing: border-box; margin: 0; padding: 0; }}
html, body {{
  background: var(--bg-light);
  color: var(--text-light);
  font-family: 'Lexend Deca', 'Archivo', system-ui, sans-serif;
  padding: 8px;
}}
.card-text {{
  font-family: 'Harmattan', 'Vazirmatn', system-ui, sans-serif;
  font-size: clamp(1rem, 4vw, 1.5rem);
  line-height: 1.4;
}}
#app {{
  max-width: 720px;
  margin: 0 auto;
  display: flex;
  flex-direction: column;
  gap: 16px;
}}
header {{
  display: flex;
  flex-direction: column;
  gap: 8px;
}}
#title {{
  font-size: clamp(1.1rem, 3vw, 1.4rem);
  font-weight: 600;
  text-align: center;
}}
#progress-wrap {{
  width: 100%;
  height: 6px;
  background: var(--soft-linen);
  border-radius: 3px;
  overflow: hidden;
}}
#progress-bar {{
  height: 100%;
  background: var(--mocha);
  width: 0%;
  transition: width 0.3s ease;
}}
@media (prefers-color-scheme: dark) {{
  #progress-bar {{ background: var(--pale-oak); }}
}}
#counter {{
  text-align: center;
  font-size: 0.9rem;
  opacity: 0.75;
}}
#card-stage {{
  perspective: 1000px;
  min-height: 320px;
  position: relative;
}}
#card {{
  position: relative;
  width: 100%;
  min-height: 320px;
  transform-style: preserve-3d;
  transition: transform 0.6s cubic-bezier(0.4, 0, 0.2, 1);
}}
#card.flipped {{ transform: rotateY(180deg); }}
.face {{
  position: absolute;
  inset: 0;
  backface-visibility: hidden;
  -webkit-backface-visibility: hidden;
  background: var(--card-light);
  border: 1px solid var(--border-light);
  border-radius: 12px;
  padding: 20px;
  display: flex;
  flex-direction: column;
  gap: 14px;
}}
.face.front {{ transform: rotateY(0deg); }}
.face.back {{ transform: rotateY(180deg); }}
#question {{
  text-align: center;
  padding: 8px 0;
}}
#options {{
  display: flex;
  flex-direction: column;
  gap: 10px;
  flex: 1;
}}
.option {{
  background: var(--card-light);
  color: var(--text-light);
  border: 2px solid var(--border-light);
  border-radius: 8px;
  padding: 12px 16px;
  font-family: 'Harmattan', 'Vazirmatn', system-ui, sans-serif;
  font-size: clamp(0.95rem, 2.5vw, 1.1rem);
  text-align: left;
  cursor: pointer;
  transition: border-color 0.15s ease, background 0.15s ease;
}}
.option:hover:not(:disabled) {{
  border-color: var(--mocha);
}}
.option:focus-visible {{
  outline: 2px solid var(--pale-oak);
  outline-offset: 2px;
}}
.option:disabled {{
  cursor: not-allowed;
}}
.option.correct {{
  background: var(--correct-bg);
  border-color: var(--correct-border);
  color: var(--correct-text);
  font-weight: 600;
}}
.option.incorrect {{
  background: var(--incorrect-bg);
  border-color: var(--incorrect-border);
  color: var(--incorrect-text);
}}
#result-badge {{
  text-align: center;
  font-size: clamp(1.1rem, 3vw, 1.3rem);
  font-weight: 700;
  padding: 8px;
  border-radius: 8px;
}}
#result-badge.correct {{
  background: var(--correct-bg);
  color: var(--correct-text);
}}
#result-badge.incorrect {{
  background: var(--incorrect-bg);
  color: var(--incorrect-text);
}}
#answer-reveal {{
  display: flex;
  flex-direction: column;
  gap: 10px;
  flex: 1;
}}
.answer-line {{
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding: 8px 10px;
  border-radius: 6px;
  border-left: 3px solid var(--border-light);
}}
.answer-line.your-pick {{
  border-left-color: var(--mocha);
  background: var(--soft-linen);
}}
.answer-line.correct-pick {{
  border-left-color: var(--correct-border);
  background: var(--correct-bg);
  font-weight: 600;
}}
@media (prefers-color-scheme: dark) {{
  .answer-line.your-pick {{ border-left-color: var(--pale-oak); }}
  .answer-line.correct-pick {{ border-left-color: var(--pale-oak); }}
}}
.answer-label {{
  font-size: 0.8rem;
  opacity: 0.75;
  font-weight: 600;
}}
.answer-text {{
  font-family: 'Harmattan', 'Vazirmatn', system-ui, sans-serif;
  font-size: clamp(0.95rem, 2.5vw, 1.05rem);
}}
#explanation {{
  background: var(--soft-linen);
  border-left: 4px solid var(--mocha);
  padding: 10px 12px;
  border-radius: 6px;
  font-family: 'Harmattan', 'Vazirmatn', system-ui, sans-serif;
  font-size: clamp(0.9rem, 2.5vw, 1rem);
}}
@media (prefers-color-scheme: dark) {{
  #explanation {{ border-left-color: var(--pale-oak); }}
}}
#hint-area {{
  background: var(--soft-linen);
  border-left: 4px solid var(--pale-oak);
  padding: 10px 12px;
  border-radius: 6px;
}}
#hint-label {{
  font-size: 0.85rem;
  font-weight: 600;
  margin-bottom: 4px;
  opacity: 0.8;
}}
#hint-text {{
  font-family: 'Harmattan', 'Vazirmatn', system-ui, sans-serif;
  font-size: clamp(0.9rem, 2.5vw, 1.05rem);
}}
#grades-wrap {{
  display: flex;
  flex-direction: column;
  gap: 6px;
  align-items: center;
}}
#grades-label {{
  font-size: 0.85rem;
  opacity: 0.8;
  text-align: center;
}}
#grades {{
  display: flex;
  gap: 6px;
  flex-wrap: wrap;
  justify-content: center;
}}
.grade {{
  min-width: 44px;
  height: 40px;
  border: 1px solid var(--border-light);
  border-radius: 8px;
  font-family: 'Lexend Deca', 'Archivo', system-ui, sans-serif;
  font-size: 0.95rem;
  font-weight: 600;
  cursor: pointer;
  transition: transform 0.1s ease;
}}
.grade:hover {{ transform: translateY(-1px); }}
.grade:focus-visible {{
  outline: 2px solid var(--pale-oak);
  outline-offset: 2px;
}}
.grade[data-grade="0"] {{ background: var(--dark-coffee); color: var(--floral-white); }}
.grade[data-grade="1"] {{ background: var(--mocha); color: var(--floral-white); }}
.grade[data-grade="2"] {{ background: var(--mocha-mid); color: var(--floral-white); }}
.grade[data-grade="3"] {{ background: var(--pale-oak); color: var(--dark-coffee); }}
.grade[data-grade="4"] {{ background: var(--soft-linen); color: var(--dark-coffee); }}
.grade[data-grade="5"] {{ background: var(--floral-white); color: var(--dark-coffee); }}
@media (prefers-color-scheme: dark) {{
  .grade[data-grade="0"] {{ background: #171717; color: var(--pale-oak); }}
  .grade[data-grade="1"] {{ background: #262626; color: var(--pale-oak); }}
  .grade[data-grade="2"] {{ background: var(--dark-coffee); color: var(--pale-oak); }}
  .grade[data-grade="3"] {{ background: var(--pale-oak); color: var(--dark-coffee); }}
  .grade[data-grade="4"] {{ background: var(--soft-linen); color: var(--dark-coffee); }}
  .grade[data-grade="5"] {{ background: var(--floral-white); color: var(--dark-coffee); }}
}}
footer {{
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  font-size: 0.8rem;
  opacity: 0.7;
}}
#hint-btn {{
  background: transparent;
  color: var(--text-light);
  border: 1px solid var(--pale-oak);
  border-radius: 6px;
  padding: 6px 12px;
  font-family: 'Lexend Deca', 'Archivo', system-ui, sans-serif;
  font-size: 0.85rem;
  cursor: pointer;
}}
#hint-btn:disabled {{ opacity: 0.4; cursor: not-allowed; }}
#hint-btn:focus-visible {{
  outline: 2px solid var(--pale-oak);
  outline-offset: 2px;
}}
#summary {{
  background: var(--card-light);
  border: 1px solid var(--border-light);
  border-radius: 12px;
  padding: 20px;
  display: flex;
  flex-direction: column;
  gap: 12px;
}}
#summary h2 {{
  font-size: 1.2rem;
  text-align: center;
}}
#summary-stats {{
  text-align: center;
  font-size: 0.95rem;
}}
#summary-list {{
  list-style: none;
  display: flex;
  flex-direction: column;
  gap: 6px;
  max-height: 300px;
  overflow-y: auto;
}}
#summary-list li {{
  padding: 8px;
  border-bottom: 1px solid var(--border-light);
  font-size: 0.9rem;
}}
#summary-actions {{
  display: flex;
  gap: 8px;
  justify-content: center;
  flex-wrap: wrap;
}}
.btn-primary {{
  background: var(--mocha);
  color: var(--floral-white);
  border: none;
  border-radius: 8px;
  padding: 10px 20px;
  font-family: 'Lexend Deca', 'Archivo', system-ui, sans-serif;
  font-size: 0.95rem;
  font-weight: 600;
  cursor: pointer;
}}
.btn-primary:focus-visible {{
  outline: 2px solid var(--pale-oak);
  outline-offset: 2px;
}}
@media (prefers-color-scheme: dark) {{
  .btn-primary {{ background: var(--pale-oak); color: var(--dark-coffee); }}
}}
.btn-secondary {{
  background: transparent;
  color: var(--text-light);
  border: 1px solid var(--pale-oak);
  border-radius: 8px;
  padding: 10px 20px;
  font-family: 'Lexend Deca', 'Archivo', system-ui, sans-serif;
  font-size: 0.95rem;
  cursor: pointer;
}}
.btn-secondary:focus-visible {{
  outline: 2px solid var(--pale-oak);
  outline-offset: 2px;
}}
@media (prefers-reduced-motion: reduce) {{
  #card {{ transition: none !important; }}
  * {{ transition: none !important; }}
}}
</style>
</head>
<body>
<div id="app">
  <header>
    <h1 id="title" dir="auto"></h1>
    <div id="progress-wrap"><div id="progress-bar"></div></div>
    <div id="counter"></div>
  </header>
  <div id="card-stage">
    <div id="card">
      <div class="face front">
        <div id="question" class="card-text" dir="auto"></div>
        <div id="options" role="group" aria-label="Options de réponse"></div>
        <div id="hint-area" hidden>
          <div id="hint-label">Indice</div>
          <div id="hint-text" class="card-text" dir="auto"></div>
        </div>
      </div>
      <div class="face back">
        <div id="result-badge"></div>
        <div id="answer-reveal"></div>
        <div id="explanation" class="card-text" dir="auto" hidden></div>
        <div id="grades-wrap">
          <div id="grades-label">Évaluez votre confiance :</div>
          <div id="grades">
            <button class="grade" data-grade="0" type="button" aria-label="Note 0 - aucune idée">0</button>
            <button class="grade" data-grade="1" type="button" aria-label="Note 1">1</button>
            <button class="grade" data-grade="2" type="button" aria-label="Note 2">2</button>
            <button class="grade" data-grade="3" type="button" aria-label="Note 3">3</button>
            <button class="grade" data-grade="4" type="button" aria-label="Note 4">4</button>
            <button class="grade" data-grade="5" type="button" aria-label="Note 5 - parfait">5</button>
          </div>
        </div>
      </div>
    </div>
  </div>
  <footer>
    {hint_btn}
    <span id="keyboard-hint">1-9 choisir · 0-5 noter · H indice · R recommencer · Esc exporter</span>
  </footer>
  <div id="summary" hidden>
    <h2>Session terminée</h2>
    <div id="summary-stats"></div>
    <ul id="summary-list"></ul>
    <div id="summary-actions">
      <button id="restart-btn" class="btn-primary" type="button">Recommencer</button>
      <button id="export-btn" class="btn-secondary" type="button">Exporter</button>
    </div>
  </div>
</div>
<script>
(function() {{
  // deck_json is already valid JSON (output of json.dumps with ensure_ascii=False).
  // Embed directly as a JS literal — no JSON.parse needed. The `<` escaping
  // (to \u003c) prevents <\/script> injection. json.dumps already escapes `"`.
  const DECK = {deck_json};
  const TITLE = {title_json};
  const SHOW_HINTS = {str(show_hints).lower()};

  const state = {{
    queue: [],
    cards: {{}},
    mastered: 0,
    total: 0,
  }};

  // Build card index from deck
  DECK.forEach((c, i) => {{
    const id = c.id || ('c' + i);
    state.cards[id] = {{
      id: id,
      front: c.front || '',
      options: c.options || [],
      correct_index: typeof c.correct_index === 'number' ? c.correct_index : 0,
      back: c.back || '',
      hint: c.hint || '',
      selected_index: null,
      grade: null,
      mastered: false,
      attempts: 0,
    }};
  }});

  function init() {{
    state.queue = Object.keys(state.cards);
    state.total = state.queue.length;
    state.mastered = 0;
    // Reset all card states
    Object.values(state.cards).forEach(c => {{
      c.selected_index = null;
      c.grade = null;
      c.mastered = false;
      c.attempts = 0;
    }});
    document.getElementById('title').textContent = TITLE || 'Flashcards';
    document.getElementById('summary').hidden = true;
    document.getElementById('card-stage').hidden = false;
    document.querySelector('footer').hidden = false;
    document.getElementById('card').classList.remove('flipped');
    showCard();
  }}

  function showCard() {{
    if (state.queue.length === 0) return endSession();
    const id = state.queue[0];
    const c = state.cards[id];

    // Reset flip
    document.getElementById('card').classList.remove('flipped');

    // Front face
    document.getElementById('question').textContent = c.front;
    document.getElementById('counter').textContent =
      'Carte ' + (state.total - state.queue.length + 1) + ' / ' + state.total;

    const opts = document.getElementById('options');
    opts.innerHTML = '';
    c.options.forEach((opt, i) => {{
      const btn = document.createElement('button');
      btn.className = 'option';
      btn.type = 'button';
      btn.dataset.index = String(i);
      btn.dir = 'auto';
      btn.setAttribute('role', 'button');
      btn.setAttribute('aria-label', 'Option ' + (i + 1) + ': ' + opt);
      btn.appendChild(document.createTextNode(opt));
      btn.addEventListener('click', () => selectOption(i));
      opts.appendChild(btn);
    }});

    document.getElementById('hint-area').hidden = true;
    const hintBtn = document.getElementById('hint-btn');
    if (hintBtn) hintBtn.disabled = false;

    updateProgress();
    // Report height after flip reset + DOM update
    requestAnimationFrame(reportHeight);
  }}

  function selectOption(i) {{
    const id = state.queue[0];
    const c = state.cards[id];
    c.selected_index = i;

    const isCorrect = i === c.correct_index;

    // Populate back face
    const badge = document.getElementById('result-badge');
    badge.className = isCorrect ? 'correct' : 'incorrect';
    badge.textContent = isCorrect ? '✓ Correct' : '✗ Incorrect';

    const reveal = document.getElementById('answer-reveal');
    reveal.innerHTML = '';

    // Show correct answer
    const correctLine = document.createElement('div');
    correctLine.className = 'answer-line correct-pick';
    const correctLabel = document.createElement('div');
    correctLabel.className = 'answer-label';
    correctLabel.textContent = '✓ Réponse correcte';
    const correctText = document.createElement('div');
    correctText.className = 'answer-text';
    correctText.textContent = c.options[c.correct_index];
    correctLine.appendChild(correctLabel);
    correctLine.appendChild(correctText);
    reveal.appendChild(correctLine);

    // Show user's pick if different from correct
    if (!isCorrect) {{
      const yourLine = document.createElement('div');
      yourLine.className = 'answer-line your-pick';
      const yourLabel = document.createElement('div');
      yourLabel.className = 'answer-label';
      yourLabel.textContent = '✗ Votre réponse';
      const yourText = document.createElement('div');
      yourText.className = 'answer-text';
      yourText.textContent = c.options[i];
      yourLine.appendChild(yourLabel);
      yourLine.appendChild(yourText);
      reveal.appendChild(yourLine);
    }}

    // Show explanation (back text) if present
    const expl = document.getElementById('explanation');
    if (c.back) {{
      expl.textContent = c.back;
      expl.hidden = false;
    }} else {{
      expl.hidden = true;
    }}

    // Disable option buttons
    document.querySelectorAll('#options .option').forEach(btn => {{
      btn.disabled = true;
    }});

    // Disable hint button after answering
    const hintBtn = document.getElementById('hint-btn');
    if (hintBtn) hintBtn.disabled = true;

    // Flip the card
    document.getElementById('card').classList.add('flipped');

    // Focus first grade button after flip animation
    setTimeout(() => {{
      const firstGrade = document.querySelector('.grade');
      if (firstGrade) firstGrade.focus();
      reportHeight();
    }}, 650);
  }}

  function grade(g) {{
    const id = state.queue[0];
    if (!id) return;
    const c = state.cards[id];
    c.grade = g;
    c.attempts = (c.attempts || 0) + 1;
    if (g >= 3) {{
      c.mastered = true;
      state.mastered++;
      state.queue.shift();
    }} else {{
      // Re-enqueue at the end
      state.queue.shift();
      state.queue.push(id);
    }}
    showCard();
  }}

  function showHint() {{
    const id = state.queue[0];
    if (!id) return;
    const c = state.cards[id];
    if (!c.hint) return;
    document.getElementById('hint-text').textContent = c.hint;
    document.getElementById('hint-area').hidden = false;
    reportHeight();
  }}

  function updateProgress() {{
    const done = state.total - state.queue.length;
    const pct = state.total > 0 ? (done / state.total) * 100 : 0;
    document.getElementById('progress-bar').style.width = pct + '%';
  }}

  function endSession() {{
    document.getElementById('card-stage').hidden = true;
    document.querySelector('footer').hidden = true;

    const totalGrades = Object.values(state.cards).reduce((s, c) => s + (c.grade || 0), 0);
    const gradedCount = Object.values(state.cards).filter(c => c.grade !== null).length;
    const avg = gradedCount > 0 ? (totalGrades / gradedCount).toFixed(2) : '0.00';

    const stats = document.getElementById('summary-stats');
    stats.textContent = state.mastered + ' / ' + state.total + ' maîtrisées · note moyenne ' + avg;

    const list = document.getElementById('summary-list');
    list.innerHTML = '';
    Object.values(state.cards).forEach(c => {{
      const li = document.createElement('li');
      const status = c.mastered ? 'maîtrisée' : 'à revoir';
      const correctness = c.selected_index === c.correct_index ? '✓' : '✗';
      const line = correctness + ' ' + c.front + ' — note ' + (c.grade !== null ? c.grade : '-') + ' (' + status + ', ' + c.attempts + ' essai' + (c.attempts > 1 ? 's' : '') + ')';
      li.appendChild(document.createTextNode(line));
      list.appendChild(li);
    }});

    document.getElementById('summary').hidden = false;
    reportHeight();
  }}

  function exportResults() {{
    const cards = Object.values(state.cards).map(c => ({{
      id: c.id,
      front: c.front,
      options: c.options,
      correct_index: c.correct_index,
      selected_index: c.selected_index,
      correct: c.selected_index === c.correct_index,
      grade: c.grade,
      mastered: c.mastered,
      attempts: c.attempts,
    }}));
    const payload = {{
      title: TITLE,
      timestamp: new Date().toISOString(),
      cards: cards,
    }};
    const blob = new Blob([JSON.stringify(payload, null, 2)], {{ type: 'application/json' }});
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'flashcards-' + Date.now() + '.json';
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
  }}

  // Event listeners
  document.querySelectorAll('.grade').forEach(btn => {{
    btn.addEventListener('click', () => {{
      const g = parseInt(btn.dataset.grade, 10);
      if (!isNaN(g)) grade(g);
    }});
  }});

  const hintBtn = document.getElementById('hint-btn');
  if (hintBtn) hintBtn.addEventListener('click', showHint);

  document.getElementById('restart-btn').addEventListener('click', init);
  document.getElementById('export-btn').addEventListener('click', exportResults);

  // Keyboard shortcuts
  document.addEventListener('keydown', (e) => {{
    // 1-9: select option by number (when card is on front)
    const card = document.getElementById('card');
    if (!card.classList.contains('flipped') && e.key >= '1' && e.key <= '9') {{
      const idx = parseInt(e.key, 10) - 1;
      const opts = document.querySelectorAll('#options .option');
      if (idx < opts.length) {{
        selectOption(idx);
      }}
      return;
    }}
    // 0-5: grade (when card is flipped)
    if (card.classList.contains('flipped') && e.key >= '0' && e.key <= '5') {{
      const g = parseInt(e.key, 10);
      grade(g);
      return;
    }}
    if (e.key === 'h' || e.key === 'H') {{
      if (SHOW_HINTS) showHint();
    }} else if (e.key === 'r' || e.key === 'R') {{
      init();
    }} else if (e.key === 'Escape') {{
      exportResults();
    }}
  }});

  // Height reporting for iframe
  function reportHeight() {{
    const h = document.documentElement.scrollHeight;
    if (window.parent && window.parent !== window) {{
      window.parent.postMessage({{ type: 'iframe:height', height: h }}, '*');
    }}
  }}
  window.addEventListener('load', reportHeight);
  if (typeof ResizeObserver !== 'undefined') {{
    new ResizeObserver(reportHeight).observe(document.body);
  }}

  // Start
  init();
}})();
</script>
</body>
</html>"""