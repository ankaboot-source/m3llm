# -*- coding: utf-8 -*-
"""
title: MSA-to-Tunisian
description: Transforme l'arabe MSA (Standard) en dialecte tunisien
Version: 10.0.0 - Full OpenWebUI compatibility: inlet + stream + outlet with __metadata__
"""

import re

from pydantic import BaseModel, Field
from typing import Dict, Optional, Any

MSA_TO_TUNISIAN: Dict[str, str] = {
    " دائماً": "ديما",
    " فقط": "بَرْك",
    "أب": "بو",
    "أبكم": "بكوش",
    "أجلس": "أقعد",
    "أخت": "اخت",
    "أخطبوط": "قرنيط",
    "أخي": "خويا",
    "أريد": "نحب",
    "آسف": "سمحني",
    "أسرع": "إزرب",
    "أسقون": "سمكبري",
    "أشفى": "مشفى",
    "مستشفى": "صبيطار",
    "أصبح": "ولى",
    "أمي": "ماما",
    "أمس": "البارح",
    "أنت": "انتي",
    "أنتم": "انتم",
    "أنشوفة": "نشوبا",
    "أوكي": "باهي",
    "حسناً": "باهي",
    "حسنا": "باهي",
    "أيضاً": "زادا",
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
    "الآن": "توا",
    "الأحمق": "بوجادي",
    "الأنف": "الخشم",
    "الباخرة": "البابور",
    "التو": "التو",
    "الجنان": "الجنان",
    "الحارة": "حومة",
    "الحارس": "العساس",
    "الحديقة": "الجردة",
    "الشغل": "الخدمة",
    "السفينة": "الفلوكة",
    "السمسم": "الجلجلان",
    "سمسم": "جلجلان",
    "الشقة": "البرطمان",
    "الشمر": "البسباس",
    "العطار": "الدكان",
    "العمل": "الخدمة",
    "الغذاء": "الفطور",
    "القط": "القطوس",
    "القطة": "القطوسة",
    "المال": "الفلوس",
    "المستشفى": "الصبيطار",
    "الناس": "العباد",
    "امتى": "وقتاش",
    "متى": "وقتاش",
    "امرأة": "مرا",
    "إنتهى": "وفا",
    "انتهت": "وفت",
    "انظر": "أغزر",
    "ايه": "شنوا",
    "باخرة": "بابور",
    "بالهنا": "بالشفا",
    "بتاع": "متاع",
    "بجد": "بالحق",
    "يبحث": "يفركس",
    "برتقال": "بوردڨان",
    "برقوق": "عوينة",
    "بزاف": "بَرْشَا",
    "بس": "أما",
    "بسكويت": "بشكوتو",
    "بطيخ": "دلاع",
    "بعدين": "بعد",
    "بكام": "بقداش",
    "بكره": "غدوة",
    "بلطجي": "باندي",
    "بنت": "طفلة",
    "بونات": "بونيطة",
    "بيت": "دار",
    "بيضة": "عظمة",
    "تستطيع": "تنجم",
    "تستعجل": "تزرب",
    "تسرع": "تزرب",
    "لا تستعجل": "ما تزربش",
    "لا تسرع": "ما تزربش",
    "تعال": "ايجا",
    "تقدر": "تنجم",
    "تنام": "ترقد",
    "تنزل": "تهبط",
    "تين": "كرموس",
    "تين شوكي": "هندي",
    "تلاتة": "ثلاثة",
    "جاء": "جا",
    "جعل": "خلّى",
    "جداً": "برشا",
    "جيد": "مليح",
    "جيدة": "مليحة",
    "الجيد": "المليح",
    "الجيدة": "المليحة",
    "جلس": "قعد",
    "جميل": "تحفون",
    "حار": "سخون",
    "حافلة": "كار",
    "حامل": "هازز",
    "حبّار": "حبار",
    "حرارة": "سخانة",
    "حزام": "سبتة",
    "حسناً": "باهي",
    "حمار": "بهيم",
    "خذ": "خوذ",
    "خروف": "علوش",
    "دائماً": "ديما",
    "داودة": "وراطة",
    "دكان": "حانوت",
    "دلوقتي": "توا",
    "دي": "هذي",
    "ديال": "متاع",
    "ذهب": "مشّى",
    "ذلك": "هذاك",
    "رجل": "راجل",
    "ريبيان": "كريڨات",
    "زعلان": "حزين",
    "ساخنة": "سخونة",
    "ساخن": "سخون",
    "ساذهب": "خنمشي",
    "سردين": "سردينة",
    "سرير": "فرش",
    "سكب": "بزع",
    "سكين": "موس",
    "سلطع": "صلطع",
    "سمك": "حوت",
    "سمكة": "حوتة",
    "سيء": "خايِب",
    "سيارة": "كرهبة",
    "شاي": "تاي",
    "شكراً": "يعيشك",
    "ماذا": "شنوا",
    "شيء آخر": "حاجة أخرى",
    "صحا": "فاق",
    "صحة": "صَحَة",
    "صنوبر": "بندق",
    "مرحباً": "عسلامة",
    "مرحبا": "عسلامة",
    "عشاء": "عشا",
    "عشان": "باش",
    "عمدًا": "بلعاني",
    "غداء": "فطور",
    "غداً": "غدوة",
    "غرفة": "بيت",
    "غضب": "اتغشش",
    "الغضب": "الغش",
    "فاكهة": "غلة",
    "فقط": "بَرْك",
    "يوجد": "فَمّة",
    "في العمل": "في الخدمة",
    "قرش": "كلب بحر",
    "قطة": "قطوسة",
    "قط": "قطوس",
    "قلم": "ستيلو",
    "قميص": "سورية",
    "كثير": "بَرْشَا",
    "كده": "هكا",
    "كذلك": "زادة",
    "كم": "قداش",
    "كما": "كيما",
    "كيفك": "لاباس",
    "لأن": "باش",
    "لا تستطيع": "ماتنجمش",
    "لا تقدر": "ماتنجمش",
    "لازال": "مازال",
    "لذيذ": "بنين",
    "لذيذة": "بنينة",
    "لسه": "مازال",
    "لماذا": "علاه",
    "ليس": "موش",
    "ليس معك": "شبيه العوينة موش لنا",
    "ليه": "علاش",
    "ما هذا": "شنوا هذا",
    "ما الذي": "شنوا",
    "ما الذي يحدث": "شنوا صاير",
    "ما تريد": "شتحب",
    "ماذا": "شتعمل",
    "ماذا تريد": "شتحب",
    "دكان": "حانوت",
    "متى": "وقتاش",
    "مثل": "كيما",
    "مثلما": "كيما",
    "محل": "مغازة",
    "مخاط": "خنانة",
    "مصباح": "أمبوبة",
    "مطبخ": "كوجينة",
    "مع السلامة": "بالسلامة",
    "ملعقة": "مغرفة",
    "مغلق": "مسكر",
    "مفتوح": "محلول",
    "مقهى": "قهوة",
    "مكان": "بلاصة",
    "مميز": "تحفون",
    "من شوية": "بكري",
    "منذ قليل": "بكري",
    "منزل": "دار",
    "مين": "شكون",
    "نائم": "راقد",
    "نافذة": "شباك",
    "نام": "رقد",
    "نحن": "احنا",
    "نذهب": "نمشيو",
    "نقدر": "نجم",
    "نمر": "نعدي",
    "ننزل": "نهبطو",
    "هاتف": "تليفون",
    "هذه": "هذي",
    "هلق": "توا",
    "هم": "هوما",
    "هنا": "هوني",
    "هناك": "غادي",
    "خذ": "هز",
    "أخذ": "هز",
    "ولد": "طفل",
    "يأتي": "يجي",
    "يالهوي": "يا شومي",
    "يدور": "يفركس",
    "يقدر": "ينجم",
    "يكون": "يولي",
    "سوف": "باش",
    "يزيل": "ينحي",
    "ينظر": "يُغزُر",
    "يوم": "نهار",
    "شيل": "نحي",
    "دي": "هذي",
    "فندم": "سيدي",
    "شحال": "شنوا",
    "شحال": "كيفها",
    "مرحبا": "عسلامة",
    "أهلا": "أهلا",
    "صباح الخير": "صباح الخير",
    "مساء الخير": "مساء الخير",
    "مع السلامة": "بسلامة",
    "إلى اللقاء": "نشوفوك",
    "شكرا": "يعطيك الصحة",
    "عفوا": "من غير مزية",
    "عذراً": "سامحني",
    "من فضلك": "بالله",
    "نعم": "إي",
    "حسنا": "باهي",
    "كيف حالك؟": "شنو حوالك؟",
    "أنا بخير": "لاباس",
    "ما اسمك؟": "شنوة اسمك؟",
    "تشرفت بمعرفتك": "نتشرفوا",
    "أنتَ": "إنتي",
    "أنتِ": "إنتي",
    "هو": "هوّا",
    "هي": "هيّا",
    "نحن": "أحنا",
    "أنتم": "إنتوما",
    "هم": "هوما",
    "أريد": "نحب",
    "أحب": "نحب",
    "أذهب": "نمشي",
    "اذهب": "امشي",
    "تعال": "ايجا",
    "أكل": "كلا",
    "شرب": "شرب",
    "رأى": "شاف",
    "قال": "قال",
    "سمع": "سمع",
    "فهم": "فهم",
    "عرف": "عرف",
    "عمل": "خدم",
    "لعب": "لعب",
    "جلس": "قعد",
    "وقف": "وقف",
    "جاء": "جا",
    "أعطى": "عطى",
    "أخذ": "خذى",
    "فتح": "حل",
    "أغلق": "سكر",
    "نام": "رقد",
    "استيقظ": "فاق",
    "قرأ": "قرا",
    "كتب": "كتب",
    "تكلم": "حكى",
    "سأل": "سأل",
    "أجاب": "جاوب",
    "الآن": "توا",
    "اليوم": "اليوم",
    "غدا": "غدوة",
    "أمس": "البارح",
    "صباح": "صباح",
    "مساء": "عشية",
    "ليل": "ليل",
    "ساعة": "ساعة",
    "دقيقة": "دقيقة",
    "ثانية": "ثانية",
    "أسبوع": "جمعة",
    "شهر": "شهر",
    "سنة": "عام",
    "أب": "بو",
    "أم": "أم",
    "أخ": "خو",
    "أخت": "أخت",
    "جد": "جد",
    "جدة": "جدة",
    "ابن": "ولد",
    "ابنة": "بنية",
    "عم": "عم",
    "عمة": "عمة",
    "خال": "خال",
    "خالة": "خالة",
    "زوج": "راجل",
    "زوجة": "مرا",
    "منزل": "دار",
    "باب": "باب",
    "نافذة": "شباك",
    "مطبخ": "كوجينة",
    "غرفة": "بيت",
    "سرير": "فراش",
    "كرسي": "كرسي",
    "طاولة": "طاولة",
    "مفتاح": "مفتاح",
    "مصباح": "ضو",
    "طعام": "ماكلة",
    "خبز": "خبز",
    "ماء": "ما",
    "حليب": "حليب",
    "قهوة": "قهوة",
    "شاي": "تاي",
    "سكر": "سكر",
    "ملح": "ملح",
    "لحم": "لحم",
    "دجاج": "دجاج",
    "سمك": "حوت",
    "بيض": "عظم",
    "زيت": "زيت",
    "زبدة": "زبدة",
    "جبن": "فرماج",
    "أرز": "روز",
    "حساء": "شربة",
    "خضروات": "خضرة",
    "فواكه": "غلة",
    "بطاطس": "بطاطا",
    "طماطم": "طماطم",
    "بصل": "بصلة",
    "جزر": "سفنارية",
    "فلفل": "فلفل",
    "كوسة": "قرعة",
    "بامية": "قناوية",
    "باذنجان": "بتنجان",
    "شمام": "بطيخ",
    "بسله": "جلبانة",
    "جنيبة": "حبق",
    "ملفوف": "كرنب",
    "سبانخ": "سبانخ",
    "بازلاء": "جلبانة",
    "فاصوليا": "لوبيا",
    "ثوم": "ثوم",
    "بقدونس": "معدنوس",
    "كزبرة": "كسبر",
    "شمر": "بسباس",
    "خرشوف": "قنارية",
    "شمندر": "باربا",
    "لفت": "لفت",
    "تفاح": "تفاح",
    "تفاحة": "تفاح",
    "موز": "بنان",
    "عنب": "عنب",
    "فراولة": "فريز",
    "فراولو": "فريز",
    "خوخ": "خوخ",
    "خوخة": "خوخ",
    "مشمش": "مشماش",
    "مشمشة": "مشماش",
    "رمان": "رمان",
    "بطاطس": "بطاطا",
    "فلف": "فلفلة",
    "فلفة": "فلفلة",
    "فلف حلو": "فلفلة حلوة",
    "فلف حار": "فلفلة حارة",
    "قرع": "قرعة",
    "سفنارية": "سفنارية",
    "بروكلي": "بروكلي",
    "كرفس": "كرفس",
    "فجل": "فجل",
    "شلغم": "شلغم",
    "بنجر": "باربا",
    "غنصرية": "قنارية",
    "قرنبيط": "قرنبيط",
    "شمرة": "بسباس",
    "يقطين": "يقطين",
    "بقلة": "بقلة",
    "كراث": "كراث",
    "هليون": "هليون",
    "سلق": "سلق",
    "كرنب": "كرنب",
    "جرجير": "جرجير",
    "فطر": "فقيع",
    "لوبياء": "لوبيا",
    "لوبياء خضراء": "لوبيا خضرة",
    "جلابية": "جلبانة",
    "فول": "فول",
    "فول مصري": "فول مصري",
    "حمص": "حمص",
    "عدس": "عدس",
    "ليم": "ليم",
    "أنجاص": "أنجاص",
    "تمر": "تمر",
    "دقلة": "دقلة",
    "لوز": "لوز",
    "دلاعة": "دلاع",
    "صبار": "هندي",
    "حمضية": "حمضية",
    "زبيلع": "زبيلع",
    "مادانية": "مادانية",
    "تنجير": "تنجير",
    "أناناس": "أناناس",
    "حب الملوك": "حب الملوك",
    "عينور": "عينور",
    "سفرجل": "سفرجل",
    "زنجبيل": "زنجبيل",
    "نعناع": "نعنع",
    "نعناع فلف": "نعناع فلفلة",
    "ريحان": "حبق",
    "إكليل الجبل": "إكليل الجبل",
    "شبت": "شبت",
    "مردقوش": "مردقوش",
    "مريمية": "شيح",
    "الخزامى": "الخزامى",
    "ياسمين": "ياسمين",
    "وردة": "وردة",
    "زعفران": "زعفران",
    "طرخون": "طرخون",
    "ورق الغار": "ورق الغار",
    "زيتون": "زيتون",
    "نخلة": "نخلة",
    "خروب": "خروب",
    "فستق": "فستق",
    "شجرة الزيتون": "شجرة الزيتون",
    "شجرة التين": "شجرة كرموس",
    "شجرة اللوز": "شجرة لوز",
    "شجرة الرمان": "شجرة رمان",
    "شجرة الليم": "شجرة ليم",
    "شجرة البرتقال": "شجرة بوردڨان",
    "قمح": "قمح",
    "شعير": "شعير",
    "ذرة": "ذرة",
    "ذور": "ذور",
    "رز": "روز",
    "دخن": "دخن",
    "فصة": "فصة",
    "علف": "علف",
    "جلبان": "جلبان",
    "بنطال": "سروال",
    "حذاء": "صباط",
    "قبعة": "طربوشة",
    "معطف": "كبوط",
    "فستان": "روبة",
    "جورب": "كلاسط",
    "حزام": "سنتورة",
    "سيارة": "كرهبة",
    "حافلة": "كار",
    "قطار": "تران",
    "دراجة": "بسكلات",
    "طائرة": "طيارة",
    "طريق": "ثنية",
    "شارع": "زنقة",
    "محطة": "ستاسيون",
    "كبير": "كبير",
    "صغير": "صغير",
    "جميل": "مزيان",
    "قبيح": "خايب",
    "طويل": "طويل",
    "قصير": "قصير",
    "بطيء": "رزين",
    "ساخن": "سخون",
    "بارد": "بارد",
    "جديد": "جديد",
    "قديم": "قديم",
    "قوي": "قوي",
    "ضعيف": "ضعيف",
    "سعيد": "فرحان",
    "حزين": "محروق",
    "غاضب": "متغشش",
    "خائف": "خايف",
    "متعب": "تاعب",
    "جائع": "جيعان",
    "عطشان": "عطشان",
    "مريض": "مريض",
    "عمل": "خدمة",
    "مدرسة": "مكتب",
    "جامعة": "جامعة",
    "معلم": "أستاذ",
    "طالب": "تلميذ",
    "كتاب": "كتاب",
    "قلم": "ستيلو",
    "ورقة": "ورقة",
    "درس": "درس",
    "نقود": "فلوس",
    "سوق": "سوق",
    "متجر": "حانوت",
    "ثمن": "سوم",
    "غالي": "غالي",
    "رخيص": "رخيص",
    "شراء": "شرا",
    "بيع": "بيع",
    "قليل": "شوية",
    "هنا": "لهنا",
    "هناك": "غادي",
    "لماذا": "علاش",
    "ماذا": "شنوة",
    "كَيْفَ": "كيفاش",
    "متى": "وقتاش",
    "أين": "وين",
    "أيضا": "زادة",
    "فقط": "برك",
    "ربما": "يمكن",
    "دائما": "ديما",
    "أبدا": "جملا",
    "الناس": "العباد",
    "رجل": "راجل",
    "امرأة": "مرا",
    "طفل": "صغير",
    "صديق": "صاحب",
    "لديك": "عندك",
    "لدي": "عندي",
    "زجاجة": "دبوزة",
    "تروح":"تمشي",
    "يروح":"يمشي",
    "ملعقتين":"مغرفتين",
    "علشان":"باش",
    "أخليها":"نخليها",
    "عايز":"تحب",
    "بدك":"تحب",
    "كمان":"زادا",
    "أغسطس":"أوت",
    "يناير":"جانفي",
    "يوليو":"جويلية",
    "يونيو":"جوان",
    "التي":"الي",
    "الذي":"الي",
    "تايارة":"طيارة",
    "ميدياطونس":"مايتاك",
    "ملاعق":"مغارف",
    # --- Enriched from tunis-ai/tunisian-msa-parallel-corpus (freq>=2, curated 2026-07) ---
    "المنزل":"الدار",
    "ابنتي":"بنتي",
    "الله":"ربي",
    "كيف":"كيفاش",
    "أفضل":"خير",
    "بسرعة":"فيسع",
    "أمام":"قدام",
    "قليلاً":"شوية",
    "نفسك":"روحك",
    "هكذا":"هكاكة",
    "يجدوا":"لقاوش",
    "أجل":"إيه",
    "الدراسة":"القراية",
    "الكثير":"برشا",
    "صديقي":"صاحبي",
    "لديّ":"عندي",
    "نفسي":"روحي",
    "ولا":"وما",
    "يرغب":"يحب",
    "أرجوك":"بربي",
    "أشخاص":"عباد",
    "أعود":"راجع",
    "أليس":"إيه",
    "إله":"إلاه",
    "ابتعدوا":"ابعدونا",
    "الأشخاص":"الناس",
    "الإعجابات":"الجامات",
    "التونسيين":"التوانسة",
    "الجميع":"الكل",
    "الجميلة":"الباهية",
    "الحي":"الحومة",
    "القادمة":"الجاية",
    "المتعلقة":"متاع",
    "الموسيقى":"الموزيفه",
    "بسبب":"بحكم",
    "بلده":"بلادو",
    "تلك":"هاذيك",
    "توقف":"يزي",
    "جميع":"الكل",
    "جميعاً":"الكل",
    "حنين":"حنة",
    "حياته":"حياتو",
    "ذهبت":"مشيت",
    "سنوات":"سنين",
    "سيدي":"سيد",
    "فرنسا":"فرانسا",
    "فيه":"فيها",
    "كان":"ولا",
    "لدينا":"عندنا",
    "متعلق":"متاع",
    "معاي":"معايا",
    "نامت":"رقدت",
    "وجدت":"لقيت",
    "يتحدث":"يحكي",
    "يجب":"يلزم",
    "يذهبون":"يمشيوا",
    "يسرق":"يخطف",
    "يعمل":"يخدم",
    "يعيشون":"عايشين",
    "يمكنك":"تنجم",
    "ليست":"موش",
    # Borderline (semantic shifts, acceptable)
    "آخر":"أخرى",
    "هدئ":"خفف",
    "حذاري":"وصي",
    "تبديل":"صرفان",
    "تسهيل":"يسهلله",
    "غالية":"غإلية",
    "متوفر":"عندي",
    "مثلك":"كيفك",
    "يمكن":"الواحد",
    # --- Phase 2: from tunis-ai/tunisian-msa-parallel-corpus-evaluated (positional alignment, freq>=2, curated 2026-07) ---
    "معي":"معايا",
    "اللي":"إلي",
    "يعني":"معناتها",
    "القادم":"الجاي",
    "جواز":"باسبوري",
    "قصة":"حكاية",
    "ومازال":"مزال",
    "لنذهب":"نمشي"
}


