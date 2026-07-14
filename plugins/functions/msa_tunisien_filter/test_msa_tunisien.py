# -*- coding: utf-8 -*-
"""
Test MSA vers Tunisien Filter - Unit tests with pytest
Version: 10.0.0 - Full OpenWebUI compatibility: inlet + stream + outlet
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


class TestEnrichedEntries:
    """Tests for pairs enriched from tunis-ai/tunisian-msa-parallel-corpus
    (freq>=2, curated 2026-07). Covers clean signal + borderline pairs."""

    def test_al_manzil(self):
        assert replace_exact_words("المنزل") == "الدار"

    def test_ibnati(self):
        assert replace_exact_words("ابنتي") == "بنتي"

    def test_allah(self):
        assert replace_exact_words("الله") == "ربي"

    def test_kaifa(self):
        assert replace_exact_words("كيف") == "كيفاش"

    def test_afdal(self):
        assert replace_exact_words("أفضل") == "خير"

    def test_bsura(self):
        assert replace_exact_words("بسرعة") == "فيسع"

    def test_amama(self):
        assert replace_exact_words("أمام") == "قدام"

    def test_qalilan(self):
        assert replace_exact_words("قليلاً") == "شوية"

    def test_nafsak(self):
        assert replace_exact_words("نفسك") == "روحك"

    def test_hakaza(self):
        assert replace_exact_words("هكذا") == "هكاكة"

    def test_yajidu(self):
        assert replace_exact_words("يجدوا") == "لقاوش"

    def test_ajal(self):
        assert replace_exact_words("أجل") == "إيه"

    def test_dirasa(self):
        assert replace_exact_words("الدراسة") == "القراية"

    def test_kathir(self):
        assert replace_exact_words("الكثير") == "برشا"

    def test_sadiqi(self):
        assert replace_exact_words("صديقي") == "صاحبي"

    def test_ladayya(self):
        assert replace_exact_words("لديّ") == "عندي"

    def test_nafsi(self):
        assert replace_exact_words("نفسي") == "روحي"

    def test_wala(self):
        assert replace_exact_words("ولا") == "وما"

    def test_yarghab(self):
        assert replace_exact_words("يرغب") == "يحب"

    def test_arguka(self):
        assert replace_exact_words("أرجوك") == "بربي"

    def test_ashkhas(self):
        assert replace_exact_words("أشخاص") == "عباد"

    def test_aud(self):
        assert replace_exact_words("أعود") == "راجع"

    def test_alaysa(self):
        assert replace_exact_words("أليس") == "إيه"

    def test_ilah(self):
        assert replace_exact_words("إله") == "إلاه"

    def test_ibtaduu(self):
        assert replace_exact_words("ابتعدوا") == "ابعدونا"

    def test_al_ashkhas(self):
        assert replace_exact_words("الأشخاص") == "الناس"

    def test_i3jabat(self):
        assert replace_exact_words("الإعجابات") == "الجامات"

    def test_tunisiyyin(self):
        assert replace_exact_words("التونسيين") == "التوانسة"

    def test_jami3(self):
        assert replace_exact_words("الجميع") == "الكل"

    def test_jamila(self):
        assert replace_exact_words("الجميلة") == "الباهية"

    def test_hayy(self):
        assert replace_exact_words("الحي") == "الحومة"

    def test_qadima(self):
        assert replace_exact_words("القادمة") == "الجاية"

    def test_mutalluqa(self):
        assert replace_exact_words("المتعلقة") == "متاع"

    def test_musiqa(self):
        assert replace_exact_words("الموسيقى") == "الموزيفه"

    def test_sabab(self):
        assert replace_exact_words("بسبب") == "بحكم"

    def test_baladuhu(self):
        assert replace_exact_words("بلده") == "بلادو"

    def test_tilka(self):
        assert replace_exact_words("تلك") == "هاذيك"

    def test_tawwqf(self):
        assert replace_exact_words("توقف") == "يزي"

    def test_jami3_mutlaq(self):
        assert replace_exact_words("جميع") == "الكل"

    def test_jami3an(self):
        assert replace_exact_words("جميعاً") == "الكل"

    def test_hanin(self):
        assert replace_exact_words("حنين") == "حنة"

    def test_hayatuhu(self):
        assert replace_exact_words("حياته") == "حياتو"

    def test_zahabat(self):
        assert replace_exact_words("ذهبت") == "مشيت"

    def test_sanawat(self):
        assert replace_exact_words("سنوات") == "سنين"

    def test_sayyidi(self):
        assert replace_exact_words("سيدي") == "سيد"

    def test_faransa(self):
        assert replace_exact_words("فرنسا") == "فرانسا"

    def test_fihi(self):
        assert replace_exact_words("فيه") == "فيها"

    def test_kana(self):
        assert replace_exact_words("كان") == "ولا"

    def test_ladayna(self):
        assert replace_exact_words("لدينا") == "عندنا"

    def test_muta3alliq(self):
        assert replace_exact_words("متعلق") == "متاع"

    def test_ma3ay(self):
        assert replace_exact_words("معاي") == "معايا"

    def test_namat(self):
        assert replace_exact_words("نامت") == "رقدت"

    def test_wajadtu(self):
        assert replace_exact_words("وجدت") == "لقيت"

    def test_yatahaddath(self):
        assert replace_exact_words("يتحدث") == "يحكي"

    def test_yajib(self):
        assert replace_exact_words("يجب") == "يلزم"

    def test_yazhabun(self):
        assert replace_exact_words("يذهبون") == "يمشيوا"

    def test_yasriq(self):
        assert replace_exact_words("يسرق") == "يخطف"

    def test_ya3mal(self):
        assert replace_exact_words("يعمل") == "يخدم"

    def test_ya3ishun(self):
        assert replace_exact_words("يعيشون") == "عايشين"

    def test_yumkinuka(self):
        assert replace_exact_words("يمكنك") == "تنجم"

    def test_laysat(self):
        assert replace_exact_words("ليست") == "موش"

    # Borderline (semantic shifts)
    def test_ahar(self):
        assert replace_exact_words("آخر") == "أخرى"

    def test_hadi(self):
        assert replace_exact_words("هدئ") == "خفف"

    def test_hadari(self):
        assert replace_exact_words("حذاري") == "وصي"

    def test_tabdil(self):
        assert replace_exact_words("تبديل") == "صرفان"

    def test_tashil(self):
        assert replace_exact_words("تسهيل") == "يسهلله"

    def test_ghaliya(self):
        assert replace_exact_words("غالية") == "غإلية"

    def test_matawwafir(self):
        assert replace_exact_words("متوفر") == "عندي"

    def test_mithluka(self):
        assert replace_exact_words("مثلك") == "كيفك"

    def test_yumkin(self):
        assert replace_exact_words("يمكن") == "الواحد"


class TestEnrichedEntriesPhase2:
    """Tests for pairs enriched from tunis-ai/tunisian-msa-parallel-corpus-evaluated
    (positional alignment, freq>=2, curated 2026-07)."""

    def test_ma3i(self):
        assert replace_exact_words("معي") == "معايا"

    def test_alli(self):
        assert replace_exact_words("اللي") == "إلي"

    def test_ya3ni(self):
        assert replace_exact_words("يعني") == "معناتها"

    def test_al_qadim(self):
        assert replace_exact_words("القادم") == "الجاي"

    def test_jawaz(self):
        assert replace_exact_words("جواز") == "باسبوري"

    def test_qissa(self):
        assert replace_exact_words("قصة") == "حكاية"

    def test_wamazal(self):
        assert replace_exact_words("ومازال") == "مزال"

    def test_lenzhab(self):
        assert replace_exact_words("لنذهب") == "نمشي"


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
    async def test_outlet_with_messages_and_metadata(self):
        body = {
            "model": "test",
            "messages": [
                {"role": "user", "content": "أين المستشفى؟"},
                {"role": "assistant", "content": "نقدر نذهب للمستشفى"},
            ]
        }
        result = await self.f.outlet(body, __metadata__={"chat_id": "abc123"})
        last = result["messages"][-1]
        assert "نجم" in last["content"]
        assert "صبيطار" in last["content"]

    @pytest.mark.asyncio
    async def test_outlet_with_top_level_content(self):
        body = {"content": "نقدر نذهب للمستشفى"}
        result = await self.f.outlet(body)
        assert "نجم" in result["content"]
        assert "صبيطار" in result["content"]

    @pytest.mark.asyncio
    async def test_outlet_with_choices_format(self):
        body = {
            "choices": [
                {
                    "message": {"role": "assistant", "content": "نقدر نذهب للمستشفى"}
                }
            ]
        }
        result = await self.f.outlet(body)
        msg = result["choices"][0]["message"]
        assert "نجم" in msg["content"]
        assert "صبيطار" in msg["content"]

    @pytest.mark.asyncio
    async def test_outlet_with_choices_delta_format(self):
        body = {
            "choices": [
                {
                    "delta": {"content": "نقدر"}
                }
            ]
        }
        result = await self.f.outlet(body)
        assert "نجم" in result["choices"][0]["delta"]["content"]

    @pytest.mark.asyncio
    async def test_outlet_transforms_all_assistant_messages(self):
        body = {
            "messages": [
                {"role": "user", "content": "أين"},
                {"role": "assistant", "content": "جيد"},
                {"role": "user", "content": "شكراً"},
                {"role": "assistant", "content": "كثير"},
            ]
        }
        result = await self.f.outlet(body)
        assert result["messages"][1]["content"] == "مليح"
        assert result["messages"][3]["content"] == "بَرْشَا"
        assert result["messages"][0]["content"] == "أين"
        assert result["messages"][2]["content"] == "شكراً"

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


class TestInlet:
    def setup_method(self):
        from msa_tunisien_filter import Filter
        self.f = Filter()

    @pytest.mark.asyncio
    async def test_inlet_disabled_by_default(self):
        body = {
            "messages": [
                {"role": "user", "content": "نقدر"}
            ]
        }
        result = await self.f.inlet(body)
        assert result["messages"][0]["content"] == "نقدر"

    @pytest.mark.asyncio
    async def test_inlet_enabled_transforms_user_input(self):
        self.f.valves.transform_inlet = True
        body = {
            "messages": [
                {"role": "user", "content": "كثير"}
            ]
        }
        result = await self.f.inlet(body)
        assert result["messages"][0]["content"] == "بَرْشَا"

    @pytest.mark.asyncio
    async def test_inlet_empty_messages(self):
        self.f.valves.transform_inlet = True
        body = {"messages": []}
        result = await self.f.inlet(body)
        assert result == body

    @pytest.mark.asyncio
    async def test_inlet_disabled_when_filter_disabled(self):
        self.f.valves.enabled = False
        self.f.valves.transform_inlet = True
        body = {
            "messages": [
                {"role": "user", "content": "كثير"}
            ]
        }
        result = await self.f.inlet(body)
        assert result["messages"][0]["content"] == "كثير"

    @pytest.mark.asyncio
    async def test_inlet_with_metadata(self):
        self.f.valves.transform_inlet = True
        body = {
            "messages": [
                {"role": "user", "content": "جيد"}
            ]
        }
        result = await self.f.inlet(body, __metadata__={"chat_id": "x"})
        assert result["messages"][0]["content"] == "مليح"


class TestStream:
    def setup_method(self):
        from msa_tunisien_filter import Filter
        self.f = Filter()

    async def _feed_and_collect(self, chunks):
        """Feed a list of deltas through stream() and concatenate all
        non-empty emissions. Tests should verify that the joined output
        equals the expected transformation of the full input.
        """
        emissions = []
        for chunk in chunks:
            r = await self.f.stream({"content": chunk})
            emissions.append(r.get("content", ""))
        return "".join(emissions)

    @pytest.mark.asyncio
    async def test_stream_with_content(self):
        # The stream() method batches raw deltas into a 50-char buffer
        # and only emits a transformed payload when the buffer crosses
        # the threshold. Verify that a sequence of deltas, when joined
        # across all stream() calls, produces the expected transformation.
        # Total input length is 53 chars — well over the 50-char threshold,
        # so at least one batched emission must occur.
        deltas = ["نقدر", " ", "و", " ", "أروح", " ", "للعمل", " ", "كل", " ",
                  "يوم", " ", "صباحا", " ", "بكرها", " ", "في", " ",
                  "الخدمة", " ", "كل", " يوم"]
        full = "".join(deltas)
        joined = await self._feed_and_collect(deltas)
        assert joined == replace_exact_words(full)
        # The buffer should have been flushed at least once (we fed
        # well over 50 chars of input).
        assert "نجم" in joined
        assert "لخدمة" in joined

    @pytest.mark.asyncio
    async def test_stream_with_choices_delta(self):
        f = self.f
        deltas = ["نقدر", " ", "و", " ", "أروح", " ", "للعمل", " ", "كل", " ",
                  "يوم", " ", "صباحا", " ", "بكرها", " ", "في", " ",
                  "الخدمة", " ", "كل", " يوم"]
        emissions = []
        for chunk in deltas:
            r = await f.stream({
                "choices": [{"delta": {"content": chunk}}]
            })
            emissions.append(r["choices"][0]["delta"]["content"])
        joined = "".join(emissions)
        assert joined == replace_exact_words("".join(deltas))
        assert "نجم" in joined
        assert "لخدمة" in joined

    @pytest.mark.asyncio
    async def test_stream_with_choices_message(self):
        f = self.f
        deltas = ["نقدر", " ", "و", " ", "أروح", " ", "للعمل", " ", "كل", " ",
                  "يوم", " ", "صباحا", " ", "بكرها", " ", "في", " ",
                  "الخدمة", " ", "كل", " يوم"]
        emissions = []
        for chunk in deltas:
            r = await f.stream({
                "choices": [{"message": {"content": chunk}}]
            })
            emissions.append(r["choices"][0]["message"]["content"])
        joined = "".join(emissions)
        assert joined == replace_exact_words("".join(deltas))
        assert "نجم" in joined
        assert "لخدمة" in joined

    @pytest.mark.asyncio
    async def test_stream_with_metadata(self):
        f = self.f
        # 54 chars total — exceeds the 50-char batch threshold.
        deltas = ["جيد", " ", "في", " ", "العمل", " ", "كل", " ", "يوم", " ",
                  "صباحا", " ", "بكرها", " ", "في", " ", "الخدمة", " ",
                  "كل", " يوم", " إضافي"]
        emissions = []
        for chunk in deltas:
            r = await f.stream({"content": chunk}, __metadata__={"chat_id": "y"})
            emissions.append(r.get("content", ""))
        joined = "".join(emissions)
        assert joined == replace_exact_words("".join(deltas))
        assert "مليح" in joined
        assert "الخدمة" in joined

    @pytest.mark.asyncio
    async def test_stream_disabled(self):
        self.f.valves.enabled = False
        event = {"content": "نقدر"}
        result = await self.f.stream(event)
        assert result["content"] == "نقدر"

    @pytest.mark.asyncio
    async def test_stream_empty_content(self):
        event = {"content": ""}
        result = await self.f.stream(event)
        assert result["content"] == ""

    @pytest.mark.asyncio
    async def test_stream_no_content(self):
        event = {"foo": "bar"}
        result = await self.f.stream(event)
        assert result == event

    @pytest.mark.asyncio
    async def test_stream_partial_subword_held_in_buffer(self):
        """Subword tokens (قط, تين within النقطتين) must not be falsely
        translated as standalone dictionary entries. The stream buffer
        accumulates raw deltas; the transformation runs on the full
        accumulated buffer at the 50-char threshold, so النقطتين
        stays intact instead of being split into الن + قطوس + كرموس."""
        # LLM tokenizer splits النقطتين as الن + قط + تين
        deltas = ["الن", "قط", "تين", " ", "ثم", " ", "بعض", " ", "كلمات",
                  " ", "إضافية", " ", "تجاوز", " ", "الـ", "خمسين", " ",
                  "حرفا", " ", "إضافي"]
        joined = await self._feed_and_collect(deltas)
        full = "".join(deltas)
        # The buffered transformation matches replace_exact_words on the
        # full joined text.
        assert joined == replace_exact_words(full)
        # Critical: النقطتين is preserved as a unit, not split into
        # subword false matches.
        assert "النقطتين" in joined
        assert "قطوس" not in joined
        assert "كرموس" not in joined

    @pytest.mark.asyncio
    async def test_stream_complete_word_replaced_correctly(self):
        """Standalone word تين followed by enough context IS transformed
        to كرموس once the buffer flushes."""
        # 52 chars total — crosses the 50-char batch threshold.
        deltas = ["تين", " ", "و", " ", "بعض", " ", "كلمات", " ", "إضافية",
                  " ", "تجاوز", " ", "الـ", "خمسين", " ", "حرفا", " ",
                  "إضافي", " آخر"]
        joined = await self._feed_and_collect(deltas)
        full = "".join(deltas)
        assert joined == replace_exact_words(full)
        assert "كرموس" in joined

    @pytest.mark.asyncio
    async def test_stream_known_issue_example(self):
        """The exact user-reported example: النقطتين الأخيرتين stays correct."""
        for chunk in ["بمجرد", " ", "ما", " ", "تجاوب", " ", "على", " ",
                       "ه", "الن", "قط", "تين", " ", "ال", "أخير", "تين", "،"]:
            await self.f.stream({"content": chunk})
        # outlet flushes buffer
        body = {"messages": [{"role": "assistant",
                              "content": "بمجرد ما تجاوب على هالنقطتين الأخيرتين،"}]}
        result = await self.f.outlet(body)
        assert "قطوس" not in result["messages"][-1]["content"]
        assert "كرموس" not in result["messages"][-1]["content"]
        assert "النقطتين" in result["messages"][-1]["content"]
        assert "الأخيرتين" in result["messages"][-1]["content"]


class TestStreamConcurrentIsolation:
    """Regression tests for cross-chat stream contamination.

    OpenWebUI caches Filter instances as singletons, so two concurrent
    chats for the same user share one Filter instance. A single
    instance-level streaming buffer (self._stream_buf) would mix deltas
    from both chats. The fix keys the buffer by chat_id via __metadata__.
    These tests reproduce the contamination scenario and verify isolation.
    """

    def setup_method(self):
        from msa_tunisien_filter import Filter
        self.f = Filter()

    @pytest.mark.asyncio
    async def test_concurrent_streams_do_not_cross_contaminate(self):
        """Two concurrent chats streaming through the same Filter singleton
        must not leak text into each other's output. This is the exact
        regression for the m3llm.cafe cross-chat contamination bug."""
        # Chat A: chess-themed Arabic text, Chat B: news-themed Arabic text.
        # Both exceed the 50-char batch threshold so each flushes
        # independently. We interleave the deltas to simulate concurrent
        # streaming through the shared singleton.
        chat_a_deltas = ["الشطرنج", " ", "لعبة", " ", "مليحة", " ", "و", " ",
                         "نقدر", " ", "نلعبوها", " ", "كل", " ", "يوم", " ",
                         "في", " ", "الخدمة", " ", "و", " ", "في", " ", "الدار"]
        chat_b_deltas = ["الأخبار", " ", "اليوم", " ", "مليحة", " ", "و", " ",
                         "نقدر", " ", "نقراها", " ", "كل", " ", "صباح", " ",
                         "في", " ", "الخدمة", " ", "و", " ", "في", " ", "الدار"]
        meta_a = {"chat_id": "chess-chat-uuid"}
        meta_b = {"chat_id": "news-chat-uuid"}

        emissions_a: list[str] = []
        emissions_b: list[str] = []
        # Interleave: feed one delta from A, then one from B, simulating
        # concurrent streams arriving at the shared singleton.
        for i in range(max(len(chat_a_deltas), len(chat_b_deltas))):
            if i < len(chat_a_deltas):
                r = await self.f.stream({"content": chat_a_deltas[i]},
                                        __metadata__=meta_a)
                emissions_a.append(r.get("content", ""))
            if i < len(chat_b_deltas):
                r = await self.f.stream({"content": chat_b_deltas[i]},
                                        __metadata__=meta_b)
                emissions_b.append(r.get("content", ""))

        joined_a = "".join(emissions_a)
        joined_b = "".join(emissions_b)
        # Sub-threshold tails stay in the per-chat buffer; include them
        # to reconstruct the full transformed output for each chat.
        remainder_a = self.f._stream_bufs.get("chess-chat-uuid", "")
        remainder_b = self.f._stream_bufs.get("news-chat-uuid", "")
        full_a = "".join(chat_a_deltas)
        full_b = "".join(chat_b_deltas)

        # Each chat's emitted + buffered text must equal the transformation
        # of its OWN full input — not a mix of both. This is the core
        # isolation assertion: no cross-chat contamination.
        assert joined_a + remainder_a == replace_exact_words(full_a), (
            f"Chat A contaminated: got {(joined_a + remainder_a)!r}, "
            f"expected {replace_exact_words(full_a)!r}"
        )
        assert joined_b + remainder_b == replace_exact_words(full_b), (
            f"Chat B contaminated: got {(joined_b + remainder_b)!r}, "
            f"expected {replace_exact_words(full_b)!r}"
        )
        # The two inputs differ, so the outputs must differ.
        assert joined_a + remainder_a != joined_b + remainder_b
        # Critical: no chat B text appears in chat A's stream output.
        # "الأخبار" (news) is unique to chat B and must never appear
        # in chat A's emitted or buffered text.
        assert "الأخبار" not in (joined_a + remainder_a)
        assert "الشطرنج" not in (joined_b + remainder_b)

    @pytest.mark.asyncio
    async def test_outlet_resets_only_own_chat_buffer(self):
        """outlet(chat_id=X) must not reset chat Y's buffer — Y may still
        be streaming concurrently."""
        # Feed both chats below threshold so buffers are non-empty.
        await self.f.stream({"content": "جيد جدا"},
                            __metadata__={"chat_id": "chat-x"})
        await self.f.stream({"content": "كثير جدا"},
                            __metadata__={"chat_id": "chat-y"})
        # Both buffers should be populated.
        assert self.f._stream_bufs.get("chat-x")
        assert self.f._stream_bufs.get("chat-y")
        # outlet for chat-x must drop only chat-x's buffer.
        await self.f.outlet({"messages": []},
                            __metadata__={"chat_id": "chat-x"})
        assert "chat-x" not in self.f._stream_bufs
        assert "chat-y" in self.f._stream_bufs

    @pytest.mark.asyncio
    async def test_stream_without_metadata_falls_back_to_default(self):
        """When __metadata__ is None (legacy callers, some tests), the
        filter must still function using a shared default buffer."""
        deltas = ["جيد", " ", "في", " ", "العمل", " ", "كل", " ", "يوم", " ",
                  "صباحا", " ", "بكرها", " ", "في", " ", "الخدمة", " ",
                  "كل", " يوم", " إضافي"]
        emissions = []
        for chunk in deltas:
            r = await self.f.stream({"content": chunk})
            emissions.append(r.get("content", ""))
        joined = "".join(emissions)
        assert joined == replace_exact_words("".join(deltas))
        assert "مليح" in joined


class TestStreamIntraChatBlockIsolation:
    """Regression tests for intra-chat stream contamination.

    Within a single chat turn, the model emits multiple `message` output
    blocks (pre-function-call + post-function-call) separated by non-content
    events (function_call, function_call_output, reasoning). These blocks
    share the same chat_id, so they share the same per-chat buffer. A
    sub-threshold tail from block N (held in the buffer because it's <50
    chars) would leak into block N+1 when the next block's deltas push the
    buffer over the threshold. The fix resets the buffer at block
    boundaries (non-content events). See AGENTS.md "Filter state isolation".
    """

    def setup_method(self):
        from msa_tunisien_filter import Filter
        self.f = Filter()

    @pytest.mark.asyncio
    async def test_non_content_event_resets_buffer(self):
        """A non-content event (function call, reasoning transition) must
        drop any sub-threshold tail so it does not prepend to the next
        message block. This is the exact regression for the m3llm.cafe
        intra-chat contamination bug (chat ff54e86e)."""
        meta = {"chat_id": "intra-chat-uuid"}
        # Block 1: stream a short tail that stays under the 50-char
        # threshold (so it remains in the buffer).
        tail = "si j'ai déjà des inf"
        r = await self.f.stream({"content": tail}, __metadata__=meta)
        assert r["content"] == ""  # deferred (under threshold)
        assert self.f._stream_bufs.get("intra-chat-uuid") == tail
        # Non-content event: a function_call block boundary. This must
        # reset the buffer so the tail does not leak into block 2.
        await self.f.stream({"choices": [{"delta": {}}]}, __metadata__=meta)
        assert self.f._stream_bufs.get("intra-chat-uuid", "") == "", (
            "Block boundary did not reset the buffer — tail would leak"
        )
        # Block 2: stream content that starts with what would complete
        # the tail ("os sur toi" → "infos sur toi"). The buffer must be
        # empty, so the emitted text must NOT contain the leaked tail.
        block2 = "os sur toi... Asslema ! Voici les actualités."
        r = await self.f.stream({"content": block2}, __metadata__=meta)
        emitted = r.get("content", "")
        # The leaked tail "inf" must NOT be prepended to block 2.
        assert not emitted.startswith("inf"), (
            f"Tail leaked into block 2: {emitted!r}"
        )
        assert "si j'ai déjà des inf" not in emitted, (
            f"Block 1 tail contaminated block 2: {emitted!r}"
        )

    @pytest.mark.asyncio
    async def test_consecutive_content_events_accumulate_normally(self):
        """Consecutive content events (no block boundary between them)
        must still accumulate into the same buffer and flush together
        when crossing the threshold. This verifies the fix does not
        break normal batching."""
        meta = {"chat_id": "normal-batch-uuid"}
        deltas = ["الشطرنج", " ", "لعبة", " ", "مليحة", " ", "و", " ",
                  "نقدر", " ", "نلعبوها", " ", "كل", " ", "يوم", " ",
                  "في", " ", "الخدمة"]
        emissions = []
        for chunk in deltas:
            r = await self.f.stream({"content": chunk}, __metadata__=meta)
            emissions.append(r.get("content", ""))
        joined = "".join(emissions)
        remainder = self.f._stream_bufs.get("normal-batch-uuid", "")
        full = "".join(deltas)
        # The full transformed text must be reconstructable from emitted
        # + buffered, with no loss.
        assert joined + remainder == replace_exact_words(full), (
            f"Normal batching broken: got {(joined + remainder)!r}, "
            f"expected {replace_exact_words(full)!r}"
        )

    @pytest.mark.asyncio
    async def test_reasoning_event_resets_buffer(self):
        """A reasoning event (no content, no choices with delta.content)
        must also reset the buffer — reasoning blocks are boundaries
        between message blocks in the Responses API output array."""
        meta = {"chat_id": "reasoning-boundary-uuid"}
        # Stream a sub-threshold tail.
        await self.f.stream({"content": "canicule qui nous tombe"},
                             __metadata__=meta)
        assert self.f._stream_bufs.get("reasoning-boundary-uuid")
        # Reasoning event: no content, no choices.
        await self.f.stream({}, __metadata__=meta)
        assert self.f._stream_bufs.get("reasoning-boundary-uuid", "") == "", (
            "Reasoning boundary did not reset the buffer"
        )


class TestGardenerPlants:
    """Test that gardener plant names are correctly tunisified"""

    def test_orange(self):
        assert replace_exact_words("برتقال") == "بوردڨان"

    def test_watermelon_tunisian_key(self):
        assert replace_exact_words("دلاعة") == "دلاع"

    def test_watermelon_msa_key(self):
        assert replace_exact_words("بطيخ") == "دلاع"

    def test_tomato(self):
        assert replace_exact_words("طماطم") == "طماطم"

    def test_cucumber(self):
        assert replace_exact_words("خيار") == "فقوس"

    def test_onion(self):
        assert replace_exact_words("بصل") == "بصلة"

    def test_pepper(self):
        assert replace_exact_words("فلف") == "فلفلة"

    def test_pepper_female_form(self):
        assert replace_exact_words("فلفة") == "فلفلة"

    def test_hot_pepper(self):
        assert replace_exact_words("فلف حار") == "فلفلة حارة"

    def test_sweet_pepper(self):
        assert replace_exact_words("فلف حلو") == "فلفلة حلوة"

    def test_zucchini(self):
        assert replace_exact_words("قرع") == "قرعة"

    def test_eggplant(self):
        assert replace_exact_words("باذنجان") == "بتنجان"

    def test_lettuce(self):
        assert replace_exact_words("خس") == "خس"

    def test_cabbage(self):
        assert replace_exact_words("ملفوف") == "كرنب"

    def test_spinach(self):
        assert replace_exact_words("سبانخ") == "سبانخ"

    def test_parsley(self):
        assert replace_exact_words("بقدونس") == "معدنوس"

    def test_coriander(self):
        assert replace_exact_words("كزبرة") == "كسبر"

    def test_fennel(self):
        assert replace_exact_words("شمرة") == "بسباس"

    def test_artichoke(self):
        assert replace_exact_words("غنصرية") == "قنارية"

    def test_beetroot(self):
        assert replace_exact_words("بنجر") == "باربا"

    def test_apple(self):
        assert replace_exact_words("تفاحة") == "تفاح"

    def test_peach(self):
        assert replace_exact_words("خوخة") == "خوخ"

    def test_apricot(self):
        assert replace_exact_words("مشمشة") == "مشماش"

    def test_strawberry(self):
        assert replace_exact_words("فراولو") == "فريز"

    def test_strawberry_msa(self):
        assert replace_exact_words("فراولة") == "فريز"

    def test_banana(self):
        assert replace_exact_words("موز") == "بنان"

    def test_grape(self):
        assert replace_exact_words("عنب") == "عنب"

    def test_pomegranate(self):
        assert replace_exact_words("رمان") == "رمان"

    def test_pear(self):
        assert replace_exact_words("أنجاص") == "أنجاص"

    def test_prickly_pear(self):
        assert replace_exact_words("صبار") == "هندي"

    def test_carrot_tunisian(self):
        assert replace_exact_words("سفنارية") == "سفنارية"

    def test_fig(self):
        assert replace_exact_words("تين") == "كرموس"

    def test_mint(self):
        assert replace_exact_words("نعناع") == "نعنع"

    def test_thyme(self):
        assert replace_exact_words("زعتر") == "زعتر"

    def test_cauliflower(self):
        assert replace_exact_words("قرنبيط") == "قرنبيط"

    def test_radish(self):
        assert replace_exact_words("فجل") == "فجل"

    def test_pumpkin(self):
        assert replace_exact_words("يقطين") == "يقطين"

    def test_garlic(self):
        assert replace_exact_words("ثوم") == "ثوم"

    def test_pea(self):
        assert replace_exact_words("جلابية") == "جلبانة"

    def test_bean(self):
        assert replace_exact_words("لوبياء") == "لوبيا"

    def test_potato(self):
        assert replace_exact_words("بطاطس") == "بطاطا"

    def test_lemon(self):
        assert replace_exact_words("ليم") == "ليم"

    def test_grapefruit(self):
        assert replace_exact_words("زبيلع") == "زبيلع"

    def test_pineapple(self):
        assert replace_exact_words("أناناس") == "أناناس"

    def test_saffron(self):
        assert replace_exact_words("زعفران") == "زعفران"

    def test_olive(self):
        assert replace_exact_words("زيتون") == "زيتون"

    def test_rice(self):
        assert replace_exact_words("رز") == "روز"

    def test_wheat(self):
        assert replace_exact_words("قمح") == "قمح"

    def test_corn(self):
        assert replace_exact_words("ذرة") == "ذرة"

    def test_orange_tree(self):
        assert replace_exact_words("شجرة البرتقال") == "شجرة بوردڨان"


class TestWordBoundaryProtection:
    """Ensure dictionary keys are never matched as substrings of larger words"""

    def test_embedded_substring_preserved_baqtaa(self):
        """بقطعة contains 'قط' but must NOT be translated to قطوس inside it"""
        result = replace_exact_words("هذا بقطعة")
        assert "بقطوس" not in result
        assert "قطوس" not in result

    def test_embedded_substring_preserved_qitarr(self):
        """قطار contains 'قط' but must NOT be translated to قطوس inside it"""
        result = replace_exact_words("قطار")
        assert "قطوس" not in result

    def test_multi_word_inside_larger_phrase_preserved(self):
        """في العملية contains 'في العمل' but must NOT be replaced"""
        result = replace_exact_words("في العملية")
        assert "الخدمة" not in result
        assert "العملية" in result

    def test_tatweel_does_not_split_word(self):
        """بقطـعة (with tatweel) must not be split at tatweel boundary"""
        result = replace_exact_words("بقطـعة")
        assert "قطوس" not in result

    def test_standalone_qat_still_translates(self):
        """Standalone 'قط' must still translate to 'قطوس'"""
        result = replace_exact_words("القط")
        assert "القطوس" in result or result == "القطوس"

    def test_standalone_fi_al_amal_still_translates(self):
        """Standalone 'في العمل' must still translate to 'في الخدمة'"""
        result = replace_exact_words("في العمل")
        assert "في الخدمة" in result or result == "في الخدمة"