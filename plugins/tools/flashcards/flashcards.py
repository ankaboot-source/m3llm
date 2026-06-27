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
        session_deck = list(deck[: self.valves.cards_per_session])
        # json.dumps doesn't escape < > & by default with ensure_ascii=False.
        # Escape < to \\u003c to neutralize XSS in the embedded JSON (prevents
        # </script> from breaking out of the script tag).
        deck_json = json.dumps(session_deck, ensure_ascii=False).replace("<", "\\u003c")
        title_escaped = json.dumps(title, ensure_ascii=False).replace("<", "\\u003c")
        html = self._render_html(deck_json, title_escaped)
        return HTMLResponse(content=html, headers={"Content-Disposition": "inline"})

    def _render_html(self, deck_json: str, title_json: str) -> str:
        show_hints = bool(self.valves.show_hints)
        hint_btn = (
            '<button id="hint-btn" type="button" aria-label="Afficher l\'indice">Indice</button>'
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
}}
* {{ box-sizing: border-box; margin: 0; padding: 0; }}
body {{
  font-family: 'Lexend Deca', 'Archivo', system-ui, sans-serif;
  background: var(--bg-light);
  color: var(--text-light);
  padding: 8px;
  min-height: 100vh;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 12px;
}}
@media (prefers-color-scheme: dark) {{
  body {{ background: var(--bg-dark); color: var(--text-dark); }}
}}
header {{
  width: 100%;
  max-width: 480px;
  text-align: center;
}}
#title {{ font-size: clamp(1.1rem, 4vw, 1.4rem); font-weight: 600; margin-bottom: 6px; }}
#progress-wrap {{
  width: 100%;
  height: 6px;
  background: var(--border-light);
  border-radius: 3px;
  overflow: hidden;
  margin-bottom: 4px;
}}
@media (prefers-color-scheme: dark) {{
  #progress-wrap {{ background: var(--border-dark); }}
}}
#progress-bar {{ height: 100%; background: var(--mocha); width: 0%; transition: width 0.3s ease; }}
@media (prefers-color-scheme: dark) {{
  #progress-bar {{ background: var(--pale-oak); }}
}}
#counter {{ font-size: 0.85rem; opacity: 0.8; }}
#card-stage {{
  width: 320px;
  max-width: 90vw;
  height: 200px;
  perspective: 1000px;
  margin: 8px 0;
}}
#card {{
  width: 100%;
  height: 100%;
  position: relative;
  transform-style: preserve-3d;
  transition: transform 0.6s cubic-bezier(0.4, 0, 0.2, 1);
  cursor: pointer;
}}
#card.flipped {{ transform: rotateY(180deg); }}
.face {{
  position: absolute;
  inset: 0;
  backface-visibility: hidden;
  -webkit-backface-visibility: hidden;
  border-radius: 14px;
  border: 1px solid var(--border-light);
  background: var(--card-light);
  color: var(--text-light);
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 18px;
  font-family: 'Harmattan', 'Vazirmatn', system-ui, sans-serif;
  font-size: clamp(1rem, 4vw, 1.5rem);
  line-height: 1.4;
  text-align: center;
  overflow: auto;
}}
@media (prefers-color-scheme: dark) {{
  .face {{ background: var(--card-dark); color: var(--text-dark); border-color: var(--border-dark); }}
}}
#back-face {{ transform: rotateY(180deg); }}
#hint-text {{
  min-height: 1.2em;
  font-size: 0.9rem;
  opacity: 0.75;
  text-align: center;
  max-width: 320px;
}}
#footer {{
  font-size: 0.8rem;
  opacity: 0.7;
  text-align: center;
}}
#grades {{
  display: none;
  gap: 6px;
  flex-wrap: wrap;
  justify-content: center;
  max-width: 360px;
}}
#grades button {{
  width: 44px;
  height: 40px;
  border: none;
  border-radius: 8px;
  font-weight: 600;
  cursor: pointer;
  font-family: inherit;
  font-size: 0.95rem;
}}
/* Light mode grade gradient: G0 (bad, dark) -> G5 (good, light) */
#g0 {{ background: #3d2b20; color: #fff8ed; }}
#g1 {{ background: #4a3a30; color: #fff8ed; }}
#g2 {{ background: #6b5345; color: #fff8ed; }}
#g3 {{ background: #d4c4b4; color: #3d2b20; }}
#g4 {{ background: #ebe4da; color: #3d2b20; }}
#g5 {{ background: #fff8ed; color: #3d2b20; border: 1px solid #d4c4b4; }}
@media (prefers-color-scheme: dark) {{
  /* Dark mode inverts the dark end; never mocha bg on dark */
  #g0 {{ background: #171717; color: #d4c4b4; border: 1px solid #3d2b20; }}
  #g1 {{ background: #262626; color: #d4c4b4; border: 1px solid #3d2b20; }}
  #g2 {{ background: #3d2b20; color: #d4c4b4; }}
  #g3 {{ background: #4a3a30; color: #fff8ed; }}
  #g4 {{ background: #6b5345; color: #fff8ed; }}
  #g5 {{ background: #d4c4b4; color: #3d2b20; }}
}}
#hint-btn, #restart, #export {{
  padding: 8px 16px;
  border-radius: 8px;
  cursor: pointer;
  font-family: inherit;
  font-size: 0.9rem;
}}
#hint-btn {{
  background: transparent;
  border: 1px solid var(--border-light);
  color: var(--text-light);
}}
@media (prefers-color-scheme: dark) {{
  #hint-btn {{ border-color: var(--border-dark); color: var(--text-dark); }}
}}
#restart {{
  background: #4a3a30;
  color: #fff8ed;
  border: none;
}}
@media (prefers-color-scheme: dark) {{
  #restart {{ background: #d4c4b4; color: #3d2b20; }}
}}
#export {{
  background: transparent;
  border: 1px solid var(--pale-oak);
  color: var(--text-light);
}}
@media (prefers-color-scheme: dark) {{
  #export {{ color: var(--text-dark); }}
}}
#summary {{
  display: none;
  flex-direction: column;
  align-items: center;
  gap: 14px;
  text-align: center;
}}
#summary h2 {{ font-size: 1.2rem; }}
#summary-stats {{ font-size: 0.95rem; opacity: 0.85; line-height: 1.6; }}
#summary-actions {{ display: flex; gap: 10px; }}
:focus-visible {{ outline: 2px solid var(--pale-oak); outline-offset: 2px; }}
@media (prefers-reduced-motion: reduce) {{
  #card {{ transition: none; }}
}}
[hidden] {{ display: none !important; }}
</style>
</head>
<body>
<header>
  <div id="title"></div>
  <div id="progress-wrap"><div id="progress-bar"></div></div>
  <div id="counter"></div>
