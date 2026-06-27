"""
title: Flashcards
author: Badreddine
description: Interactive multiple-choice flashcard sessions — self-contained HTML iframe with brand-consistent 3D-less UI. Build a deck of questions with options, validate understanding, export results.
requirements: fastapi
version: 1.0.0
"""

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
        # json.dumps doesn't escape < > & by default with ensure_ascii=False.
        # Escape < to \u003c to neutralize XSS in the embedded JSON (prevents
        # </script> from breaking out of the script tag).
        deck_json = json.dumps(session_deck, ensure_ascii=False).replace("<", "\\u003c")
        title_json = json.dumps(title, ensure_ascii=False).replace("<", "\\u003c")
        html = self._render_html(deck_json, title_json)
        return HTMLResponse(content=html, headers={"Content-Disposition": "inline"})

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
#card-area {{
  background: var(--card-light);
  border: 1px solid var(--border-light);
  border-radius: 12px;
  padding: 20px;
  display: flex;
  flex-direction: column;
  gap: 16px;
}}
#question {{
  text-align: center;
  padding: 12px 0;
}}
#options {{
  display: flex;
  flex-direction: column;
  gap: 10px;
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
#feedback {{
  background: var(--soft-linen);
  border-left: 4px solid var(--mocha);
  padding: 12px;
  border-radius: 6px;
}}
@media (prefers-color-scheme: dark) {{
  #feedback {{ border-left-color: var(--pale-oak); }}
}}
#feedback-label {{
  font-size: 0.85rem;
  font-weight: 600;
  margin-bottom: 4px;
  opacity: 0.8;
}}
#explanation {{
  font-size: clamp(0.9rem, 2.5vw, 1.05rem);
}}
#hint-area {{
  background: var(--soft-linen);
  border-left: 4px solid var(--pale-oak);
  padding: 12px;
  border-radius: 6px;
}}
#hint-label {{
  font-size: 0.85rem;
  font-weight: 600;
  margin-bottom: 4px;
  opacity: 0.8;
}}
#hint-text {{
  font-size: clamp(0.9rem, 2.5vw, 1.05rem);
}}
#grades-wrap {{
  display: flex;
  flex-direction: column;
  gap: 8px;
  align-items: center;
}}
#grades-label {{
  font-size: 0.9rem;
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
  height: 44px;
  border: 1px solid var(--border-light);
  border-radius: 8px;
  font-family: 'Lexend Deca', 'Archivo', system-ui, sans-serif;
  font-size: 1rem;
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
  <main id="card-area">
    <div id="question" class="card-text" dir="auto"></div>
    <div id="options" role="group" aria-label="Options de réponse"></div>
    <div id="hint-area" hidden>
      <div id="hint-label">Indice</div>
      <div id="hint-text" class="card-text" dir="auto"></div>
    </div>
    <div id="feedback" hidden>
      <div id="feedback-label">Explication</div>
      <div id="explanation" class="card-text" dir="auto"></div>
    </div>
    <div id="grades-wrap" hidden>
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
  </main>
  <footer>
    {hint_btn}
    <span id="keyboard-hint">0-5: grader · H: indice · R: restart · Esc: export</span>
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
  const DECK = JSON.parse({deck_json});
  const TITLE = JSON.parse({title_json});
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
    document.getElementById('card-area').hidden = false;
    document.querySelector('footer').hidden = false;
    showCard();
  }}

  function showCard() {{
    if (state.queue.length === 0) return endSession();
    const id = state.queue[0];
    const c = state.cards[id];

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
    document.getElementById('feedback').hidden = true;
    document.getElementById('grades-wrap').hidden = true;
    const hintBtn = document.getElementById('hint-btn');
    if (hintBtn) hintBtn.disabled = false;

    updateProgress();
    reportHeight();
  }}

  function selectOption(i) {{
    const id = state.queue[0];
    const c = state.cards[id];
    c.selected_index = i;

    const buttons = document.querySelectorAll('#options .option');
    buttons.forEach((btn, idx) => {{
      btn.disabled = true;
      if (idx === c.correct_index) btn.classList.add('correct');
      if (idx === i && idx !== c.correct_index) btn.classList.add('incorrect');
    }});

    if (c.back) {{
      document.getElementById('explanation').textContent = c.back;
      document.getElementById('feedback').hidden = false;
    }}

    document.getElementById('grades-wrap').hidden = false;
    const hintBtn = document.getElementById('hint-btn');
    if (hintBtn) hintBtn.disabled = true;

    // Focus first grade button for keyboard flow
    const firstGrade = document.querySelector('.grade');
    if (firstGrade) firstGrade.focus();

    reportHeight();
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
    document.getElementById('card-area').hidden = true;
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
    if (e.key >= '0' && e.key <= '5') {{
      const g = parseInt(e.key, 10);
      const gradesWrap = document.getElementById('grades-wrap');
      if (!gradesWrap.hidden) grade(g);
    }} else if (e.key === 'h' || e.key === 'H') {{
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