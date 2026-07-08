"""Tests verifying the pédagogue system prompt exposes the flashcards tool
and ties it to the Al-Tadaruj pedagogy axioms."""

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
PROMPT_PATH = REPO_ROOT / "config" / "SYSTEM_PROMPT.md"


class TestPromptExposesFlashcards:
    def setup_method(self):
        self.prompt = PROMPT_PATH.read_text(encoding="utf-8")

    def test_prompt_mentions_flashcard_tool(self):
        assert "start_flashcards_session" in self.prompt

    def test_prompt_mentions_al_tadaruj(self):
        assert "التدرّج" in self.prompt or "التدرج" in self.prompt

    def test_prompt_mentions_spiral_return(self):
        assert "العودة الحلزونية" in self.prompt

    def test_prompt_mentions_validation_before_ascent(self):
        assert "التحقق قبل الصعود" in self.prompt