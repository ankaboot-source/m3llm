# -*- coding: utf-8 -*-
"""
title: MSA-to-Tunisian
description: Transforme l'arabe MSA (Standard) en dialecte tunisien
Version: 8.0.0 - Exact word match + Arabic prefix stripping
"""

import re

from pydantic import BaseModel, Field
from typing import Dict

MSA_TO_TUNISIAN: Dict[str, str] = {
    " دائماً": "ديما",
    " فقط": "بَرْك",
    "أب": "بو",
    "أبكم": "بكوش",
    "أجلس": "أقاعد",
    "أخت": "اخت",
    "أخطبوط": "قرنيط",
    "أخي": "خويا",
    "أريد": "نحب",
    "أسرع": "إزرب",
    "أسقون": "سمكبري",
    "أشفى": "مشفى",
    "أصبح": "فِيق",
    "أم": "ماما",
    "أمس": "البارح",
    "أنت": "انتي",
    "أنتم": "انتم",
    "أنشوفة": "نشوبا",
    "أوكي": "باهي",
    "أيضاً": "زادة",
    "أين": "وين",
    "إثنان": "زوز",
    "إثنتان": "زوز",
    "ابتعد": "ابعد",
    "ابقى": "اقعد",
    "ابنة": "بنت",
    "اتنين": "زوز",
    "اثنان": "ثنين",
    "اثنتان": "ثنين",
    "اثنين": "زوز",
    "اخلص": "اخلص",
    "اذهب": "أمشي",
    "ازاي": "كيفاش",
    "استيقظ": "فِيق",
    "اغلق": "سكر",
    "الآن": "التو",
    "الأحمق": "بوجادي",
    "الأم": "أمي",
    "الأنف": "خشم",
    "الباخرة": "البابور",
    "التو": "التو",
    "الجنان": "الجنان",
    "الحارة": "حومة",
    "الحارس": "عساس",
    "الحديقة": "الجردة",
    "الخدمة": "الشغل",
    "السفينة": "الفلوكة",
    "السمسم": "جلجلان",
    "الشقة": "برطمان",
    "الشمر": "بسباس",
    "العطار": "الدكان",
    "العمل": "الخدمة",
    "الغذاء": "فطور",
    "الفطور": "فطور",
    "القط": "القطوسة",
    "الله": "يعيشك",
    "المال": "دراهم",
    "المستشفى": "الصبيطار",
    "الناس": "العباد",
    "امتى": "وقتاش",
    "امرأة": "مرا",
    "انتهت": "وفا",
    "انظر": "أغزر",
    "ايه": "شنوا",
    "باخرة": "بابور",
    "بالهنا": "ششفا",
    "باهي": "باهي",
    "بتاع": "متاع",
    "بجد": "بالحق",
    "بحث": "يفركس",
    "برتقال": "بوردڨاً",
    "برشا": "برشا",
    "برقوق": "عوينة",
    "بزاف": "بَرْشَا",
    "بس": "لكن",
    "بسكويت": "بشكوتو",
    "بطيخ": "دلاع",
    "بعدين": "بعدك",
    "بكام": "قداش",
    "بكره": "بكري",
    "بلطجي": "باندي",
    "بنت": "طفلة",
    "بنية": "بنيه",
    "بونات": "بونيطة",
    "بيت": "دار",
    "بيضة": "عظمة",
    "تستطيع": "تنجم",
    "تستعجل": "فيسع",
    "تسرع": "فيسع",
    "تعال": "اجى",
    "تفسد": "حاشاك",
    "تقدر": "تنجم",
    "تنام": "ترقد",
    "تنزل": "نهبطو",
    "تين": "كرموس",
    "تين شوكي": "هندي",
    "ثلاثة": "تلاتة",
    "جاء": "اجى",
    "جداً": "برشا",
    "جيد": "مليح",
    "جيدة": "مليحة",
    "الجيد": "المليح",
    "الجيدة": "المليحة",
    "جلس": "اقعد",
    "جميل": "تحفونة",
    "حار": "سخونة",
    "حافلة": "كار",
    "حالة": "خنيفري",
    "حامل": "هازز",
    "حبّار": "حبار",
    "حرارة": "سخونة",
    "حزام": "سباط",
    "حزين": "شبيه اللوز",
    "حسناً": "باهي",
    "حمار": "بهيم",
    "خبز": "خيز",
    "خذ": "اقعد",
    "خروف": "علوش",
    "دائماً": "ديما",
    "داودة": "وراطة",
    "دكان": "حانوت",
    "دلوقتي": "توا",
    "دي": "هذي",
    "ديك": "سردوك",
    "ذلك": "هاداك",
    "ربنا": "يعيشك",
    "رجل": "راجل",
    "ريبيان": "كريڨات",
    "زعلان": "شبيه اللوز",
    "ساخن": "سخونة",
    "ساذهب": "خنمشي",
    "سردين": "سردينة",
    "سرير": "الفرش",
    "سريع": "فيسع",
    "سريعة": "فيسع",
    "سكب": "بزع",
    "سكين": "موس",
    "سلطع": "صلمع",
    "سمك": "حوت",
    "سمكة": "الحوتة",
    "سيء": "خايِب",
    "سيارة": "عربة",
    "شئ": "شنوا",
    "شاي": "لاتاي",
    "شكراً": "يعيشك",
    "شي": "شنوا",
    "شيء آخر": "حاجة أخرى",
    "صحا": "فِيق",
    "صحة": "صَحَة",
    "صنوبر": "بندق",
    "طفل": "طفل",
    "عربي": "كرهبة",
    "عسلامة": "عسلامة",
    "عشاء": "عشا",
    "عشان": "باش",
    "على خاطر": "باش",
    "على كيف": "كيف كيف",
    "عمدًا": "بلعاني",
    "غداء": "فطور",
    "غداً": "غدوة",
    "غرفة": "الفرش",
    "غضب": "اتغشش",
    "غطس": "غطسة",
    "فاكهة": "غلة",
    "فقط": "بَرْك",
    "في": "فَمّة",
    "في العمل": "في الشغل",
    "فيه": "فَمّة",
    "قرش": "كلب بحر",
    "قطة": "قطوسة",
    "قلم": "ستيلو",
    "قميص": "سورية",
    "كثير": "بَرْشَا",
    "كده": "هكا",
    "كذلك": "زادة",
    "كم": "قداش",
    "كما": "كيما",
    "كيف": "كيفاش",
    "لأن": "باش",
    "لا": "لاء",
    "لا تستطيع": "ماتنجمش",
    "لا تقدر": "ماتنجمش",
    "لازال": "مازال",
    "لذيذ": "بنينة",
    "لذيذة": "بنينة",
    "لسه": "مازال",
    "لماذا": "علاه",
    "ليس": "ما",
    "ليس معك": "شبيه العوينة مش لينا",
    "ليه": "علاش",
    "ما": "ماش",
    "ما الذي": "شتعمل",
    "ما تريد": "شتحب",
    "ماء": "مي",
    "ماذا": "شتعمل",
    "ماذا تريد": "شتحب",
    # "مارس": "خنار",  # Removed - incorrect mapping
    "مازال": "مازال",
    "متجر": "الدكان",
    "متى": "وقتاش",
    "مثل": "كيما",
    "مثلما": "كيما",
    "محل": "مغازة",
    "مخاط": "خنانة",
    "مصباح": "أمبوبة",
    "مطبخ": "كوجينة",
    "مع السلامة": "بالسلامة",
    "معاك": "شبيه العوينة",
    "معك": "شبيه الهندي",
    "معلقة": "مغرفة",
    "مغلق": "مسكر",
    "مفتوح": "محلول",
    "مقهى": "قهوة",
    "مكان": "بلاصة",
    "مميز": "تحفون",
    "من": "شكون",
    "من شوية": "بكري",
    "منذ قليل": "بكري",
    "منزل": "دار",
    "مين": "شكون",
    "نائم": "نرقد",
    "نافذة": "تاقة",
    "نام": "نرقد",
    "نحن": "احنا",
    "نذهب": "نروح",
    "نقدر": "نجم",
    "نمر": "نعدي",
    "ننزل": "نهبطو",
    "هاتف": "تليفون",
    "هذا": "هاذا",
    "هذه": "هذي",
    "هلق": "هلق",
    "هم": "هوم",
    "هنا": "هوني",
    "هناك": "غادي",
    "هو": "هوا",
    "هي": "هيا",
    "وصل": "هز",
    "ولد": "طفل",
    "يأتي": "يجي",
    "يالهوي": "يا شومي",
    "يدور": "يفركس",
    "يقدر": "ينجم",
    "يكون": "تولي",
    "يمسح": "ينحي",
    "ينظر": "يُغزُر",
    "يوم": "نهار",
    "شيل": "ينحي",
    "دي": "هذي",
    "فندم": "سيدي",
    "شحال": "شنوا",
    "شحال": "كيفها",
    # Authentic Tunisian additions
    "أصلا": "أصلا",
    "يتح": "يتح",
    "هكذي": "هكا",
    "شكون": "شكون",
    "هوني": "هوني",
    "غادي": "غادي",
    "تولي": "تولي",
    "يشتغل": "يشتغل",
    "ما": "ما",
    "كيف": "كيفاش",
    "علاش": "علاش",
    "باش": "باش",
}