</header>
<div id="card-stage">
  <div id="card" role="button" tabindex="0" aria-label="Carte flashcard, cliquez pour retourner">
    <div class="face" id="front-face" dir="auto"></div>
    <div class="face" id="back-face" dir="auto"></div>
  </div>
</div>
<div id="hint-text"></div>
<div id="controls">
  {hint_btn}
</div>
<div id="grades" role="group" aria-label="Évaluer cette carte">
  <button id="g0" type="button" data-grade="0" aria-pressed="false">0</button>
  <button id="g1" type="button" data-grade="1" aria-pressed="false">1</button>
  <button id="g2" type="button" data-grade="2" aria-pressed="false">2</button>
  <button id="g3" type="button" data-grade="3" aria-pressed="false">3</button>
  <button id="g4" type="button" data-grade="4" aria-pressed="false">4</button>
  <button id="g5" type="button" data-grade="5" aria-pressed="false">5</button>
</div>
<div id="footer">Espace/← retourner · 0-5 évaluer · H indice · R recommencer · Échap exporter</div>
<div id="summary">
  <h2>Session terminée</h2>
  <div id="summary-stats"></div>
  <div id="summary-actions">
    <button id="restart" type="button">Recommencer</button>
    <button id="export" type="button">Exporter résultats</button>
  </div>
</div>
<script id="deck" type="application/json">{deck_json}</script>
<script>
const TITLE = {title_json};
const SHOW_HINTS = {str(show_hints).lower()};
const deck = JSON.parse(document.getElementById('deck').textContent);
const state = {{ queue: [], cards: {{}}, mastered: 0, total: 0 }};

function init() {{
  state.queue = deck.map(c => c.id);
  state.cards = {{}};
  deck.forEach(c => {{
    state.cards[c.id] = {{ id: c.id, front: c.front, back: c.back, hint: c.hint || null, grade: null, mastered: false, attempts: 0 }};
  }});
  state.mastered = 0;
  state.total = deck.length;
  document.getElementById('title').textContent = TITLE || 'Flashcards';
  document.getElementById('summary').style.display = 'none';
  document.getElementById('card-stage').style.display = 'block';
  document.getElementById('grades').style.display = 'none';
  document.getElementById('controls').style.display = 'flex';
  document.getElementById('footer').style.display = 'block';
  document.getElementById('hint-text').textContent = '';
  showCard();
}}

function showCard() {{
  if (state.queue.length === 0) {{ return endSession(); }}
  const id = state.queue[0];
  const c = state.cards[id];
  document.getElementById('front-face').textContent = c.front;
  document.getElementById('back-face').textContent = c.back;
  document.getElementById('card').classList.remove('flipped');
  document.getElementById('grades').style.display = 'none';
  document.getElementById('hint-text').textContent = '';
  updateProgress();
}}

