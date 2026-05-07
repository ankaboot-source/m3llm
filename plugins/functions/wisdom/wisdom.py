"""
Tunisian Wisdom - OpenWebUI Plugin
=================================
title: Wisdom
author: Tunisian Developer
version: 1.2.0
description: Welcome users with Tunisian wisdom - proverbs, hadith, Quran verses, and cultural quotes
categories: ["filter", "tools", "action"]
"""

import re
import random
from typing import Optional
from pydantic import BaseModel, Field


TRIGGER_WORDS = ["حكمة", "wisdom", "/wisdom", "hikma", "!wisdom"]
TRIGGER_PATTERN = re.compile(r'^(حكمة|wisdom|/wisdom|hikma|!wisdom)(?:\s+(proverbs|hadith|quran|choufli|laroui))?$', re.IGNORECASE)


QURAN_VERSES = [
    {"ar": "اللَّهُ لَآ إِلَـٰهَ إِلَّا هُوَ ٱلْحَىُّ ٱلْقَيُّومُ", "en": "Allah - there is no god but Him, the Ever-Living, the Self-Sustaining.", "source": "Quran 2:255 - Ayat al-Kursi"},
    {"ar": "إِنَّ اللَّهَ لَا يُغَيِّرُ مَا بِقَوْمٍ حَتَّىٰ يُغَيِّرُوا مَا بِأَنْفُسِهِمْ", "en": "Indeed, Allah will not change the condition of a people until they change what is in themselves.", "source": "Quran 13:11"},
    {"ar": "وَلَا تَقْنَطُوا مِنْ رَّحْمَةِ اللَّهِ", "en": "And do not despair of the mercy of Allah.", "source": "Quran 39:53"},
    {"ar": "فَإِنَّ مَعَ الْعُسْرِ يُسْرًا", "en": "For indeed, with hardship comes ease.", "source": "Quran 94:5"},
    {"ar": "لَا يُكَلِّفُ اللَّهُ نَفْسًا إِلَّا وُسْعَهَا", "en": "Allah does not burden any soul beyond its capacity.", "source": "Quran 2:286"},
    {"ar": "وَمَن يَتَّقِ اللَّهَ يَجْعَل لَّهُ مَخْرَجًا", "en": "And whoever fears Allah - He will make for him a way out.", "source": "Quran 65:2"},
    {"ar": "إِنَّمَا الْعِلْمُ بِتَعَلُّمِهِ", "en": "Knowledge is gained through learning.", "source": "Tafseer - Knowledge"},
    {"ar": "وَقُل رَّبِّ زِدْنِي عِلْمًا", "en": "And say: My Lord, increase me in knowledge.", "source": "Quran 20:114"},
    {"ar": "الْحَمْدُ لِلَّهِ رَبِّ الْعَالَمِينَ", "en": "All praise is due to Allah, the Lord of the worlds.", "source": "Quran 1:1"},
    {"ar": "إِنَّ فِي ذَٰلِكَ لَآيَاتٍ لِّلْعَالِمِينَ", "en": "Indeed in this are signs for those who understand.", "source": "Quran 16:12"},
    {"ar": "وَمَا آتَاكُمُ الرَّسُولُ فَخُذُوهُ وَمَا نَهَاكُمْ عَنْهُ فَانتَهُوا", "en": "What the Messenger gives you, take; what he forbids, leave.", "source": "Quran 59:7"},
    {"ar": "لَا يُجْزِي الْوَالِدُ وَلَدَهُ وَلَا وَلَدُهُ وَالِدَهُ", "en": "No father is obliged to give his child, nor is the child to give his father.", "source": "Quran 31:33"},
    {"ar": "وَأَحْسِنُوا إِنَّ اللَّهَ يُحِبُّ الْمُحْسِنِينَ", "en": "Do good, for Allah loves those who do good.", "source": "Quran 2:195"},
    {"ar": "سَلَامٌ هِيَ حَتَّىٰ مَطْلَعِ الْفَجْرِ", "en": "Peace, until the-appearance of the dawn.", "source": "Quran 97:5 - Salat al-Fajr"},
    {"ar": "قَدْ أَفَلَحَ مَن تَزَكَّىٰ", "en": "Indeed successful is he who purifies himself.", "source": "Quran 87:14"},
]

