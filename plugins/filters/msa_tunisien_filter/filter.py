# -*- coding: utf-8 -*-
"""
MSA vers Tunisien Filter
Transforme l'arabe MSA (Standard) en dialecte tunisien
Version: 1.0.0
"""

from pydantic import BaseModel, Field
from typing import Dict

MSA_TO_TUNISIAN: Dict[str, str] = {
    # Pronoms personnels - uniquement les formes différentes
    "أنا": "انا",
    "أنت": "انتي",
    "أنتم": "انتم",
    "هو": "هوا",
    "هي": "هيا",
    "نحن": "احنا",
    "هم": "هوم",
    
    # Pronoms démonstratifs - différents de MSA
    "هذا": "هاذا",
    "ذلك": "هاداك",
    "هنا": "هوني",
    "هناك": "غادي",
    
    # Pronoms interrogatifs - différents de MSA
    "من": "شنو",
    "أين": "وين",
    "متى": "وقتاش",
    "كيف": "كيفاش",
    "لماذا": "علاش",
    "كم": "بركا",
    
    # Négation - différentes de MSA
    "ليس": "ماش",
    
    # Verbes - formes tunisiennes différentes
    "أذهب": "نذهب",
    "آكل": "كل",
    "أشرب": "شرب",
    "أتكلم": "هدر",
    "أفهم": "يفهم",
    "أريد": "نحب",
    "أجلس": "قاعد",
    "أمشي": "ماشي",
    "يأتي": "يجي",
    "أقول": "نقول",
    
    # Quantités - IMPORTANT: بركا pour banyak
    "كثير": "بركا",
    
    # Nombres - quelques différences
    "اثنان": "ثنين",
    "اثنتان": "ثنين",
    "ثلاثة": "تلاتة",
    
    # Adjectifs courants - quelques formes différentes
    "سعيد": "مسعد",
    "فارغ": "فاضي",
    
    # Couleurs -去掉 alef initial
    "أبيض": "ابيض",
    "أسود": "اسود",
    "أحمر": "احمر",
    "أخضر": "اخضر",
    "أزرق": "ازرق",
    "أصفر": "اصفر",
    
    # Temps - formes tunisiennes
    "أمس": "البارح",
    "غدا": "الغلّ",
    "الآن": "هلق",
    
    # Lieux - certaines formes
    "منزل": "دار",
    "هاتف": "موبايل",
    "سيارة": "عربة",
    
    # Famille
    "أب": "بابا",
    "أم": "ماما",
    "زوجة": "مرتي",
    "ابنة": "بنت",
    
    # Nourriture
    "خبز": "خيز",
    "ماء": "مي",
    "مقهى": "قهوة",
    
    # Expressions courantes - tunisiennes
    "مع السلامة": "بالسلامة",
    "شكراً": "شكرا",
    "من فضلك": "برجا",
    "نعم": "اي",
    "حسناً": "حسنا",
    
    # Pronoms relatifs
    "الذي": "اللي",
    "التي": "اللي",
    
    # Mots MSA fréquents modifiés
    "ان": "ين",
    "قد": "قد",
}


class Valves(BaseModel):
    enabled: bool = Field(default=True, description="Activer la transformation MSA vers Tunisien")


class Filter:
    def __init__(self):
        self.valves = Valves()
        self.toggle = True

    async def outlet(self, body: dict) -> dict:
        if not self.valves.enabled:
            return body
        
        text = body.get("content", "")
        if not text:
            return body
        
        for msa_word, tunisian_word in MSA_TO_TUNISIAN.items():
            if msa_word in text:
                text = text.replace(msa_word, tunisian_word)
        
        body["content"] = text
        return body