function updateProgress() {{
  const done = state.mastered;
  const total = state.total || 1;
  document.getElementById('progress-bar').style.width = (done / total * 100) + '%';
  const remaining = state.queue.length;
  document.getElementById('counter').textContent = remaining + ' carte' + (remaining > 1 ? 's' : '') + ' restante' + (remaining > 1 ? 's' : '');
}}

function flip() {{
  const card = document.getElementById('card');
  card.classList.toggle('flipped');
  if (card.classList.contains('flipped')) {{
    document.getElementById('grades').style.display = 'flex';
  }} else {{
    document.getElementById('grades').style.display = 'none';
  }}
}}

function grade(g) {{
  if (state.queue.length === 0) return;
  const id = state.queue.shift();
  const c = state.cards[id];
  c.grade = g;
  c.attempts += 1;
  if (g >= 3) {{
    c.mastered = true;
    state.mastered += 1;
  }} else {{
    state.queue.push(id);
  }}
  document.querySelectorAll('#grades button').forEach(b => b.setAttribute('aria-pressed', b.dataset.grade === String(g) ? 'true' : 'false'));
  showCard();
}}

function showHint() {{
  if (!SHOW_HINTS) return;
  const id = state.queue[0];
  if (!id) return;
  const c = state.cards[id];
  if (c.hint) {{ document.getElementById('hint-text').textContent = c.hint; }}
}}

function endSession() {{
  document.getElementById('card-stage').style.display = 'none';
  document.getElementById('grades').style.display = 'none';
  document.getElementById('controls').style.display = 'none';
  document.getElementById('footer').style.display = 'none';
  document.getElementById('hint-text').textContent = '';
  const mastered = state.mastered;
  const total = state.total;
  const allCards = Object.values(state.cards);
  const avg = allCards.length ? (allCards.reduce((s, c) => s + (c.grade ?? 0), 0) / allCards.length).toFixed(2) : '0.00';
  // Build summary with textContent (not innerHTML) to prevent XSS via card IDs.
  const stats = document.getElementById('summary-stats');
  stats.textContent = '';
  const p1 = document.createElement('div');
  p1.textContent = 'Cartes maîtrisées: ' + mastered + '/' + total;
  const strong = document.createElement('strong');
  strong.textContent = mastered + '/' + total;
  p1.textContent = 'Cartes maîtrisées: ';
  p1.appendChild(strong);
  const p2 = document.createElement('div');
  p2.textContent = 'Note moyenne: ' + avg;
  stats.appendChild(p1);
  stats.appendChild(p2);
  allCards.forEach(c => {{
    const line = document.createElement('div');
    line.textContent = c.id + ': ' + (c.mastered ? 'maîtrisée' : 'à revoir') + ' (tentatives: ' + c.attempts + ', note: ' + (c.grade ?? '-') + ')';
    stats.appendChild(line);
  }});
  document.getElementById('summary').style.display = 'flex';
}}

function exportResults() {{
  const data = {{
    title: TITLE || 'Flashcards',
    timestamp: new Date().toISOString(),
    cards: Object.values(state.cards).map(c => ({{ id: c.id, front: c.front, back: c.back, grade: c.grade, mastered: c.mastered, attempts: c.attempts }})),
  }};
  const blob = new Blob([JSON.stringify(data, null, 2)], {{ type: 'application/json' }});
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = (TITLE || 'flashcards') + '-resultats.json';
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  URL.revokeObjectURL(url);
}}

// Height reporting (chitranj pattern)
function reportHeight() {{
  const h = document.body.scrollHeight;
  window.parent.postMessage({{ type: 'iframe:height', height: h }}, '*');
}}
window.addEventListener('load', reportHeight);
const ro = new ResizeObserver(reportHeight);
ro.observe(document.body);

// Keyboard shortcuts
document.addEventListener('keydown', (e) => {{
  if (state.queue.length === 0 && !document.getElementById('summary').style.display.includes('flex')) return;
  if (e.key === ' ' || e.key === 'ArrowLeft' || e.key === 'ArrowRight') {{ e.preventDefault(); flip(); }}
  else if (e.key >= '0' && e.key <= '5') {{ grade(parseInt(e.key, 10)); }}
  else if (e.key.toLowerCase() === 'h') {{ showHint(); }}
  else if (e.key.toLowerCase() === 'r') {{ init(); }}
  else if (e.key === 'Escape') {{ exportResults(); }}
}});

document.getElementById('card').addEventListener('click', flip);
document.getElementById('card').addEventListener('keydown', (e) => {{
  if (e.key === 'Enter') {{ e.preventDefault(); flip(); }}
}});
document.getElementById('hint-btn').addEventListener('click', showHint);
document.querySelectorAll('#grades button').forEach(b => {{
  b.addEventListener('click', () => grade(parseInt(b.dataset.grade, 10)));
}});
document.getElementById('restart').addEventListener('click', init);
document.getElementById('export').addEventListener('click', exportResults);

init();
</script>
</body>
</html>"""