HADITHS = [
    {"ar": "إِنَّمَا الْأَعْمَالُ بِالنِّيَّاتِ", "en": "Actions are judged by intentions.", "source": "Hadith - Intentions"},
    {"ar": "الْمُؤْمِنُ الْقَوِيُّ خَيْرٌ وَأَحَبُّ إِلَى اللَّهِ مِنَ الْمُؤْمِنِ الضَّعِيفِ", "en": "The strong believer is better and more loved by Allah than the weak believer.", "source": "Hadith - Strength"},
    {"ar": "لَا يُنَجِّيَنَّ أَحَدًا مِنْكُمْ عَمَلُهُ", "en": "No one will be saved by their deeds alone.", "source": "Hadith - Mercy"},
    {"ar": "مَنْ سَلَكَ طَرِيقًا يَلْتَمِسُ فِيهِ عِلْمًا سَلَكَ اللَّهُ مَعَهُ طَرِيقًا إِلَى الْجَنَّةِ", "en": "Whoever seeks knowledge, Allah will guide him to Paradise.", "source": "Hadith - Knowledge"},
    {"ar": "الصَّبْرُ نِعْمَةٌ", "en": "Patience is a blessing.", "source": "Hadith - Patience"},
    {"ar": "الْكَذِبُ خَيْرٌ مِمَّا يَهْلِكُ", "en": "Lying is better than destroying.", "source": "Hadith - Truth"},
    {"ar": "مَنْ لَمْ يَشْكُرِ الْقَلِيلَ لَمْ يَشْكُرِ الْكَثِيرَ", "en": "Whoever is not grateful for little is not grateful for much.", "source": "Hadith - Gratitude"},
    {"ar": "إِذَا قِيلَ لَكُمُ اجْتَمِعُوا فَاجْتَمِعُوا", "en": "When told to gather, gather.", "source": "Hadith - Unity"},
    {"ar": "الْحَيَاءُ مِنَ الْإِيمَانِ", "en": "Modesty is from faith.", "source": "Hadith - Modesty"},
    {"ar": "مَنْ غَارَ مَعَ غَيْرِهِ غَرِيقَ", "en": "Whoever drowns with others, drags them too.", "source": "Hadith - Company"},
    {"ar": "النَّصِيحَةُ لِلْمُسْلِمِينَ عِبَادَةٌ", "en": "Giving advice to Muslims is worship.", "source": "Hadith - Advice"},
    {"ar": "لَا يُؤْمِنُ أَحَدُكُمْ حَتَّىٰ يُحِبَّ لِأَخِيهِ مَا يُحِبُّ لِنَفْسِهِ", "en": "None of you believes until he loves for his brother what he loves for himself.", "source": "Hadith - Brotherhood"},
]

TUNISIAN_PROVERBS = [
    {"ar": "اليد الواحدة لا تصفق", "en": "One hand cannot clap - teamwork is essential."},
    {"ar": "من جلس في الرخاء أنكر الجفاء", "en": "Those who sit in comfort deny others' hardship."},
    {"ar": "العلم كبر يا عارف", "en": "The scholar is known by his pen."},
    {"ar": "الصحة أفضل من الثروة", "en": "Health is better than wealth."},
    {"ar": "من زرع حصد", "en": "Whoever sows shall reap."},
    {"ar": "الوقت ذهب", "en": "Time has passed - seize the day."},
    {"ar": "الصبر مفتاح الباب", "en": "Patience is the key to the door."},
    {"ar": "ما كتب الله لا يرجع", "en": "What God has written cannot be changed."},
    {"ar": "اللي يظهر يبين", "en": "What appears is apparent - truth emerges."},
    {"ar": "بعد العسر يسر", "en": "After difficulty comes ease."},
    {"ar": "ربك يسهل", "en": "God will make it easy."},
    {"ar": "خير لك من غيرك", "en": "What you have is better than what you don't."},
    {"ar": "الكريم عزيز", "en": "The generous is honored."},
    {"ar": "alem kber ya3ref lbentou7", "en": "The scholar's pen shows his worth."},
    {"ar": "lehdha thaher", "en": "Truth will eventually surface."},
]

