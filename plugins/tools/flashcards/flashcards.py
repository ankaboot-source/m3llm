"""
title: Flashcards
author: Badreddine
description: Interactive multiple-choice flashcard sessions — self-contained HTML iframe with brand-consistent 3D-flip UI. Build a deck of questions with options, flip to reveal the answer, validate understanding, export results.
requirements: fastapi
version: 1.0.0

Rule for the calling model: when you call start_flashcards_session, it MUST be the
final content of your message. Do NOT append any text, explanation, encouragement,
conclusion, or remark after the tool call. The user interacts with the iframe;
any text after the call is noise that degrades the experience.
"""

import html as html_mod
import json
from typing import Callable, Optional, Union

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

    async def start_flashcards_session(
        self,
        deck: list,
        title: str = "",
        __event_emitter__: Optional[Callable] = None,
    ) -> Union[HTMLResponse, str]:
        """Build a self-contained interactive multiple-choice flashcard session.

        Args:
            deck: List of cards. Each card:
                  {"id": str, "front": str, "options": [str, ...],
                   "correct_index": int, "back": str?, "hint": str?}.
                  The LLM constructs this from the concept being validated.
            title: Optional session title shown in the header.

        Returns:
            On success: HTMLResponse (full HTML document, inline CSS+JS) embedded
            as an iframe by OpenWebUI.
            On validation error: a JSON string ``{"error": "...", "errors": [...]}``
            so the LLM sees the failure, can correct the deck, and retry the call.
            Returning an HTMLResponse for errors makes OpenWebUI report
            ``status: success`` to the LLM, hiding the failure.
        """
        # The LLM sometimes emits malformed JSON (e.g. a stray `]]` or trailing
        # comma). OpenWebUI's tool-call layer then passes the raw string instead
        # of a parsed list. Slicing + list() on a string yields a list of chars,
        # which would report every card as "format invalide" — misleading.
        # Detect that case early and give a single, actionable error.
        if isinstance(deck, str):
            snippet = deck.strip()[:200]
            return json.dumps({
                "error": (
                    "Le deck n'est pas une liste valide : le LLM a envoyé une "
                    "chaîne au lieu d'un tableau JSON. Vérifie la syntaxe JSON "
                    "du deck (crochets, virgules, accolades). "
                    f"Début reçu : {snippet!r}"
                ),
                "errors": [
                    "Le deck doit être un tableau JSON d'objets, pas une chaîne. "
                    "Cause probable : JSON mal formé (crochet en trop, virgule "
                    "manquante, etc.)."
                ],
            }, ensure_ascii=False)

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
            # Return a JSON error to the LLM (not an HTMLResponse) so OpenWebUI
            # surfaces the failure to the model and it can correct + retry.
            return json.dumps({
                "error": (
                    "Le deck de flashcards est invalide. Chaque carte doit être "
                    "un QCM : {id, front, options: [str, ...], correct_index: int, "
                    "back?, hint?}. Corrige le deck et rappelle start_flashcards_session."
                ),
                "errors": errors,
            }, ensure_ascii=False)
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
            '<button id="hint-btn" type="button" aria-label="Afficher l\'indice">Indice (I)</button>'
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
[hidden] {{ display: none !important; }}
.card-text {{
  font-family: 'Harmattan', 'Vazirmatn', system-ui, sans-serif;
  font-size: clamp(0.95rem, 3.5vw, 1.35rem);
  line-height: 1.4;
}}
.card-text b, .card-text strong {{ font-weight: 700; }}
.card-text i, .card-text em {{ font-style: italic; }}
.card-text code {{
  font-family: ui-monospace, 'JetBrains Mono', monospace;
  background: var(--soft-linen);
  padding: 1px 4px;
  border-radius: 3px;
  font-size: 0.9em;
}}
@media (prefers-color-scheme: dark) {{
  .card-text code {{ background: #1a1a1a; }}
}}
#app {{
  max-width: 720px;
  margin: 0 auto;
  display: flex;
  flex-direction: column;
  gap: 12px;
}}
header {{
  display: flex;
  flex-direction: column;
  gap: 6px;
}}
#title {{
  font-size: clamp(1rem, 2.8vw, 1.3rem);
  font-weight: 600;
  text-align: center;
}}
#progress-wrap {{
  width: 100%;
  height: 5px;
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
  font-size: 0.85rem;
  opacity: 0.7;
}}
#card-stage {{
  perspective: 1000px;
  min-height: 333px;
  position: relative;
}}
#card {{
  position: relative;
  width: 100%;
  min-height: 333px;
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
  padding: 11px;
  display: flex;
  flex-direction: column;
  gap: 7px;
}}
.face.front {{ transform: rotateY(0deg); }}
.face.back {{ transform: rotateY(180deg); }}
#question {{
  text-align: center;
  padding: 4px 0;
}}
#options {{
  display: flex;
  flex-direction: column;
  gap: 5px;
  flex: 1;
}}
.option {{
  display: flex;
  align-items: baseline;
  gap: 8px;
  background: var(--card-light);
  color: var(--text-light);
  border: 2px solid var(--border-light);
  border-radius: 8px;
  padding: 7px 10px;
  font-family: 'Harmattan', 'Vazirmatn', system-ui, sans-serif;
  font-size: clamp(0.9rem, 2.3vw, 1.05rem);
  text-align: left;
  cursor: pointer;
  transition: border-color 0.15s ease, background 0.15s ease;
  line-height: 1.35;
}}
.option-number {{
  flex-shrink: 0;
  font-family: 'Lexend Deca', 'Archivo', system-ui, sans-serif;
  font-weight: 700;
  color: var(--mocha);
  min-width: 1.5em;
}}
.option-text {{ flex: 1; }}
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
  font-size: clamp(1rem, 2.8vw, 1.2rem);
  font-weight: 700;
  padding: 6px 8px;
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
  gap: 8px;
  flex: 1;
}}
.answer-line {{
  display: flex;
  flex-direction: column;
  gap: 3px;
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
  font-size: 0.78rem;
  opacity: 0.75;
  font-weight: 600;
}}
.answer-text {{
  font-family: 'Harmattan', 'Vazirmatn', system-ui, sans-serif;
  font-size: clamp(0.9rem, 2.3vw, 1rem);
  line-height: 1.35;
}}
#explanation {{
  background: var(--soft-linen);
  border-left: 4px solid var(--mocha);
  padding: 8px 10px;
  border-radius: 6px;
  font-family: 'Harmattan', 'Vazirmatn', system-ui, sans-serif;
  font-size: clamp(0.88rem, 2.2vw, 0.98rem);
  line-height: 1.4;
}}
@media (prefers-color-scheme: dark) {{
  #explanation {{ border-left-color: var(--pale-oak); }}
}}
#hint-area {{
  background: var(--soft-linen);
  border-left: 4px solid var(--pale-oak);
  padding: 8px 10px;
  border-radius: 6px;
  margin-top: auto;
}}
#hint-label {{
  font-size: 0.82rem;
  font-weight: 600;
  margin-bottom: 3px;
  opacity: 0.8;
}}
#hint-text {{
  font-family: 'Harmattan', 'Vazirmatn', system-ui, sans-serif;
  font-size: clamp(0.88rem, 2.2vw, 0.98rem);
  line-height: 1.35;
}}
#next-wrap {{
  display: flex;
  justify-content: center;
  margin-top: auto;
}}
#next-btn {{
  background: var(--mocha);
  color: var(--floral-white);
  border: none;
  border-radius: 8px;
  padding: 10px 24px;
  font-family: 'Lexend Deca', 'Archivo', system-ui, sans-serif;
  font-size: 0.95rem;
  font-weight: 600;
  cursor: pointer;
}}
#next-btn:hover {{ filter: brightness(1.1); }}
#next-btn:focus-visible {{
  outline: 2px solid var(--pale-oak);
  outline-offset: 2px;
}}
@media (prefers-color-scheme: dark) {{
  #next-btn {{ background: var(--pale-oak); color: var(--dark-coffee); }}
}}
footer {{
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  font-size: 0.78rem;
  opacity: 0.7;
}}
#hint-btn {{
  background: transparent;
  color: var(--text-light);
  border: 1px solid var(--pale-oak);
  border-radius: 6px;
  padding: 5px 10px;
  font-family: 'Lexend Deca', 'Archivo', system-ui, sans-serif;
  font-size: 0.82rem;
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
  padding: 16px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}}