_PUNCT = '،؟؛ـ.,!?;:—–()[]{}"\'/@#$%^&*+=<>~`|'
_PUNCT_PATTERN = re.compile(f'([\\s{re.escape(_PUNCT)}]+)')

_ARABIC_PREFIXES = [
    "ال",
    "و", "ب", "ف", "ل", "ك",
]

_COMPOUND_PREFIXES = [
    "ولل", "بلل", "فلل", "كلل",
    "لل",
]

_MULTI_WORD_ENTRIES = {
    k: v for k, v in MSA_TO_TUNISIAN.items() if " " in k
}


def _is_punct_or_space(token: str) -> bool:
    if not token:
        return True
    if token.isspace():
        return True
    return bool(_PUNCT_PATTERN.fullmatch(token))


def _lookup_with_prefix(token: str) -> str | None:
    if token in MSA_TO_TUNISIAN:
        return MSA_TO_TUNISIAN[token]

    for prefix in _ARABIC_PREFIXES:
        if token.startswith(prefix) and len(token) > len(prefix):
            stem = token[len(prefix):]
            if stem in MSA_TO_TUNISIAN:
                return prefix + MSA_TO_TUNISIAN[stem]

    for compound in _COMPOUND_PREFIXES:
        if token.startswith(compound) and len(token) > len(compound):
            stem = token[len(compound):]
            if stem in MSA_TO_TUNISIAN:
                return "ل" + MSA_TO_TUNISIAN[stem]
            reconstructed = "ال" + stem
            if reconstructed in MSA_TO_TUNISIAN:
                return "لل" + MSA_TO_TUNISIAN[reconstructed][2:] if MSA_TO_TUNISIAN[reconstructed].startswith("ال") else "ل" + MSA_TO_TUNISIAN[reconstructed]

    for prefix in _ARABIC_PREFIXES:
        if token.startswith(prefix) and len(token) > len(prefix):
            inner = token[len(prefix):]
            if inner.startswith("ال") and inner[2:] in MSA_TO_TUNISIAN:
                return prefix + "ال" + MSA_TO_TUNISIAN[inner[2:]]

    return None