_PUNCT = '،؟؛.,!?;:—–()[]{}"\'/@#$%^&*+=<>~`|'
_PUNCT_PATTERN = re.compile(f'([\\s{re.escape(_PUNCT)}]+)')

# Buffer-based streaming: extracts everything up to the last word boundary
# (whitespace or punctuation) as "complete text", leaving trailing partial
# tokens in the buffer — prevents subword tokens like قط/تين from matching.
_BOUNDARY_RE = re.compile(
    r'^([\s\S]*[' + re.escape(_PUNCT) + r'\s])([\s\S]*)$'
)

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
    _bounds = f'[\\s{re.escape(_PUNCT)}]'
    for phrase, replacement in sorted(_MULTI_WORD_ENTRIES.items(), key=lambda x: -len(x[0])):
        text = re.sub(
            rf'(^|{_bounds}){re.escape(phrase)}(?=$|{_bounds})',
            r'\1' + replacement,
            text
        )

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


# Streaming batch optimization: instead of running the 550-entry
# dictionary / regex scan on every per-boundary emission, accumulate raw
# delta tokens into a buffer and transform them in a single pass once
# the buffer hits a size threshold. This cuts the per-token regex /
# lookup passes from O(tokens × dictionary) to O(batches × dictionary)
# — a 1000-token response with a 50-char batch transforms in ~20 calls
# instead of 200+ per-boundary transforms.
_STREAM_BATCH_CHARS = 50       # raw-char threshold for batch flush


