# -*- coding: utf-8 -*-
"""
MSA vers Tunisien Filter  
Transforme l'arabe MSA (Standard) en dialecte tunisien
Version: 7.0.0 - Pure exact word match only
"""

from pydantic import BaseModel, Field
from typing import Dict

MSA_TO_TUNISIAN: Dict[str, str] = {
    # PRONOMS
    "أنت": "انتي", 
    "أنتم": "انتم",
    "هو": "هوا",
    "هي": "هيا",
    "نحن": "احنا",
    "هم": "هوم",
    
    # DEMONSTRATIFS
    "هذا": "هاذا",
    "ذلك": "هاداك", 
    "هناك": "غادي",
    "هذه": "هذي",
    "دي": "هذي",
     "كده": "هكا",
     "بس": "كان",
    
    # QUESTIONS
    "لماذا": "علاش",
    "كيف": "كيفاش",
    "متى": "وقتاش",
    "أين": "وين", 
    "من": "شكون",
    "كم": "قداش",
    
    # NEGATION
    "ليس": "ماش",
    
     # Verbes - formes tunisiennes différentes
   "أريد": "نحب",
    "أجلس": "أقاعد",
    "يأتي": "يجي",

    # QUANTITES
    "كثير": "بَرْشَا",
   # Nombres - quelques différences
    "اثنان": "ثنين",
    "اثنتان": "ثنين",
    "ثلاثة": "تلاتة",


    # TEMPS
    "بعدين": "بعدك",
    "غداً": "غدوة",
    "أمس": "البارح",
    "الآن": "هلق",
    "الغذاء": "الفطور",
    
    # FAMILLE
    "أب": "بابا",
    "أم": "ماما",
    "أخت": "اخت", 
    "ابنة": "بنت",
    
    # NOURRITURE
    "خبز": "خيز",
    "سمك": "حوت",
    "ماء": "مي",
    "مقهى": "قهوة",
    "شاي": "لاتاي",
    
    # OBJETS
    "منزل": "دار",
    "هاتف": "موبايل",
    "سيارة": "عربة",
    "قلم": "ستيلو",
    "متجر": "الدكان",
    "العطار": "الدكان",
    
    # EXPRESSIONS
    "مع السلامة": "بالسلامة",
    "حسناً": "باهي",
    "مغلق": "مسكر",
    
    # VOCABULAIRE
    "الحارس": "عساس",
    "المستشفى": "الصبيطار",
    "الحديقة": "الجردة",
    "الجنان": "الجنان",
    "العمل": "الخدمة",
    "الخدمة": "الشغل", 
    "المال": "دراهم",
    
    # NOMBRES
    "اثنان": "ثنين",
    "اثنتان": "ثنين",
    "ثلاثة": "تلاتة",
    
    # VETEMENTS
    "حزام": "سباط",
    "قميص": "سورية",
    
    # MAISON
    "نافذة": "تاقة",
    "مطبخ": "كوجينة",
    
    # TRANSPORTS
    "حافلة": "كار",
    
    # OUTILS
    "سكين": "موس",
    
    # BODY
    "رجل": "راجل",  # 5
    "امرأة": "مرا",  # 6

    # ADJECTIVES
    "سيء": "خايِب",  # 9

    # NEGATION
    "بس": "لكن",
    "لا": "لاء",  # 11

    # FOOD
    "سمك": "حوت",  # 14
    "شاي": "لاتاي",  # 15

    # TIME
    "يوم": "نهار",  # 18

    # HOME
    "بيت": "دار",  # 20

    # FAMILY
    "أب": "بو",  # 2

    # FRUITS
    "برتقال": "بوردڨاً",  # orange

    # GREETINGS
    "شكراً": "يعيشك",  # thank you

    # POISSONS
    "داودة": "وراطة",  # daurade
    "أسقون": "سمكبري",  # maquereau
    "سردين": "سردينة",  # sardine
    "أنشوفة": "نشوبا",  # anchois
    "قرش": "كلب بحر",  # requin
    "بونات": "بونيطة",  # bonite

    # FRUITS DE MER
    "حبّار": "حبار",  # calmar
    "ريبيان": "كريڨات",  # crevette
    "أخطبوط": "قرنيط",  # poulpe/octopus
    "سلطع": "صلمع",  # crabe
    
    # VERBES
    "أشفى": "مشفى",
    "اخلص": "اخلص",
    "تعال": "اجى",
    "جاء": "اجى",
    "وصل": "هز",
    "غضب": "اتغشش",
    "خروف": "علوش",
    "يقدر": "ينجم",
    "نقدر": "نجم",
    "نام": "نرقد",
    "نائم": "نرقد",
    "القط": "القطوسة",
    "في العمل": "في الشغل",
    "الآن": "التو",
    "بيضة": "عظمة",
}


def replace_exact_words(text: str) -> str:
    """
    Replace only exact word matches (token = full word with no partial)
    Split by whitespace only, replace exact matches
    """
    import re
    
    # Split text by whitespace to get tokens
    tokens = re.split(r'(\s+)', text)
    
    result = []
    for token in tokens:
        # Skip whitespace-only tokens
        if re.match(r'^\s+$', token):
            result.append(token)
            continue
            
        # Check for exact match in dictionary
        if token in MSA_TO_TUNISIAN:
            result.append(MSA_TO_TUNISIAN[token])
        else:
            result.append(token)
    
    return ''.join(result)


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
        
        # Replace exact words only
        text = replace_exact_words(text)
        
        body["content"] = text
        return body