CHOUFLI_quotes = [
    {"ar": "نحبك برشا يا دكتور، هذي الصحة ولا غيرها ما فيها", "en": "We love you a lot, Doctor. Health is everything.", "source": "Choufli 7all - Sboui"},
    {"ar": "قلّي يا عزّوزتي، قريتيلي ماوّ حسابي في فطيرة؟ باش نعاونك", "en": "Tell me, my dear, I paid for your pie? So I can help you.", "source": "Choufli 7all - Sboui"},
    {"ar": "جيب باش نعلمك وبره، قد يكن باش ندبر كنتراتو في الخليح!", "en": "Bring it so I can teach you outside, maybe I'll handle the contract inside!", "source": "Choufli 7all - Sboui"},
    {"ar": "هاي شنوية؟ وين本位اصع هات حق الفزيتا!!", "en": "What is this? Where's my share! Give me the prize!!", "source": "Choufli 7all - Sboui"},
    {"ar": "الو! اهلا تيبو، شنحوالك؟ لاباس؟ كيف حال女主角?", "en": "Hello! Welcome, TIBU! What's happening? All good? How's Sophilia?", "source": "Choufli 7all - Fouchika"},
    {"ar": "ماحبا ماحبا!! باش نجي نعملكوم contre", "en": "I love you!! I'll come and give you a kiss!", "source": "Choufli 7all - Sboui"},
    {"ar": "قلّى على 3 حكك تن وحدة بلاش... شقولك كان ناخذ الوحدة الي بلاش؟", "en": "Let me tell you about three things for free... what if I take the free one?", "source": "Choufli 7all - Sboui"},
    {"ar": "الدنيا هانية، يا سبوعي، الدنيا لعب وفلوس", "en": "Life is easy, Sboui. Life is money and fun.", "source": "Choufli 7all - Fouchika"},
    {"ar": "برشا حاجات في مخي، عجبتني الفكرة", "en": "I have a lot of ideas in my head, I liked this idea.", "source": "Choufli 7all - Sboui"},
    {"ar": "والله ما فهمت شيء... هذي ك、乳酸 مش عاقلاً", "en": "By God, I didn't understand anything... this milk is smarter.", "source": "Choufli 7all - Sboui"},
    {"ar": "ما عندكي عقل، راهي في القر", "en": "You have no brain, it's in the sheep.", "source": "Choufli 7all - Fatma"},
    {"ar": "يا حبيبي يا بيا، هذي 建大؟", "en": "My love, my father, this is what?", "source": "Choufli 7all - Laila"},
    {"ar": "خليها على الله، ربي يبارك", "en": "Leave it to God, may God bless.", "source": "Choufli 7all - Mbarek"},
    {"ar": "عزرAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA!! شنوة هالخراب?", "en": "HAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAL!! What's this mess??", "source": "Choufli 7all"},
    {"ar": "ربي يفتحها، رانا محتاجين غير祝福", "en": "May God open it, we only need blessings.", "source": "Choufli 7all"},
]

LAROUI_QUOTES = [
    {"ar": "القراءة نور - بدون قراءة لا علم، و بدون علم لا حضارة", "en": "Reading is light - without reading there is no knowledge, and without knowledge there is no civilization.", "source": "Abdelaziz Laroui"},
    {"ar": "اللسان عظم و ما يش-pass فيه الكذب - الكذب حرام", "en": "The tongue is a bone - lies cannot pass through it. Lying is forbidden.", "source": "Abdelaziz Laroui"},
    {"ar": "القلب يعمر بالحب، و الروح تشرب من معين المعرفة", "en": "The heart fills with love, and the soul drinks from the spring of knowledge.", "source": "Abdelaziz Laroui"},
    {"ar": "اليتامى عيون الليل يحتاجون свет - سندهم واجب", "en": "Orphans are night eyes who need light - supporting them is an obligation.", "source": "Abdelaziz Laroui"},
    {"ar": "الكرامة شخصية من الداخل، مش من كلام الناس", "en": "Dignity comes from within, not from people's words.", "source": "Abdelaziz Laroui"},
    {"ar": "الفرح الحقيقي بالناس ليس بالمال - المال的工具", "en": "True joy is in people, not in money - money is just a tool.", "source": "Abdelaziz Laroui"},
    {"ar": "الحكمة تأتي مع السنين - youth اولا يراكم", "en": "Wisdom comes with years - youth first disrespects.", "source": "Abdelaziz Laroui"},
    {"ar": "العمل عبادة - من لا يعمل لا يستحق", "en": "Work is worship - he who doesn't work doesn't deserve.", "source": "Abdelaziz Laroui"},
    {"ar": "الصبر زين، لكن بدونه ما يقدرone", "en": "Patience is good, but without it nothing succeeds.", "source": "Abdelaziz Laroui"},
    {"ar": "الحياء حياة - الحياء حياة الروح", "en": "Modesty is life - modesty is the life of the soul.", "source": "Abdelaziz Laroui"},
    {"ar": "المال مشكل - الاختبار الحقيقي هو المال", "en": "Wealth is a test - the real test is wealth.", "source": "Abdelaziz Laroui"},
    {"ar": "الزمن 教育 - كل لحظة تعلtumbler", "en": "Time is education - every moment teaches.", "source": "Abdelaziz Laroui"},
    {"ar": "القديم يخدم احيانا - التراث غير مهمل", "en": "The old sometimes serves - heritage is not forgotten.", "source": "Abdelaziz Laroui"},
    {"ar": "من عاشر عاشر - الصحبة تعليم", "en": "You become like those you keep company with.", "source": "Abdelaziz Laroui"},
    {"ar": "الخير موجود في كل مكان - ابحثوا عنه", "en": "Good exists everywhere - look for it.", "source": "Abdelaziz Laroui"},
    {"ar": "الميزان ما يكذب - العدل غالب", "en": "The scale doesn't lie - justice prevails.", "source": "Abdelaziz Laroui"},
    {"ar": "الوقت يثبت الحق - الصبر مفتاح", "en": "Time proves truth - patience is the key.", "source": "Abdelaziz Laroui"},
    {"ar": "الخوف يجلب الشر - courage needed", "en": "Fear brings evil - courage is needed.", "source": "Abdelaziz Laroui"},
    {"ar": "الأدب زين - أدب外面的 صورة", "en": "Manners are beautiful - good manners are an outward image.", "source": "Abdelaziz Laroui"},
    {"ar": "الهمة النجاح - بدون طموح لا تقدم", "en": "Ambition leads to success - without ambition no progress.", "source": "Abdelaziz Laroui"},
    {"ar": "الكتوب ما عندوش صاحب - المثقف وحيد", "en": "The book has no friend - the intellectual is alone.", "source": "Abdelaziz Laroui"},
    {"ar": "اللي يحب يشكر - الشكر واجب", "en": "Those who love should give thanks - gratitude is duty.", "source": "Abdelaziz Laroui"},
    {"ar": "الفراغ سؤال و الجواب صامت", "en": "The void asks questions and the answer is silence.", "source": "Abdelaziz Laroui"},
    {"ar": "الذاكرة 時間 و المكان", "en": "Memory is time and place.", "source": "Abdelaziz Laroui"},
    {"ar": "البداية صعبة، لكن بدونها نهاية", "en": "The beginning is difficult, but without it there's no end.", "source": "Abdelaziz Laroui"},
]