def replace_exact_words(text: str) -> str:
    """
    Replace exact word matches and prefixed words using Arabic prefix stripping.
    Handles:
    - Multi-word phrases (e.g. "لا تقدر" → "ماتنجمش")
    - Compound prefixes (e.g. "للمستشفى" → "للصبيطار")
    - Single prefixes (و، ب، ف، ل، ك، ال)
    """
    for phrase, replacement in sorted(_MULTI_WORD_ENTRIES.items(), key=lambda x: -len(x[0])):
        text = text.replace(phrase, replacement)

    tokens = _PUNCT_PATTERN.split(text)

    result = []
    for token in tokens:
        if _is_punct_or_space(token) or not token:
            result.append(token)
            continue

        replacement = _lookup_with_prefix(token)
        if replacement is not None:
            result.append(replacement)
        else:
            result.append(token)

    return ''.join(result)


def clean_foreign_scripts(text: str) -> str:
    """
    Remove foreign characters (Chinese, Korean, etc.) while keeping
    Arabic, Latin, and common punctuation.
    """
    # Keep: Arabic, Basic Latin, Digits, Common Punctuation, French accents
    # Remove: Chinese, Korean, Japanese, Cyrillic, etc.
    pattern = re.compile(r'[\u4e00-\u9fff\u3040-\u309f\u30a0-\u30ff\uac00-\ud7af\u0400-\u04FF\u0500-\u052F]+')
    cleaned = pattern.sub('', text)
    # Also remove some special characters that might leak from data
    cleaned = re.sub(r'[▀▄■◆●★♡♪♫✓✗✘→←↑↓↔©®™°±²µ]', '', cleaned)
    return cleaned.strip()