class Filter:
    class Valves(BaseModel):
        enabled: bool = Field(default=True, description="Activer la transformation MSA vers Tunisien")
        transform_inlet: bool = Field(default=False, description="Transformer l'entrée utilisateur (inlet)")

    def __init__(self):
        self.valves = self.Valves()
        self.toggle = True
        # Per-chat streaming buffer. OpenWebUI caches Filter instances as
        # singletons (app.state.FUNCTIONS[function_id]), so a single string
        # buffer here would be shared across concurrent chats for the same
        # user, causing cross-chat stream contamination (one chat's tail
        # fragment prepended to another chat's output). Keying by chat_id
        # isolates each concurrent stream's accumulator. See AGENTS.md
        # "Cross-chat stream contamination" section for the full root-cause
        # analysis.
        self._stream_bufs: dict[str, str] = {}

    def _buf_key(self, __metadata__: Optional[dict]) -> str:
        """Resolve the per-stream buffer key from metadata. Falls back to
        a constant when chat_id is unavailable (e.g. legacy callers or
        tests that pass no metadata) so the filter still works in
        isolation."""
        if __metadata__ and __metadata__.get("chat_id"):
            return str(__metadata__["chat_id"])
        return "__default__"

    def _extract_content(self, message: dict) -> str:
        content = message.get("content", "")
        if isinstance(content, list):
            parts = []
            for part in content:
                if isinstance(part, dict) and part.get("type") == "text":
                    parts.append(part.get("text", ""))
                elif isinstance(part, str):
                    parts.append(part)
            return "\n".join(parts)
        return content

    def _set_content(self, message: dict, text: str) -> None:
        content = message.get("content", "")
        if isinstance(content, list):
            for part in content:
                if isinstance(part, dict) and part.get("type") == "text":
                    part["text"] = text
                    return
            content.append({"type": "text", "text": text})
        else:
            message["content"] = text

    def _transform_all_assistant_messages(self, body: dict) -> dict:
        messages = body.get("messages", [])
        if not messages:
            return body

        for msg in messages:
            if msg.get("role") != "assistant":
                continue
            content = self._extract_content(msg)
            if content:
                self._set_content(msg, replace_exact_words(content))
        return body

    def _transform_choices(self, body: dict) -> dict:
        choices = body.get("choices", [])
        if not choices:
            return body

        for choice in choices:
            msg = choice.get("message") or choice.get("delta") or {}
            content = self._extract_content(msg)
            if content:
                self._set_content(msg, replace_exact_words(content))
        return body

    async def inlet(self, body: dict, __user__: Optional[dict] = None,
                    __metadata__: Optional[dict] = None) -> dict:
        if not self.valves.enabled or not self.valves.transform_inlet:
            return body

        messages = body.get("messages", [])
        if not messages:
            return body

        for msg in messages:
            if msg.get("role") not in ("user",):
                continue
            content = self._extract_content(msg)
            if content:
                self._set_content(msg, replace_exact_words(content))

        return body

    async def stream(self, event: dict,
                     __user__: Optional[dict] = None,
                     __metadata__: Optional[dict] = None) -> dict:
        if not self.valves.enabled:
            return event

        key = self._buf_key(__metadata__)
        buf = self._stream_bufs.get(key, "")
        has_content = False

        content = event.get("content") or ""
        if content:
            # Batch the delta tokens: append to the raw buffer, then flush
            # the entire buffer through replace_exact_words in a single
            # regex / dictionary pass whenever it crosses the char
            # threshold. Otherwise defer the emit to the next call so the
            # next batch can join.
            has_content = True
            buf += content
            if len(buf) >= _STREAM_BATCH_CHARS:
                event["content"] = replace_exact_words(buf)
                buf = ""
            else:
                event["content"] = ""
            self._stream_bufs[key] = buf
            return event

        choices = event.get("choices", [])
        for choice in choices:
            delta = choice.get("delta") or choice.get("message") or {}
            c = delta.get("content") or ""
            if c:
                has_content = True
                buf += c
                if len(buf) >= _STREAM_BATCH_CHARS:
                    delta["content"] = replace_exact_words(buf)
                    buf = ""
                else:
                    delta["content"] = ""
                self._stream_bufs[key] = buf

        # Block boundary: this event carried no text content (function
        # call, reasoning transition, tool output, etc.). Drop any
        # sub-threshold tail so it does not leak into the next message
        # output block within the same chat turn. The outlet() hook
        # re-transforms the full body from the authoritative source, so
        # no text is lost in storage — only the streaming display is
        # slightly truncated at block boundaries.
        if not has_content:
            self._stream_bufs[key] = ""

        return event

    async def outlet(self, body: dict, __user__: Optional[dict] = None,
                     __metadata__: Optional[dict] = None) -> dict:
        # Reset streaming state for THIS chat only. The body itself
        # carries the full message text, so any leftover buffered deltas
        # from the per-event stream hook are discarded here — the body's
        # content is re-transformed below from the authoritative source.
        # NOTE: only drop this chat's buffer; other concurrent chats for
        # the same user may still be streaming and must not be touched.
        key = self._buf_key(__metadata__)
        self._stream_bufs.pop(key, None)
        if not self.valves.enabled:
            return body

        if "choices" in body and body["choices"]:
            return self._transform_choices(body)

        messages = body.get("messages", [])
        if messages:
            return self._transform_all_assistant_messages(body)

        text = body.get("content", "")
        if text:
            body["content"] = replace_exact_words(text)

        return body
