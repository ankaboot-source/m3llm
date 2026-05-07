# -*- coding: utf-8 -*-
"""
Test MSA vers Tunisien Filter - Unit tests with pytest
Version: 9.0.0 - Outlet-only filter; inlet prompt injection removed
"""

import pytest
from msa_tunisien_filter import replace_exact_words


class TestExactWordReplacement:
    def test_simple_word(self):
        assert replace_exact_words("سريع") == "فيسع"

    def test_multiple_words(self):
        assert replace_exact_words("سريعة كثير") == "فيسع بَرْشَا"

    def test_no_match_passthrough(self):
        assert replace_exact_words("كلمةغيرموجودة") == "كلمةغيرموجودة"

    def test_punctuation_preserved(self):
        assert replace_exact_words("أين؟") == "وين؟"

    def test_mixed_msa_and_unknown(self):
        result = replace_exact_words("هذا سريع جداً")
        assert "فيسع" in result
        assert "برشا" in result


class TestPrefixStripping:
    def test_waw_prefix(self):
        assert replace_exact_words("وتقدر") == "وتنجم"

    def test_ba_prefix(self):
        assert replace_exact_words("بتقدر") == "بتنجم"

    def test_faa_prefix(self):
        assert replace_exact_words("فتقدر") == "فتنجم"

    def test_lam_prefix(self):
        assert replace_exact_words("لتقدر") == "لتنجم"

    def test_kaf_prefix(self):
        assert replace_exact_words("ككثير") == "كبَرْشَا"

    def test_al_prefix(self):
        assert replace_exact_words("الجيدة") == "المليحة"

    def test_al_prefix_masc(self):
        assert replace_exact_words("الجيد") == "المليح"

    def test_waw_prefix_jayyid(self):
        assert replace_exact_words("وجيدة") == "ومليحة"

    def test_ba_prefix_jayyid(self):
        assert replace_exact_words("بجيدة") == "بمليحة"


class testNewEntries:
    def test_jayyid(self):
        assert replace_exact_words("جيد") == "مليح"

    def test_jayyida(self):
        assert replace_exact_words("جيدة") == "مليحة"

    def test_al_jayyid(self):
        assert replace_exact_words("الجيد") == "المليح"

    def test_al_jayyida(self):
        assert replace_exact_words("الجيدة") == "المليحة"


class TestExistingEntriesStillWork:
    def test_taqdir(self):
        assert replace_exact_words("تقدر") == "تنجم"

    def test_la_taqdir(self):
        assert replace_exact_words("لا تقدر") == "ماتنجمش"

    def test_naqdir(self):
        assert replace_exact_words("نقدر") == "نجم"

    def test_yaqdir(self):
        assert replace_exact_words("يقدر") == "ينجم"


class TestCompoundPrefixes:
    def test_lil_al_mustashfa(self):
        result = replace_exact_words("للمستشفى")
        assert "صبيطار" in result

    def test_wa_al_jayyida(self):
        result = replace_exact_words("والجيدة")
        assert "المليحة" in result

    def test_al_mustashfa_standalone(self):
        assert replace_exact_words("المستشفى") == "الصبيطار"


class TestFullParagraph:
    def test_arabic_paragraph(self):
        text = "التعليم هو المفتاح للنجاح في الحياة. كثير من الشباب يحتاجون إلى فرصة للحصول على تعليم جيد."
        result = replace_exact_words(text)
        assert "مليح" in result
        assert "بَرْشَا" in result

    def test_prefixed_words_in_context(self):
        text = "وتقدر تروح للمستشفى إذا كنت مريضا."
        result = replace_exact_words(text)
        assert "وتنجم" in result
        assert "صبيطار" in result


class TestOutletIntegration:
    """Test the Filter.outlet method with Open WebUI body formats"""

    def setup_method(self):
        from msa_tunisien_filter import Filter
        self.f = Filter()

    @pytest.mark.asyncio
    async def test_outlet_with_messages_format(self):
        body = {
            "model": "test",
            "messages": [
                {"role": "user", "content": "أين المستشفى؟"},
                {"role": "assistant", "content": "نقدر نذهب للمستشفى"},
            ]
        }
        result = await self.f.outlet(body)
        last = result["messages"][-1]
        assert last["role"] == "assistant"
        assert "نجم" in last["content"]
        assert "صبيطار" in last["content"]

    @pytest.mark.asyncio
    async def test_outlet_with_top_level_content(self):
        body = {"content": "نقدر نذهب للمستشفى"}
        result = await self.f.outlet(body)
        assert "نجم" in result["content"]
        assert "صبيطار" in result["content"]

    @pytest.mark.asyncio
    async def test_outlet_disabled(self):
        self.f.valves.enabled = False
        body = {
            "messages": [
                {"role": "assistant", "content": "نقدر"}
            ]
        }
        result = await self.f.outlet(body)
        assert result["messages"][-1]["content"] == "نقدر"

    @pytest.mark.asyncio
    async def test_outlet_empty_messages(self):
        body = {"messages": []}
        result = await self.f.outlet(body)
        assert result == body

    @pytest.mark.asyncio
    async def test_outlet_non_assistant_last_message(self):
        body = {
            "messages": [
                {"role": "user", "content": "نقدر"}
            ]
        }
        result = await self.f.outlet(body)
        assert result["messages"][-1]["content"] == "نقدر"

    @pytest.mark.asyncio
    async def test_outlet_naqdir_replaced(self):
        body = {
            "messages": [
                {"role": "assistant", "content": "نقدر نذهب الآن"}
            ]
        }
        result = await self.f.outlet(body)
        assert "نجم" in result["messages"][-1]["content"]