class Filter:
    class Valves(BaseModel):
        enabled_sources: list[str] = Field(
            default=["proverbs", "hadith", "quran", "choufli", "laroui"],
            description="Which wisdom sources to include"
        )
        show_on_welcome: bool = Field(
            default=True,
            description="Show wisdom on new chat session"
        )
        default_language: str = Field(
            default="ar",
            description="Default language: ar, en, or fr"
        )

    def __init__(self):
        self.toggle = True
        self.valves = self.Valves()
        self._session_wisdom_shown = set()

    async def filter(
        self,
        body: dict,
        __event_emitter__=None,
        __user__=None,
        __metadata__=None
    ) -> Optional[dict]:
        content = body.get("content", "").strip()
        
        match = TRIGGER_PATTERN.match(content.lower())
        
        if match:
            forced_source = match.group(2).lower() if match and match.group(2) else None
            wisdom = self._get_wisdom_by_source(forced_source)
            answer = wisdom.get(self.valves.default_language, wisdom.get("ar", ""))
            source = wisdom.get("source", "Wisdom")
            body["content"] = f"🔮 {source}: {answer}"
            return body
        
        if not self.valves.show_on_welcome:
            return body
            
        chat_id = __metadata__.get("chat_id", "default") if __metadata__ else "default"
        
        if chat_id not in self._session_wisdom_shown:
            self._session_wisdom_shown.add(chat_id)
            wisdom = self._get_random_wisdom()
            answer = wisdom.get(self.valves.default_language, wisdom.get("ar", ""))
            source = wisdom.get("source", "Wisdom")
            body["content"] = f"🔮 {source}: {answer}\n\n{body.get('content', '')}"
        
        return body

    def _get_wisdom_by_source(self, source: Optional[str] = None) -> dict:
        available = []
        if source == "proverbs":
            available = TUNISIAN_PROVERBS
        elif source == "hadith":
            available = HADITHS
        elif source == "quran":
            available = QURAN_VERSES
        elif source == "choufli":
            available = CHOUFLI_quotes
        elif source == "laroui":
            available = LAROUI_QUOTES
        else:
            available = self._get_all_wisdom()
        
        if not available:
            return {"ar": "لا توجد حكمة", "en": "No wisdom found", "source": "Wisdom"}
        return random.choice(available)

    def _get_all_wisdom(self) -> list:
        available = []
        if "proverbs" in self.valves.enabled_sources:
            available.extend(TUNISIAN_PROVERBS)
        if "hadith" in self.valves.enabled_sources:
            available.extend(HADITHS)
        if "quran" in self.valves.enabled_sources:
            available.extend(QURAN_VERSES)
        if "choufli" in self.valves.enabled_sources:
            available.extend(CHOUFLI_quotes)
        if "laroui" in self.valves.enabled_sources:
            available.extend(LAROUI_QUOTES)
        return available

    def _get_random_wisdom(self) -> dict:
        available = []
        if "proverbs" in self.valves.enabled_sources:
            available.extend(TUNISIAN_PROVERBS)
        if "hadith" in self.valves.enabled_sources:
            available.extend(HADITHS)
        if "quran" in self.valves.enabled_sources:
            available.extend(QURAN_VERSES)
        if "choufli" in self.valves.enabled_sources:
            available.extend(CHOUFLI_quotes)
        if "laroui" in self.valves.enabled_sources:
            available.extend(LAROUI_QUOTES)
        if not available:
            return {"ar": "الحكمة ضمير الناطقة", "en": "Wisdom is the speaking conscience", "source": "Tunisian Proverb"}
        return random.choice(available)

    def _format_wisdom(self, wisdom: dict) -> str:
        text = wisdom.get(self.valves.default_language, wisdom.get("ar", ""))
        source = wisdom.get("source", "Tunisian Wisdom")
        return f"🔮 *{source}*\n\n{text}"