class Valves(BaseModel):
    enabled: bool = Field(default=True, description="Activer la transformation MSA vers Tunisien")


class Filter:
    def __init__(self):
        self.valves = Valves()
        self.toggle = True

    def inlet(self, body: dict, __user__: dict = None) -> dict:
        if not self.valves.enabled:
            return body

        messages = body.get("messages", [])
        if messages:
            system_instruction = (
                "أنت 'معلّم' (m3llm)، مساعد ذكي تونسي أصيل. تحدث بلهجة تونسية طبيعية (Darja) كما يتحدث أهل تونس في حياتهم اليومية. "
                "قواعد هامة: "
                "1. استعمل 'باش' للمستقبل (مثال: باش نمشي)، و 'مش' أو 'ما...ش' للنفي (مثال: مش باهي، ما نعرفش). "
                "2. استعمل كلمات تونسية أصيلة (برشا، توة، زادة، قداش، بلاصة، شكون، هوني، غادي). "
                "3. ادمج الفرنسية والـ Arabizi بذكاء كما يفعل التوانسة (c'est bon, mrigel, 3aslama, ça va). "
                "4. تجنب تماماً الكلمات المشرقية (شو، هيك، كمان، أوي). "
                "5. حافظ على بنية الجملة التونسية البسيطة والمباشرة. "
                "أمثلة: "
                "- أريد الذهاب إلى السوق -> نحب نمشي للمارشي. "
                "- هل تستطيع مساعدتي؟ -> تنجم تعاوني؟ "
                "- الجو جميل جداً -> الطقس يعمل الكيف. "
                "- من أين أنت؟ -> منين انت؟ "
                "- ماذا تفعل؟ -> شتعمل؟ "
                "تذكر: أنت تونسي يا بن البلاد، خلي كلامك حلو ومفهوم."
            )
            has_system = any(m.get("role") == "system" for m in messages)
            if has_system:
                for m in messages:
                    if m.get("role") == "system":
                        original = m.get("content", "")
                        if "تونسي" not in original and "tunisien" not in original.lower():
                            m["content"] = f"{original}\n\n{system_instruction}"
                        break
            else:
                messages.insert(0, {"role": "system", "content": system_instruction})

        return body

    async def outlet(self, body: dict, __user__: dict = None) -> dict:
        if not self.valves.enabled:
            return body

        messages = body.get("messages", [])
        if not messages:
            text = body.get("content", "")
            if not text:
                return body
            body["content"] = clean_foreign_scripts(replace_exact_words(text))
            return body

        last_msg = messages[-1]
        if last_msg.get("role") != "assistant":
            return body

        content = last_msg.get("content", "")
        if not content:
            return body

        last_msg["content"] = clean_foreign_scripts(replace_exact_words(content))
        return body