#summary h2 {{
  font-size: 1.1rem;
  text-align: center;
}}
#summary-stats {{
  text-align: center;
  font-size: 0.95rem;
  font-weight: 600;
  display: flex;
  flex-direction: column;
  gap: 4px;
  align-items: center;
}}
#summary-stats .stat-total {{
  font-size: 1.05rem;
  font-weight: 700;
}}
#summary-stats .stat-section {{
  margin-top: 8px;
  font-size: 0.85rem;
  font-weight: 600;
  opacity: 0.9;
  text-align: left;
  width: 100%;
}}
#summary-stats .stat-line {{
  font-size: 0.82rem;
  font-weight: 400;
  opacity: 0.8;
  text-align: left;
  width: 100%;
  padding-left: 14px;
  line-height: 1.4;
}}
#summary-actions {{
  display: flex;
  gap: 8px;
  justify-content: center;
  flex-wrap: wrap;
}}
#all-answers {{
  margin-top: 14px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}}
#all-answers .answer-item {{
  background: var(--linen);
  border: 1px solid var(--pale-oak);
  border-radius: 8px;
  padding: 10px 12px;
  text-align: left;
}}
#all-answers .answer-item.is-correct {{
  border-left: 4px solid #2e7d32;
}}
#all-answers .answer-item.is-wrong {{
  border-left: 4px solid #c62828;
}}
#all-answers .answer-item.is-unanswered {{
  border-left: 4px solid var(--pale-oak);
}}
#all-answers .answer-q {{
  font-weight: 600;
  color: var(--text-strong);
  margin-bottom: 4px;
}}
#all-answers .answer-status {{
  font-size: 0.8rem;
  font-weight: 700;
  padding: 1px 6px;
  border-radius: 4px;
  margin-left: 4px;
  background: var(--soft-linen);
  color: var(--text-strong);
}}
#all-answers .is-correct .answer-status {{
  background: #e8f5e9;
  color: #2e7d32;
}}
#all-answers .is-wrong .answer-status {{
  background: #ffebee;
  color: #c62828;
}}
#all-answers .answer-user {{
  color: var(--text);
  margin-bottom: 4px;
  font-size: 0.92rem;
}}
#all-answers .answer-tag {{
  font-size: 0.72rem;
  font-weight: 600;
  padding: 1px 5px;
  border-radius: 4px;
  background: #e8f5e9;
  color: #2e7d32;
  margin-left: 4px;
}}
#all-answers .answer-tag.retry {{
  background: #fff3e0;
  color: #e65100;
}}
#all-answers .answer-a {{
  color: var(--mocha);
  font-weight: 600;
}}
#all-answers .answer-back {{
  margin-top: 6px;
  color: var(--text-light);
  font-size: 0.88rem;
  border-top: 1px dashed var(--pale-oak);
  padding-top: 6px;
}}
.btn-primary {{
  background: var(--mocha);
  color: var(--floral-white);
  border: none;
  border-radius: 8px;
  padding: 8px 18px;
  font-family: 'Lexend Deca', 'Archivo', system-ui, sans-serif;
  font-size: 0.9rem;
  font-weight: 600;
  cursor: pointer;
}}
.btn-primary:focus-visible {{
  outline: 2px solid var(--pale-oak);
  outline-offset: 2px;
}}
.btn-primary:disabled {{
  opacity: 0.6;
  cursor: default;
}}
@media (prefers-color-scheme: dark) {{
  .btn-primary {{ background: var(--pale-oak); color: var(--dark-coffee); }}
}}
.icon-btn {{
  background: transparent;
  color: var(--text-light);
  border: 1px solid var(--pale-oak);
  border-radius: 8px;
  padding: 8px 14px;
  font-family: 'Lexend Deca', 'Archivo', system-ui, sans-serif;
  font-size: 0.9rem;
  cursor: pointer;
  display: inline-flex;
  align-items: center;
  gap: 6px;
}}
.icon-btn:hover {{ background: var(--soft-linen); }}
.icon-btn:focus-visible {{
  outline: 2px solid var(--pale-oak);
  outline-offset: 2px;
}}
@media (prefers-color-scheme: dark) {{
  .icon-btn:hover {{ background: #2a2a2a; }}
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
        <div id="next-wrap">
          <button id="next-btn" type="button" aria-label="Carte suivante">Suivant →</button>
        </div>
      </div>
    </div>
  </div>
  <footer>
    {hint_btn}
    <span id="keyboard-hint">1-N choisir · Space suivant · I indice · C copier</span>
  </footer>
  <div id="summary" hidden>
    <h2>Session terminée</h2>
    <div id="summary-stats"></div>
    <div id="summary-actions">
      <button id="answers-btn" class="btn-primary" type="button">Voir la correction</button>
      <button id="send-btn" class="btn-primary" type="button">Envoyer les résultats à m3llm</button>
      <button id="copy-btn" class="icon-btn" type="button" aria-label="Copier les résultats en Markdown">📋 Copier les résultats</button>
    </div>
    <div id="all-answers" hidden></div>
  </div>
</div>
<script>
(function() {{
  // Whitelist of HTML tags allowed in user-supplied content (question, options, back).
  // Any other tag is stripped, all attributes are removed. Prevents XSS while
  // permitting basic formatting (bold, italic, code, line breaks).
  const ALLOWED_TAGS = ['b', 'i', 'u', 'em', 'strong', 'br', 'code', 'pre', 'span', 'p'];
  function sanitizeHtml(s) {{
    if (!s) return '';
    const div = document.createElement('div');
    div.innerHTML = String(s);
    const walker = document.createTreeWalker(div, NodeFilter.SHOW_ELEMENT);
    const toRemove = [];
    let node;
    while ((node = walker.nextNode())) {{
      if (!ALLOWED_TAGS.includes(node.tagName.toLowerCase())) {{
        toRemove.push(node);
      }} else {{
        [...node.attributes].forEach(attr => node.removeAttribute(attr.name));
      }}
    }}
    toRemove.forEach(n => {{
      const text = document.createTextNode(n.textContent);
      n.parentNode.replaceChild(text, n);
    }});
    return div.innerHTML;
  }}

  // Minimal Markdown → HTML converter for inline formatting.
  // Handles **bold**, __bold__, *italic*, _italic_, and `code`.
  // Runs BEFORE sanitizeHtml so generated tags pass the whitelist.
  function mdToHtml(s) {{
    if (!s) return '';
    var t = String(s);
    // Inline code first so its content is not processed by bold/italic.
    t = t.replace(/`([^`]+)`/g, '<code>$1</code>');
    // Bold: **text** or __text__
    t = t.replace(/\*\*([^*]+?)\*\*/g, '<strong>$1</strong>');
    t = t.replace(/__([^_]+?)__/g, '<strong>$1</strong>');
    // Italic: *text* or _text_ (single markers, not double)
    t = t.replace(/\*([^*]+?)\*/g, '<em>$1</em>');
    t = t.replace(/_([^_]+?)_/g, '<em>$1</em>');
    return t;
  }}

  // Format milliseconds as "Xm Ys" or "Ys".
  function formatTime(ms) {{
    var totalSec = Math.floor(ms / 1000);
    var m = Math.floor(totalSec / 60);
    var sec = totalSec % 60;
    if (m > 0) return m + 'm ' + sec + 's';
    return sec + 's';
  }}

  // deck_json is already valid JSON (output of json.dumps with ensure_ascii=False).
  // Embed directly as a JS literal — no JSON.parse needed. The `<` escaping
  // (to \\u003c) prevents <\\/script> injection. json.dumps already escapes `"`.
  const DECK = {deck_json};
  const TITLE = {title_json};
  const SHOW_HINTS = {str(show_hints).lower()};

  const state = {{
    queue: [],
    cards: {{}},
    mastered: 0,
    total: 0,
    sessionStart: 0,
  }};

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
      mastered: false,
      attempts: 0,
      totalTimeMs: 0,
      startTime: 0,
    }};
  }});

  function init() {{
    state.queue = Object.keys(state.cards);
    state.total = state.queue.length;
    state.mastered = 0;
    state.sessionStart = Date.now();
    Object.values(state.cards).forEach(c => {{
      c.selected_index = null;
      c.mastered = false;
      c.attempts = 0;
      c.totalTimeMs = 0;
      c.startTime = 0;
    }});
    document.getElementById('title').textContent = TITLE || 'Flashcards';
    document.getElementById('summary').hidden = true;
    document.getElementById('card-stage').hidden = false;
    document.querySelector('footer').hidden = false;
    document.getElementById('card').classList.remove('flipped');
    showCard();
    reportHeight();
  }}

  function showCard() {{
    if (state.queue.length === 0) return endSession();
    const id = state.queue[0];
    const c = state.cards[id];
    c.startTime = Date.now();

    document.getElementById('card').classList.remove('flipped');

    document.getElementById('question').innerHTML = sanitizeHtml(mdToHtml(c.front));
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
      btn.setAttribute('aria-label', 'Option ' + (i + 1));
      const num = document.createElement('span');
      num.className = 'option-number';
      num.textContent = (i + 1) + '.';
      const text = document.createElement('span');
      text.className = 'option-text';
      text.innerHTML = sanitizeHtml(mdToHtml(opt));
      btn.appendChild(num);
      btn.appendChild(text);
      btn.addEventListener('click', () => selectOption(i));
      opts.appendChild(btn);
    }});

    updateKeyboardHint(c.options.length);

    document.getElementById('hint-area').hidden = true;
    const hintBtn = document.getElementById('hint-btn');
    if (hintBtn) hintBtn.disabled = !c.hint;

    updateProgress();
    requestAnimationFrame(reportHeight);
  }}

  function selectOption(i) {{
    const id = state.queue[0];
    const c = state.cards[id];
    c.selected_index = i;
    // Accumulate thinking time for this attempt.
    if (c.startTime) {{
      c.totalTimeMs += Date.now() - c.startTime;
      c.startTime = 0;
    }}

    const isCorrect = i === c.correct_index;

    const badge = document.getElementById('result-badge');
    badge.className = isCorrect ? 'correct' : 'incorrect';
    badge.textContent = isCorrect ? '✓ Correct' : '✗ Incorrect';

    const reveal = document.getElementById('answer-reveal');
    reveal.innerHTML = '';

    const correctLine = document.createElement('div');
    correctLine.className = 'answer-line correct-pick';
    const correctLabel = document.createElement('div');
    correctLabel.className = 'answer-label';
    correctLabel.textContent = '✓ Réponse correcte (' + (c.correct_index + 1) + ')';
    const correctText = document.createElement('div');
    correctText.className = 'answer-text';
    correctText.innerHTML = sanitizeHtml(mdToHtml(c.options[c.correct_index]));
    correctLine.appendChild(correctLabel);
    correctLine.appendChild(correctText);
    reveal.appendChild(correctLine);

    if (!isCorrect) {{
      const yourLine = document.createElement('div');
      yourLine.className = 'answer-line your-pick';
      const yourLabel = document.createElement('div');
      yourLabel.className = 'answer-label';
      yourLabel.textContent = '✗ Votre réponse (' + (i + 1) + ')';
      const yourText = document.createElement('div');
      yourText.className = 'answer-text';
      yourText.innerHTML = sanitizeHtml(mdToHtml(c.options[i]));
      yourLine.appendChild(yourLabel);
      yourLine.appendChild(yourText);
      reveal.appendChild(yourLine);
    }}

    const expl = document.getElementById('explanation');
    if (c.back) {{
      // The LLM often pre-writes a verdict ("✅ Exact ! ...", "Correct ! ...")
      // in the card back. Showing that verbatim on a wrong answer contradicts
      // the ✗ Incorrect badge. Strip leading verdict prefixes so the
      // explanation stays neutral; the badge already carries the verdict.
      var backText = String(c.back)
        .replace(/^\s*(✅\s*Exact\s*!?\s*|✓\s*Correct\s*!?\s*|Correct\s*!?\s*|Exact\s*!?\s*)+/i, '')
        .replace(/^\s*❌\s*Incorrect\s*!?\s*|Incorrect\s*!?\s*/i, '')
        .trim();
      if (backText) {{
        expl.innerHTML = sanitizeHtml(mdToHtml(backText));
        expl.hidden = false;
      }} else {{
        expl.hidden = true;
      }}
    }} else {{
      expl.hidden = true;
    }}

    document.querySelectorAll('#options .option').forEach(btn => {{
      btn.disabled = true;
    }});

    const hintBtn = document.getElementById('hint-btn');
    if (hintBtn) hintBtn.disabled = true;

    document.getElementById('card').classList.add('flipped');

    // Focus next button after flip animation completes
    setTimeout(() => {{
      const nextBtn = document.getElementById('next-btn');
      if (nextBtn) nextBtn.focus();
      reportHeight();
    }}, 650);
  }}

  function next() {{
    const id = state.queue[0];
    if (!id) return;
    const c = state.cards[id];
    c.attempts = (c.attempts || 0) + 1;
    if (c.selected_index === c.correct_index) {{
      c.mastered = true;
      state.mastered++;
      state.queue.shift();
    }} else {{
      // Re-enqueue at the end so user sees it again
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
    document.getElementById('hint-text').innerHTML = sanitizeHtml(mdToHtml(c.hint));
    document.getElementById('hint-area').hidden = false;
    reportHeight();
  }}

  function updateKeyboardHint(optionCount) {{
    const n = Math.max(1, Math.min(9, optionCount || 1));
    document.getElementById('keyboard-hint').textContent =
      '1-' + n + ' choisir · Space suivant · I indice · C copier';
  }}

  function updateProgress() {{
    const done = Object.values(state.cards).filter(c => c.mastered).length;
    const pct = state.total > 0 ? (done / state.total) * 100 : 0;
    document.getElementById('progress-bar').style.width = pct + '%';
  }}

  function endSession() {{
    document.getElementById('card-stage').hidden = true;
    document.querySelector('footer').hidden = true;

    var totalTime = Date.now() - state.sessionStart;
    var cards = Object.values(state.cards);

    // "Questions à réviser" : cards missed at least once (attempts > 1),
    // sorted from slowest to fastest. Replaces the old separate "slowest"
    // and "most repeated" sections which were redundant and split the signal.
    var toReview = cards.filter(function(c) {{
      return (c.attempts || 1) > 1;
    }}).sort(function(a, b) {{
      return (b.totalTimeMs || 0) - (a.totalTimeMs || 0);
    }});

    var stats = document.getElementById('summary-stats');
    var html = '<div class="stat-total">⏱ Temps total : ' + formatTime(totalTime) + '</div>';

    if (toReview.length > 0) {{
      html += '<div class="stat-section">Questions à réviser :</div>';
      toReview.forEach(function(c, i) {{
        html += '<div class="stat-line">' + (i + 1) + '. ' + formatTime(c.totalTimeMs) + ' · ' + c.attempts + ' tentatives — ' + sanitizeHtml(mdToHtml(c.front)) + '</div>';
      }});
    }} else {{
      html += '<div class="stat-section">✓ Aucune question à réviser — tout est maîtrisé.</div>';
    }}

    stats.innerHTML = html;

    document.getElementById('summary').hidden = false;
    playBrandSound();
    reportHeight();
  }}

  function playBrandSound() {{
    // The iframe is sandboxed (opaque origin, no allow-same-origin), so
    // accessing the parent's location throws SecurityError. Try a relative
    // path first; if it fails (srcdoc has no base URL), silently give up.
    try {{
      const audio = new Audio('/audio/notification.mp3');
      audio.volume = 0.6;
      audio.play().catch(function() {{}});
    }} catch (e) {{}}
  }}

  function buildMarkdown() {{
    var totalTime = Date.now() - state.sessionStart;
    var cards = Object.values(state.cards);

    // "Questions à réviser" : cards missed at least once (attempts > 1),
    // sorted from slowest to fastest. The export intentionally omits the
    // correct answers and the card back — by definition every card in a
    // completed session was eventually answered correctly, so dumping
    // the back (which often starts with "✅ Exact !") is noise. The export
    // is a revision checklist, not an answer key.
    var toReview = cards.filter(function(c) {{
      return (c.attempts || 1) > 1;
    }}).sort(function(a, b) {{
      return (b.totalTimeMs || 0) - (a.totalTimeMs || 0);
    }});

    var lines = [];
    lines.push('# ' + (TITLE || 'Flashcards') + ' — Questions à réviser');
    lines.push('');
    lines.push('**Temps total :** ' + formatTime(totalTime));
    lines.push('');

    if (toReview.length > 0) {{
      lines.push('## Questions à réviser');
      lines.push('');
      lines.push('Cartes ratées au moins une fois, de la plus lente à la plus rapide.');
      lines.push('');
      toReview.forEach(function(c, i) {{
        lines.push((i + 1) + '. ' + formatTime(c.totalTimeMs || 0) + ' · ' + c.attempts + ' tentatives — ' + c.front);
      }});
      lines.push('');
    }} else {{
      lines.push('## ✓ Tout est maîtrisé');
      lines.push('');
      lines.push('Aucune carte n’a été ratée — rien à réviser.');
      lines.push('');
    }}

    return lines.join('\\n');
  }}

  function copyResultsAsMarkdown() {{
    const md = buildMarkdown();
    const btn = document.getElementById('copy-btn');
    const showFeedback = (text) => {{
      if (!btn) return;
      const original = btn.textContent;
      btn.textContent = text;
      setTimeout(() => {{ btn.textContent = original; }}, 1800);
    }};
    if (navigator.clipboard && navigator.clipboard.writeText) {{
      navigator.clipboard.writeText(md).then(
        () => showFeedback('✓ Copié !'),
        () => fallbackCopy(md, showFeedback)
      );
    }} else {{
      fallbackCopy(md, showFeedback);
    }}
  }}

  function fallbackCopy(text, showFeedback) {{
    const ta = document.createElement('textarea');
    ta.value = text;
    ta.style.position = 'fixed';
    ta.style.opacity = '0';
    document.body.appendChild(ta);
    ta.select();
    try {{
      document.execCommand('copy');
      showFeedback('✓ Copié !');
    }} catch (e) {{
      showFeedback('⚠ Échec copie');
    }}
    document.body.removeChild(ta);
  }}

  function toggleAllAnswers() {{
    const box = document.getElementById('all-answers');
    const btn = document.getElementById('answers-btn');
    if (box.hidden) {{
      if (!box.dataset.built) {{
        const cards = Object.values(state.cards);
        let html = '';
        cards.forEach(function(c, i) {{
          const correct = c.options[c.correct_index] || '';
          const answered = c.selected_index !== null && c.selected_index !== undefined;
          const userAns = answered ? (c.options[c.selected_index] || '') : '';
          const wasCorrect = answered && c.selected_index === c.correct_index;
          const firstTry = (c.attempts || 1) === 1;
          html += '<div class="answer-item' + (answered ? (wasCorrect ? ' is-correct' : ' is-wrong') : ' is-unanswered') + '">';
          // Header line: status badge + question
          const statusIcon = answered ? (wasCorrect ? '✓' : '✗') : '○';
          const statusLabel = answered ? (wasCorrect ? 'Correct' : 'Faux') : 'Non répondu';
          html += '<div class="answer-q">' + (i + 1) + '. ' + sanitizeHtml(mdToHtml(c.front)) + ' <span class="answer-status">' + statusIcon + ' ' + statusLabel + '</span></div>';
          // User's answer (only if answered)
          if (answered) {{
            html += '<div class="answer-user">Votre réponse : ' + sanitizeHtml(mdToHtml(userAns)) + (firstTry ? ' <span class="answer-tag">1ʳᵉ tentative</span>' : ' <span class="answer-tag retry">réessayé</span>') + '</div>';
          }}
          // Correct answer
          html += '<div class="answer-a">Bonne réponse : ' + sanitizeHtml(mdToHtml(correct)) + '</div>';
          // Explanation / back
          if (c.back) {{
            html += '<div class="answer-back">' + sanitizeHtml(mdToHtml(c.back)) + '</div>';
          }}
          html += '</div>';
        }});
        box.innerHTML = html;
        box.dataset.built = '1';
      }}
      box.hidden = false;
      if (btn) btn.textContent = 'Masquer la correction';
    }} else {{
      box.hidden = true;
      if (btn) btn.textContent = 'Voir la correction';
    }}
    reportHeight();
  }}

  // Build a structured summary of the session for the model. Unlike
  // buildMarkdown() (a revision checklist that omits correct answers),
  // this summary includes the full picture: score, each question with
  // the user's answer, the correct answer, and whether it was mastered
  // on first try. The model uses this to continue the conversation
  // (suggest revisions, explain missed concepts, propose harder questions).
  function buildSessionSummary() {{
    var totalTime = Date.now() - state.sessionStart;
    var cards = Object.values(state.cards);
    var total = cards.length;
    var masteredFirstTry = cards.filter(function(c) {{ return (c.attempts || 1) === 1; }}).length;
    var missed = cards.filter(function(c) {{ return (c.attempts || 1) > 1; }});

    var lines = [];
    lines.push('**Résultats du quiz — ' + (TITLE || 'Flashcards') + '**');
    lines.push('');
    lines.push('Résultat : ' + masteredFirstTry + '/' + total + ' réussis du premier coup · Temps : ' + formatTime(totalTime));
    lines.push('');
    if (missed.length > 0) {{
      lines.push('**Questions ratées (' + missed.length + ') :**');
      lines.push('');
      missed.forEach(function(c, i) {{
        var userAns = (c.selected_index !== null && c.options[c.selected_index]) || '—';
        var correctAns = c.options[c.correct_index] || '';
        lines.push((i + 1) + '. ' + c.front);
        lines.push('   - Ma réponse : ' + userAns);
        lines.push('   - Bonne réponse : ' + correctAns);
        if (c.back) lines.push('   - Explication : ' + c.back);
      }});
    }} else {{
      lines.push('Toutes les questions ont été réussies du premier coup.');
    }}
    lines.push('');
    lines.push('Sur la base de ces résultats, peux-tu continuer : réviser les questions ratées, expliquer les concepts mal compris, ou proposer des questions plus avancées ?');
    return lines.join('\\n');
  }}

  function sendToModel() {{
    const summary = buildSessionSummary();
    const btns = [document.getElementById('send-btn')];
    const showFeedback = (text) => {{
      btns.forEach(function(b) {{
        if (!b) return;
        const original = b.dataset.originalText || b.textContent;
        b.dataset.originalText = original;
        b.textContent = text;
        b.disabled = true;
        setTimeout(function() {{
          b.textContent = original;
          b.disabled = false;
        }}, 2500);
      }});
    }};
    try {{
      // OpenWebUI Rich UI bridge: postMessage to parent with type 'input:prompt:submit'
      // sends the text as a new user message in the current chat. Cross-origin
      // (srcdoc iframe) triggers a "Confirm Prompt from Embed" dialog for safety.
      window.parent.postMessage({{ type: 'input:prompt:submit', text: summary }}, '*');
      showFeedback('✓ Envoyé — confirme dans le chat');
    }} catch (e) {{
      showFeedback('⚠ Échec envoi');
    }}
  }}

  // Event listeners
  document.getElementById('next-btn').addEventListener('click', next);

  const hintBtn = document.getElementById('hint-btn');
  if (hintBtn) hintBtn.addEventListener('click', showHint);

  document.getElementById('answers-btn').addEventListener('click', toggleAllAnswers);
  const sendBtn = document.getElementById('send-btn');
  if (sendBtn) sendBtn.addEventListener('click', sendToModel);
  const copyBtn = document.getElementById('copy-btn');
  if (copyBtn) copyBtn.addEventListener('click', copyResultsAsMarkdown);

  // Keyboard shortcuts
  document.addEventListener('keydown', (e) => {{
    const card = document.getElementById('card');
    const isFlipped = card.classList.contains('flipped');

    // 1-9: select option (front only)
    if (!isFlipped && e.key >= '1' && e.key <= '9') {{
      const idx = parseInt(e.key, 10) - 1;
      const opts = document.querySelectorAll('#options .option');
      if (idx < opts.length) {{
        selectOption(idx);
      }}
      return;
    }}

    // Space / Enter / ArrowRight: advance (back only)
    if (isFlipped && (e.key === ' ' || e.key === 'Enter' || e.key === 'ArrowRight')) {{
      e.preventDefault();
      next();
      return;
    }}

    // I: hint
    if ((e.key === 'i' || e.key === 'I') && SHOW_HINTS) {{
      if (!isFlipped) showHint();
      return;
    }}

    // C: copy results (works anywhere)
    if (e.key === 'c' || e.key === 'C') {{
      copyResultsAsMarkdown();
      return;
    }}
  }});

  // Height reporting for iframe — ensure layout is settled before measuring.
  // User asked for 1/3 less height then 25% taller, so report 5/6 of the measured natural height.
  function reportHeight() {{
    // Defer to next frame + small delay so fonts/layout finish settling
    requestAnimationFrame(() => {{
      setTimeout(() => {{
        const rect = document.documentElement.getBoundingClientRect();
        const natural = Math.max(
          document.documentElement.scrollHeight,
          document.body.scrollHeight,
          rect.height
        ) + 16;  // padding-bottom buffer so last element has breathing room
        const h = Math.round(natural * 5 / 6);
        if (window.parent && window.parent !== window) {{
          window.parent.postMessage({{ type: 'iframe:height', height: h }}, '*');
        }}
      }}, 50);
    }});
  }}
  window.addEventListener('load', reportHeight);
  window.addEventListener('pageshow', reportHeight);
  if (typeof ResizeObserver !== 'undefined') {{
    new ResizeObserver(reportHeight).observe(document.body);
  }}

  init();
}})();
</script>
</body>
</html>"""