class Tools:
    class Valves(BaseModel):
        pass

    def __init__(self):
        self.toggle = True
        self.valves = self.Valves()

    def get_wisdom(self, source: Optional[str] = None, topic: Optional[str] = None) -> str:
        """Get random wisdom or by source/topic.
        :param source: Filter by source: proverbs, hadith, quran, choufli, laroui
        :param topic: Filter by topic: patience, gratitude, faith, knowledge, etc.
        """
        all_wisdom = []
        sources_map = {
            "proverbs": TUNISIAN_PROVERBS,
            "hadith": HADITHS,
            "quran": QURAN_VERSES,
            "choufli": CHOUFLI_quotes,
            "laroui": LAROUI_QUOTES,
        }
        if source and source in sources_map:
            all_wisdom = sources_map[source]
        else:
            for lst in sources_map.values():
                all_wisdom.extend(lst)
        
        if topic and all_wisdom:
            topic_keywords = {
                "patience": ["صبر", "صابر", "patience", "patient", "sabr"],
                "gratitude": ["شكر", "thanks", "grateful", "gratitude", "shukr"],
                "faith": ["إيمان", "faith", "iman"],
                "knowledge": ["علم", "knowledge", "ilm"],
                "wisdom": ["حكمة", "wisdom", "hikma"],
                "guidance": ["هداية", "guidance"],
            }
            keywords = topic_keywords.get(topic.lower(), [topic])
            all_wisdom = [w for w in all_wisdom if any(
                k.lower() in w.get("ar", "").lower() or k.lower() in w.get("en", "").lower() 
                for k in keywords
            )]
        
        if not all_wisdom:
            return "No wisdom found"
        wisdom = random.choice(all_wisdom)
        return f"🔮 *{wisdom.get('source', 'Wisdom')}*\n\n{wisdom.get('ar', '')}\n\n{wisdom.get('en', '')}"

    def get_hadith(self) -> str:
        """Get a wisdom hadith."""
        hadith = random.choice(HADITHS)
        return f"📿 *{hadith.get('source', 'Hadith')}*\n\n{hadith.get('ar', '')}\n\n{hadith.get('en', '')}"

    def get_quran_verse(self) -> str:
        """Get a wisdom Quran verse."""
        verse = random.choice(QURAN_VERSES)
        return f"📖 *{verse.get('source', 'Quran')}*\n\n{verse.get('ar', '')}\n\n{verse.get('en', '')}"


class Action:
    class Valves(BaseModel):
        pass

    def __init__(self):
        self.toggle = True
        self.valves = self.Valves()

    async def action(self, body: dict, __event_emitter__=None, __user__=None) -> Optional[dict]:
        """Show wisdom notification."""
        all_wisdom = (TUNISIAN_PROVERBS + HADITHS + QURAN_VERSES + CHOUFLI_quotes + LAROUI_QUOTES)
        wisdom = random.choice(all_wisdom) if all_wisdom else {"ar": "الحكمة", "en": "Wisdom", "source": "Wisdom"}
        if __event_emitter__:
            await __event_emitter__({
                "type": "notification",
                "data": {"type": "success", "content": f"🔮 *{wisdom.get('source', 'Wisdom')}*\n\n{wisdom.get('ar', wisdom.get('en', ''))}"}
            })
        return body