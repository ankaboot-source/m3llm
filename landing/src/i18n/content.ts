import type { Lang } from './ui';

export const content: Record<Lang, Record<string, string>> = {
  fr: {
    // Meta
    title: 'm3llm, votre assistant tunisien',
    // Hero
    motto: 'À votre service, exclusivement !',
    inputPlaceholder: 'Bienvenue, comment puis-je t\u2019aider ?',
    emailPlaceholder: 'Ton email pour recevoir le lien',
    sendLinkButton: 'Recevoir mon lien',
    backButton: 'Retour',
    linkSentSuccess: 'Lien envoyé ! Vérifie ton email.',
    linkSentError: 'Erreur. Réessaie ou utilise les boutons ci-dessous.',
    ctaPrimary: 'Créer un compte',
    ctaSecondary: 'Se connecter',
    // Quick nav menu
    navCapabilities: 'Compétences',
    navFaq: 'FAQ',
    navValues: 'Valeurs',
    otherQuestions: 'Autres questions ?',
    capabilitiesInputPlaceholder: 'Continue la conversation…',
    // Voice modal CTA
    voiceModalCta: 'Poursuis l\u2019échange avec m3llm',
    // Value props, global promise + illustrating concepts
    pillar1Title: 'Sans biais coloniaux',
    pillar1Desc: 'Pas d\u2019alignement à la politique étrangère américaine, pas de collaboration avec l\u2019industrie de l\u2019armement US, et aucun service Google, Microsoft ou OpenAI n\u2019est utilisé. m3llm est ancré dans les valeurs tunisiennes : hospitalité, islam malikite, amour du Maghreb et du monde arabe, anti-impérialisme. Vos valeurs restent les vôtres.',
    pillar2Title: 'Créé et hébergé en Tunisie',
    pillar2Desc: 'Conçu et opéré par des Tunisiens, sur des serveurs tunisiens. Vos conversations et vos données ne quittent pas la Tunisie. L\u2019agent n\u2019est soumis à aucune ingérence étrangère et aucune donnée n\u2019est exploitée par des tiers.',
    pillar3Title: 'De vrais outils et savoirs',
    pillar3Desc: 'Recherche scientifique, CV en PDF, nouvelles, jardinage, quizz, contes, échecs, prière, cuisine, démarches, transports, et plus. Tout est listé ci-dessous.',
    pillar4Title: 'Sécurité et respect',
    pillar4Desc: 'Un filtre efface vos données personnelles (CIN, numéro de téléphone, matricule social, CNSS/CNAM, n° de passeport, etc.) avant tout traitement. m3llm ne vend pas vos données, ne les partage pas, et est conçu pour ne pas vous rendre addict. Des réponses honnêtes, sans manipulation.',
    pillar5Title: 'Savoirs locaux, sans filtre étranger',
    pillar5Desc: 'm3llm donne la priorité aux savoirs enracinés dans la réalité tunisienne et maghrébine — dialecte, institutions, recettes, proverbes, cartographie, phytothérapie — sans les filtrer à travers des prismes politiques étrangers. Le savoir local n\u2019est pas une option, c\u2019est notre souveraineté épistémique garantie.',
    // Privacy & safety (new)
    privacyTitle: 'Respect de la vie privée',
    privacyDesc: 'Un filtre PII supprime vos données personnelles avant tout traitement. Un filtre anti-mots-toxiques protège les échanges.',
    safetyTitle: 'Honnête, sans manipulation',
    safetyDesc: 'm3llm est conçu pour ne pas vous rendre addict. Pas de techniques d\u2019engagement manipulatoires. Des réponses diplomatiques mais honnêtes.',
    // Voice (TTS + STT), pillar card (short) + detailed view
    voiceTitle: 'Une voix tunisienne',
    voiceDesc: 'm3llm parle et écoute avec la voix d\u2019Abdelaziz Laroui. Un Tunisien, son accent, sa chaleur.',
    voiceHeading: 'La voix de m3llm',
    voiceSubheading: 'La voix de Abdelaziz Laroui, son accent, sa chaleur.',
    voiceBody: 'm3llm parle et écoute. Sa voix est celle d\u2019Abdelaziz Laroui, un Tunisien, sa voix, son accent, sa chaleur. Une voix qui vous ressemble, qui vous accueille comme un voisin qui vous connaît. Quand vous dites « tfaddal », il entend. Quand il répond, c\u2019est avec les inflexions de chez nous. La proximité n\u2019est pas un argument marketing, c\u2019est un choix.',
    voiceCta: 'Écouter m3llm',
    voicePlayLabel: 'Écouter l\u2019extrait',
    voicePlayingLabel: 'En cours…',
    // Capabilities
    capabilitiesHeading: 'm3llm vous rend service, pour de vrai.',
    capabilitiesSubheading: 'm3llm vous rend service, pour de vrai. m3llm est doté de réels outils et savoirs ancrés dans la réalité et les valeurs tunisiennes pour résoudre vos problèmes efficacement sans halluciner, surtout ceux qui n\u2019intéressent aucune IA de multinationale.',
    // Prompt grid
    promptHeading: 'Essayez maintenant',
    cardHint: 'Inscrivez-vous pour essayer',
    // Cuisine showcase
    cuisineHeading: 'La cuisine tunisienne, à votre portée',
    cuisineSubheading: 'm3llm connaît les recettes authentiques et vous guide pas à pas.',
    cuisineCta: 'Essayer la cuisine',
    cuisineCaption1: 'Choisissez votre plat',
    cuisineCaption2: 'Suivez les étapes',
    cuisineCaption3: 'Préparez vos ingrédients',
    cuisineChatTitle: 'Conversation réelle : slata mechouia',
    cuisineChatUser1: 'Dis-moi comment faire une vraie slata mechouia.',
    cuisineChatM3llm1: 'Simple : fais griller 4 poivrons, 3 tomates et 1 oignon. Puis épluche-les et laisse-les bien s\u2019égoutter.',
    cuisineChatUser2: 'Qu\u2019est-ce que j\u2019ajoute dedans ?',
    cuisineChatM3llm2: 'Harissa, huile d\u2019olive, sel, coriandre fraîche et des câpres si tu aimes le piquant.',
    cuisineChatUser3: 'Tu peux m\u2019aider à doser pour 4 personnes ?',
    cuisineChatM3llm3: 'Pour 4 convives : double les légumes, 1 cuillère à soupe de harissa, 4 cuillères d\u2019huile d\u2019olive. Bon appétit !',
    // FAQ
    faqHeading: 'Questions fréquentes',
    // Footer
    footerTools: 'Outils',
    footerCompany: 'Société',
    footerFollow: 'Suivez-nous',
    footerAbout: 'À propos',
    footerFaq: 'FAQ',
    footerContact: 'Contact',
    footerTerms: 'Conditions',
    footerPrivacy: 'Confidentialité',
    footerCopyright: '© 2026 m3llm, un produit ankaboot.io',
    // Legal modal bodies
    termsBody: `m3llm est édité par ankaboot.io.

En utilisant m3llm, vous acceptez les présentes conditions.

m3llm est un assistant tunisien, conçu et opéré depuis la Tunisie. Les services sont destinés à un usage personnel et légal. Vous vous engagez à ne pas utiliser m3llm à des fins illégales ou nuisibles.

Pendant une période transitoire, m3llm peut recourir à des fournisseurs de modèles d'intelligence artificielle tiers, sélectionnés à la main parmi les options les plus sûres, dans le respect d'une politique stricte de non-utilisation des GAFAM (Google, Apple, Facebook/Meta, Amazon, Microsoft).

m3llm est fourni « tel quel », sans garantie d'exactitude absolue. ankaboot.io ne saurait être tenu responsable des conséquences liées à l'utilisation des réponses fournies.

Pour toute question : aslema@m3llm.cafe`,
    privacyBody: `m3llm est édité par ankaboot.io.

Vos données sont traitées conformément à la Loi organique n° 2004-63 du 27 juillet 2004 relative à la protection des données à caractère personnel, sous le contrôle de l'Instance Nationale de Protection des Données à Caractère Personnel (INPDP).

Ce que nous collectons : uniquement ce qui est nécessaire pour personnaliser votre expérience, votre nom, vos préférences, votre langue. Rien de plus.

Ce que nous ne faisons pas :
- Nous ne vendons pas vos données.
- Nous ne les partageons pas avec des tiers.
- Vos données sont hébergées en Tunisie et ne quittent pas le pays.

Pendant une période transitoire, les requêtes peuvent être traitées par des fournisseurs de modèles tiers, sélectionnés à la main parmi les options les plus sûres, dans le respect d'une politique stricte de non-utilisation des GAFAM (Google, Apple, Facebook/Meta, Amazon, Microsoft).

Vos droits : accès, rectification, suppression, opposition. Pour exercer ces droits : aslema@m3llm.cafe

En cas de litige, vous pouvez saisir l'INPDP (https://www.inpdp.tn).`,
    // Language picker
    langSwitchTo: 'عربي تونسي',
    langCurrent: 'français',
  },
  ar: {
    // Meta
    title: 'm3llm, مساعدك التونسي',
    // Hero
    motto: 'في خدمتك، فقط!',
    inputPlaceholder: 'مرحبا، كيفاش نجم نعاونك؟',
    emailPlaceholder: 'بريدك الإلكتروني لاستلام الرابط',
    sendLinkButton: 'استلم رابطي',
    backButton: 'رجوع',
    linkSentSuccess: 'تم إرسال الرابط! تحقق من بريدك الإلكتروني.',
    linkSentError: 'خطأ. أعد المحاولة أو استخدم الأزرار أدناه.',
    ctaPrimary: 'إشترك الآن',
    ctaSecondary: 'تسجيل الدخول',
    // Quick nav menu
    navCapabilities: 'مهارات',
    navFaq: 'الأسئلة الشائعة',
    navValues: 'قيم',
    otherQuestions: 'أسئلة أخرى؟',
    capabilitiesInputPlaceholder: 'أكمل المحادثة…',
    // Voice modal CTA
    voiceModalCta: 'واصل الحوار مع m3llm',
    // Value props, global promise + illustrating concepts
    pillar1Title: 'بلا انحياز استعماري',
    pillar1Desc: 'ما عندناش تأثير بالسياسة الخارجية الأمريكية، ما عندناش تعاون مع صناعة السلاح الأمريكية، و ما نستعملش خدمات Google ولا Microsoft ولا OpenAI. m3llm متجذّر في القيم التونسية: الضيافة، المذهب المالكي، حب المغرب و العالم العربي، مناهضة الاستعمار. قيمك تبقى قيمك.',
    pillar2Title: 'يصنعو و يخدم في تونس',
    pillar2Desc: 'يصنعو تونسيين و يخدم في تونس على سيرفرات تونسية. محادثاتك و معلوماتك ما تخرجش من تونس. الوكيل ما يخضعش لتدخلات أجنبية و ما يتسربلاش معلوماتك لأطراف أجنبية.',
    pillar3Title: 'أدوات و معرفة حقيقية',
    pillar3Desc: 'بحث علمي، CV في PDF، أخبار، فلاحة، كويز، حكايات، شطرنج، صلاة، طبخ، معاملات، نقل، و أكثر. كلشي مذكور تحت.',
    pillar4Title: 'أمان و احترام',
    pillar4Desc: 'فلتر يمحي معلوماتك الشخصية (بطاقة تعريف، رقم تيليفون، رقم اجتماعي، CNSS/CNAM، رقم جواز السفر، إلخ) قبل أي معالجة. m3llm ما يبيعش معلوماتك، ما يقاسمهاش، و مصمّم باش ما يولّعش فيك الإدمان. جوايب صريحة، بلا مكيافة.',
    pillar5Title: 'معارف محلية، بلا فلتر أجنبي',
    pillar5Desc: 'm3llm يعطي الأولوية للمعارف المتجذرة في الواقع التونسي و المغاربي — عامية، مؤسسات، وصفات، أمثال، خرائط، علاج بالأعشاب — بلا ما يمرّوها عبر فلاتر سياسية أجنبية. المعرفة المحلية ماشي خيار, هي سيادتنا المعرفية مضمونة.',
    // Privacy & safety (new)
    privacyTitle: 'احترام الخصوصية',
    privacyDesc: 'فلتر PII يمسح معلوماتك الشخصية قبل أي معالجة. فلتر ضد الكلمات السيئة يحمي المحادثات.',
    safetyTitle: 'صريح، بلا مكيافة',
    safetyDesc: 'm3llm مصمّم باش ما يولّعش فيك الإدمان. ما عندناش تقنيات مكيافة. جوايب صريحة، ماشي جوايب تعجبك برك.',
    // Voice (TTS + STT), pillar card (short) + detailed view
    voiceTitle: 'صوت تونسي',
    voiceDesc: 'm3llm يهضر و يسمع بصوت عبد العزيز العروي. تونسي، نبرتو، دفؤو.',
    voiceHeading: 'صوت m3llm',
    voiceSubheading: 'صوت عبد العزيز العروي، نبرتو، دفؤو.',
    voiceBody: 'm3llm يهضر و يسمع. صوتو هو صوت عبد العزيز العروي, تونسي، صوتو، نبرتو، دفؤو. صوت يشبهك، يستقبلك كيما جار يعرفك. وقت تقول « تفضّل »، يسمع. وقت يجاوب، بنبرات بلادنا. القرب ماشي حجة تسويق, هو اختيار.',
    voiceCta: 'اسمع m3llm',
    voicePlayLabel: 'اسمع المقتطف',
    voicePlayingLabel: 'يجري…',
    // Capabilities
    capabilitiesHeading: 'm3llm يخدمك، للحقيقة.',
    capabilitiesSubheading: 'm3llm يخدمك، للحقيقة. m3llm عندو أدوات و معرفة حقيقية متجذرة في الواقع و القيم التونسية باش يحلّ مشاكلك بفاعلية بلا ما يهلوس، خصوصا المشاكل اللي ما تهمّش حتى ذكاء اصطناعي تاع شركة متعددة الجنسيات.',
    // Prompt grid
    promptHeading: 'جرّب الآن',
    cardHint: 'إشترك باش تجرب',
    // Cuisine showcase
    cuisineHeading: 'المطبخ التونسي، بين يديك',
    cuisineSubheading: 'm3llm يعرف الوصفات الأصيلة و يقودك خطوة بخطوة.',
    cuisineCta: 'جرّب الطبخ',
    cuisineCaption1: 'اختر أكلك',
    cuisineCaption2: 'تبع الخطوات',
    cuisineCaption3: 'جهّز مقاديرك',
    cuisineChatTitle: 'محادثة حقيقية: سلطة مشوية',
    cuisineChatUser1: 'قلّي كيفاش نعمل سلطة مشوية حقيقية.',
    cuisineChatM3llm1: 'ساهلة: حمّر 4 فلفلات، 3 طماطم و بصلة. من بعد قشرهم و صفّيهم مليح.',
    cuisineChatUser2: 'وش نحط فيها؟',
    cuisineChatM3llm2: 'هريسة، زيت زيتون، ملح، كسبر خضرا و شوية زيتون و شنكليش إذا تحب.',
    cuisineChatUser3: 'تنجم تعاونني نكيّف المقادير لأربعة أشخاص؟',
    cuisineChatM3llm3: 'لأربعة ضيوف: ضاعف الخضر، ملعقة كبيرة هريسة، أربع ملاعق زيت زيتون. بالصحة!',
    // FAQ
    faqHeading: 'أسئلة شائعة',
    // Footer
    footerTools: 'أدوات',
    footerCompany: 'الشركة',
    footerFollow: 'تابعونا',
    footerAbout: 'معلومات عنا',
    footerFaq: 'الأسئلة الشائعة',
    footerContact: 'إتصل بنا',
    footerTerms: 'شروط الاستعمال',
    footerPrivacy: 'سياسة الخصوصية',
    footerCopyright: '© 2026 m3llm, منتج ankaboot.io',
    // Legal modal bodies
    termsBody: `m3llm منتج ankaboot.io.

وقت تستعمل m3llm، توافق على الشروط هاذي.

m3llm هو مساعد تونسي، مصنوع و مخدّم في تونس. الخدمات مخصّصة لاستعمال شخصي و قانوني. تلتزم ما تستعملش m3llm لغايات غير قانونية أو ضارّة.

في فترة انتقالية، m3llm ينجم يستعمل مزوّدين خارجيين لنماذج الذكاء الاصطناعي، مختارين يدويّا من بين أنجح الخيارات، مع سياسة صارمة بعدم استعمال GAFAM (Google، Apple، Facebook/Meta، Amazon، Microsoft).

m3llm يتعطى «كيما هو»، بلا ضمان دقّة مطلقة. ankaboot.io ما يتسمّش مسؤول على النتائج المتعلّقة باستعمال الجوايب.

أي سؤال: aslema@m3llm.cafe`,
    privacyBody: `m3llm منتج ankaboot.io.

معلوماتك تتعامل وفق القانون العضوي رقم 2004-63 المؤرخ في 27 جويلية 2004 المتعلق بحماية المعطيات ذات الطابع الشخصي، تحت إشراف الهيئة الوطنية لحماية المعطيات ذات الطابع الشخصي (INPDP).

وش نجمّعو: برك اللي لازم باش نكيّفو تجربتك, إسمك، تفضيلاتك، لغتك. ما نزيدوش.

وش ما نعملوش:
- ما نبيعوش معلوماتك.
- ما نقاسموهاش مع أحد.
- معلوماتك مخدّمة في تونس و ما تخرجش من البلاد.

في فترة انتقالية، الطلبات ينجم يتكلّف بيها مزوّدين خارجيين لنماذج الذكاء الاصطناعي، مختارين يدويّا من بين أنجح الخيارات، مع سياسة صارمة بعدم استعمال GAFAM (Google، Apple، Facebook/Meta، Amazon، Microsoft).

حقوقك: الوصول، التصحيح، الحذف، المعارضة. باش تمارسهم: aslema@m3llm.cafe

في حالة نزاع، تنجم تتّصل بـ INPDP (https://www.inpdp.tn).`,
    // Language picker
    langSwitchTo: 'français',
    langCurrent: 'عربي تونسي',
  },
};

// Promise groups, ordered by value for Tunisian audience (highest first)
export const promises: {
  id: string;
  icon: string;
  titleFr: string;
  titleAr: string;
  groups: string[];
}[] = [
  { id: 'family', icon: '📚', titleFr: 'Famille & éducation',     titleAr: 'العائلة و التعليم',  groups: ['education'] },
  { id: 'career', icon: '💼', titleFr: 'Carrière & productivité', titleAr: 'المهنة و الإنتاجية', groups: ['career'] },
  { id: 'life',   icon: '🏠', titleFr: 'Vie perso & quotidien',   titleAr: 'حياتي و يومي',       groups: ['daily', 'culture'] },
];

// Capabilities, ordered by value for Tunisian audience (highest first)
// Titles are PROMISES not categories. No "Gratuit"/"En arabe tunisien" tags.
// "flashcards" → "Quizz". Added: Aide aux devoirs, Contes enfant, Santé, Cuisine.
export const capabilities: {
  emoji: string;
  promise: string;
  titleFr: string;
  titleAr: string;
  hookFr: string;
  hookAr: string;
  storyFr: string;
  storyAr: string;
  usecasesFr: string[];
  usecasesAr: string[];
  valueFr: string;
  valueAr: string;
  ctaFr: string;
  ctaAr: string;
  chatFr: { role: 'user' | 'm3llm'; text: string }[];
  chatAr: { role: 'user' | 'm3llm'; text: string }[];
  photo?: string;
}[] = [
  // === Education & Famille (highest value) ===
  {
    emoji: '📚',
    promise: 'education',
    titleFr: 'Réussir mes devoirs et examens',
    titleAr: 'انجح في واجباتي و امتحاناتي',
    hookFr: 'Devoirs, révisions, examens tunisiens : m3llm connaît votre programme.',
    hookAr: 'واجبات، مراجعة، امتحانات تونسية: m3llm يعرف برنامجك.',
    storyFr: 'Aide aux devoirs pour tous les niveaux tunisiens : primaire, collège, secondaire, bac. m3llm connaît les programmes officiels, les matières, les examens nationaux. Il explique, corrige, et crée des quizz pour réviser. L\u2019agent est aligné sur le programme national du ministère tunisien de l\u2019Éducation.',
    storyAr: 'مساعدة في الواجبات لكل المستويات التونسية: ابتدائي، إعدادي، ثانوي، باك. m3llm يعرف البرامج الرسمية، المواد، الامتحانات الوطنية. يشرح، يصحح، و يصنع كويزات للمراجعة. الوكيل موافق للبرنامج الرسمي لوزارة التربية التونسية.',
    usecasesFr: ['Devoirs de maths, physique, SVT, arabe, français', 'Révisions bac avec quizz interactifs', 'Explication d\u2019un cours mal compris'],
    usecasesAr: ['واجبات رياضيات، فيزياء، علوم، عربي، فرنسي', 'مراجعة باك بكويزات تفاعلية', 'شرح درس ما فهمتوش'],
    valueFr: 'Votre enfant réussit, sans cours particuliers coûteux.',
    valueAr: 'ولدك ينجح، بلا دروس خصوصية غالية.',
    ctaFr: 'Réussir avec m3llm',
    ctaAr: 'انجح مع m3llm',
    chatFr: [
      { role: 'user', text: 'J\'ai un exo de maths 4ème : factoriser 9x² - 12x + 4. Je bloque.' },
      { role: 'm3llm', text: 'Identité remarquable : (3x - 2)². Tu vois a² - 2ab + b² avec a=3x, b=2 ?' },
      { role: 'user', text: 'Oui ! Et 4x² - 25 ?' },
      { role: 'm3llm', text: 'a² - b² → (2x - 5)(2x + 5). Veux-tu un quizz interactif pour réviser ?' },
    ],
    chatAr: [
      { role: 'user', text: 'عندي واجب رياضيات 4ème: بسّط 9x² - 12x + 4. ما فهمتوش.' },
      { role: 'm3llm', text: 'متطابقة مشهورة: (3x - 2)². تشوف a² - 2ab + b² مع a=3x و b=2؟' },
      { role: 'user', text: 'إيه! و 4x² - 25؟' },
      { role: 'm3llm', text: 'a² - b² → (2x - 5)(2x + 5). تبغي كويز تفاعلي للمراجعة؟' },
    ],
  },
  {
    emoji: '🌙',
    promise: 'education',
    titleFr: 'Raconter des histoires à mes enfants',
    titleAr: 'احكي قصص لولادي',
    hookFr: 'Des contes tunisiens et maghrébins, adaptés à l\u2019âge, pour le coucher.',
    hookAr: 'حكايات تونسية و مغاربية، على قدر السن، وقت النوم.',
    storyFr: 'm3llm raconte des contes tunisiens, maghrébins et universels, adaptés à l\u2019âge de votre enfant. Des histoires avec des valeurs, des héros locaux, de la sagesse populaire. Sources : les histoires de Joha, les proverbes populaires tunisiens, et les histoires de Abdelaziz Laroui. Le plaisir du raconteur, dans votre dialecte.',
    storyAr: 'm3llm يحكي قصص تونسية، مغاربية و عالمية، على قدر سن ولدك. حكايات بقيم، بأبطال محليين، بحكمة شعبية. مصادرها: حكايات جحا، الأمثال الشعبية التونسية، و حكايات عبد العزيز العروي. متعة الحكاية، بدارجتك.',
    usecasesFr: ['Conte du soir adapté à l\u2019âge', 'Histoire avec une morale spécifique', 'Reprise d\u2019un conte classique tunisien'],
    usecasesAr: ['قصة المساء على قدر السن', 'حكاية بحكمة معينة', 'إعادة حكاية تونسية كلاسيكية'],
    valueFr: 'Le rituel du coucher, avec notre culture.',
    valueAr: 'طقس النوم، بثقافتنا.',
    ctaFr: 'Offrir un conte ce soir',
    ctaAr: 'احكيلي قصة الليلة',
    chatFr: [
      { role: 'user', text: 'Prénom : Yassine. Âge : 5 ans. Lieu : Djerba. Un pêcheur qui sauve une tortue.' },
      { role: 'm3llm', text: '« Yassine le pêcheur de Djerba se réveilla avant l\'aube. La mer était calme comme un miroir... » Voici le dessin du lever du soleil :', image: '/yassine-pecheur-djerba.svg', imageAlt: 'Yassine sur sa barque au lever du soleil près de Djerba, une tortue nage à côté' },
      { role: 'user', text: 'Magnifique ! Continue l\'histoire.' },
      { role: 'm3llm', text: '« Yassine détangle la tortue du filet, la remet à l\'eau. Elle se retourne et lui fait un signe de tête. Moralité : qui sauve une vie, gagne un ami pour toujours. » Bonne nuit Yassine.' },
    ],
    chatAr: [
      { role: 'user', text: 'الاسم: ياسين. العمر: 5 سنين. المكان: جربة. صياد ينقذ سلحفاة.' },
      { role: 'm3llm', text: '« ياسين الصياد من جربة فاق قبل الفجر. البحر كان هادي كي المراية... » هاو رسمة شروق الشمس:', image: '/yassine-pecheur-djerba.svg', imageAlt: 'ياسين في قاربه وقت شروق الشمس قرب جربة، سلحفاة تعوم جنبو' },
      { role: 'user', text: 'باهي! كمّل الحكاية.' },
      { role: 'm3llm', text: '« ياسين حلّ السلحفاة من الشبكة و حطّها في الماء. السلحفاة رجعت و حرّت راسها كيما تسلّم. الحكمة: اللي ينقذ روح، يربح صاحب للأبد. » تصبح على خير يا ياسين.' },
    ],
  },
  {
    emoji: '🎓',
    promise: 'education',
    titleFr: 'Apprendre à mon rythme et retenir',
    titleAr: 'تعلّم على وترك و احفظ',
    hookFr: 'Quizz interactifs, évaluation, mémoire de vos progrès.',
    hookAr: 'كويزات تفاعلية، تقييم، ذاكرة لتطورك.',
    storyFr: 'Un véritable coach qui vous apprend progressivement tout ce que vous voulez, selon la méthode progressive d\u2019Ibn Al-Khaldoun, avec évaluation et mémoire de vos progrès. m3llm crée des sessions de quizz interactifs, teste vos connaissances et adapte la difficulté à votre niveau. L\u2019agent reste aligné sur le programme officiel du ministère tunisien de l\u2019Éducation.',
    storyAr: 'كوتش حقيقي يعلمك بالتدريج كل اللي تحب، على طريقة ابن خلدون التدريجية، مع تقييم و ذاكرة لتطورك. m3llm يصنع جلسات كويزات تفاعلية، يختبر معلوماتك و يكيف الصعوبة على مستواك. الوكيل يبقى موافق للبرنامج الرسمي لوزارة التربية التونسية.',
    usecasesFr: ['Révisions pour examens tunisiens', 'Apprentissage d\u2019une nouvelle compétence', 'Suivi de progression par thème'],
    usecasesAr: ['مراجعة للامتحانات التونسية', 'تعلم مهارة جديدة', 'متابعة التطور حسب الموضوع'],
    valueFr: 'Apprenez à votre rythme, retenez pour de bon.',
    valueAr: 'تعلّم على وترك، احفظ للباقي.',
    ctaFr: 'Tester mes connaissances',
    ctaAr: 'جرّب معلوماتي',
    chatFr: [
      { role: 'user', text: 'Je révise le bac sciences. Teste-moi sur les suites arithmétiques.' },
      { role: 'm3llm', text: 'Si uₙ₊₁ = uₙ + 5 et u₀ = 3, combien vaut u₁₀ ?' },
      { role: 'user', text: 'u₁₀ = 3 + 10 × 5 = 53 ?' },
      { role: 'm3llm', text: 'Exact ! Somme S = u₀ + ... + u₁₀ ?' },
      { role: 'user', text: '11 × (3 + 53) / 2 = 308.' },
      { role: 'm3llm', text: 'Parfait. Je lance une session flashcards sur les suites géométriques ?' },
    ],
    chatAr: [
      { role: 'user', text: 'نراجع للباك علوم. سقسيني على المتتاليات الحسابية.' },
      { role: 'm3llm', text: 'إذا uₙ₊₁ = uₙ + 5 و u₀ = 3، قداش u₁₀؟' },
      { role: 'user', text: 'u₁₀ = 3 + 10 × 5 = 53؟' },
      { role: 'm3llm', text: 'صحيح! المجموع S = u₀ + ... + u₁₀؟' },
      { role: 'user', text: '11 × (3 + 53) / 2 = 308.' },
      { role: 'm3llm', text: 'بارفاي. نطلق جلسة فلاش كارد على المتتاليات الهندسية؟' },
    ],
  },
  // === Carrière ===
  {
    emoji: '💼',
    promise: 'career',
    titleFr: 'Décrocher le job de mes rêves',
    titleAr: 'هبط خدمة أحلامي',
    hookFr: 'CV PDF + lettre DOCX + offres tunisiennes + simulation d\u2019entretien.',
    hookAr: 'CV PDF + خطاب DOCX + عروض تونسية + محاكاة مقابلة.',
    storyFr: 'Générez un CV professionnel en PDF et une lettre de motivation en DOCX, prêts à envoyer. m3llm cherche aussi les offres d\u2019emploi sur les sites tunisiens et vous aide à préparer les entretiens.',
    storyAr: 'أنتج CV احترافي في PDF و خطاب ترشّح في DOCX، جاهزين للإرسال. m3llm يقلّب أيضا عروض الشغل في المواقع التونسية و يعاونك تحضّر للمقابلات.',
    usecasesFr: ['CV en PDF + lettre en DOCX', 'Recherche d\u2019offres sur sites tunisiens', 'Simulation d\u2019entretien d\u2019embauche'],
    usecasesAr: ['CV في PDF + خطاب في DOCX', 'بحث على عروض في مواقع تونسية', 'محاكاة مقابلة شغل'],
    valueFr: 'Votre candidature se démarque, sans payer un coach.',
    valueAr: 'ترشّحك يبان، بلا ما تخلص كوتش.',
    ctaFr: 'Décrocher mon job',
    ctaAr: 'هبط خدمتي',
    chatFr: [
      { role: 'user', text: 'Je suis diplômé en logistique, 1 stage à Sfax. Trouve-moi un emploi.' },
      { role: 'm3llm', text: '3 propositions : A) Coordinateur logistique, agroalimentaire à Sousse — ton profil exact. B) Supply chain, e-commerce à Tunis. C) Exploitation portuaire à Radès.' },
      { role: 'user', text: 'La A me plaît. Prépare le CV et la lettre ?' },
      { role: 'm3llm', text: 'CV en PDF + lettre en DOCX, prêts à envoyer. Le CV met en avant ton stage sfaxien. Tu veux une simulation d\'entretien ?' },
    ],
    chatAr: [
      { role: 'user', text: 'متخرّج في اللوجستيك، ستاج في صفاقس. لقّيلي خدمة.' },
      { role: 'm3llm', text: '3 عروض: A) منسّق لوجستيك، أغذية بسوسة — بروفايلك بالضبط. B) ساپلاي تشين، إي-كومرس بتونس. C) استغلال مينائي برادس.' },
      { role: 'user', text: 'الـ A تعجبني. جهّز الـ CV و الخطاب؟' },
      { role: 'm3llm', text: 'CV في PDF + خطاب في DOCX، جاهزين. الـ CV يبرز ستاجك الصفاقسي. تبغي محاكاة مقابلة؟' },
    ],
  },
  {
    emoji: '🔬',
    promise: 'career',
    titleFr: 'Accéder au savoir mondial pour ma thèse',
    titleAr: 'ولّج للمعرفة العالمية لرسالتي',
    hookFr: 'Toute la science mondiale, sans paywall, sans restriction.',
    hookAr: 'كل العلم العالمي، بلا paywall، بلا قيود.',
    storyFr: 'Accédez à toute la recherche mondiale : articles, PDF, résumés. m3llm contourne les paywalls et vous donne accès au savoir scientifique sans restriction. La connaissance appartient à tous.',
    storyAr: 'ولّج لكل البحث العالمي: مقالات، PDF، ملخصات. m3llm يتخطّى الـ paywalls و يعطيك الولوج للمعرفة العلمية بلا قيود. المعرفة ملك للجميع.',
    usecasesFr: ['Recherche bibliographique pour thèse/mémoire', 'Veille scientifique sur un domaine', 'Téléchargement de PDF sans paywall'],
    usecasesAr: ['بحث ببليوغرافي للرسائل و المذكرات', 'متابعة علمية في مجال', 'تحميل PDF بلا paywall'],
    valueFr: 'Toute la science, gratuitement, en tunisien.',
    valueAr: 'كل العلم، مجانا، بالتونسي.',
    ctaFr: 'Explorer le savoir',
    ctaAr: 'اكتشف المعرفة',
    chatFr: [
      { role: 'user', text: 'Je prépare ma thèse sur le dessalement d\'eau de mer en Tunisie. Articles récents ?' },
      { role: 'm3llm', text: '8 articles via OpenAlex + arXiv, PDF téléchargeables. Le plus cité : « Energy efficiency of RO desalination under Tunisian climate », 142 citations.' },
      { role: 'user', text: 'Tu peux me résumer ce dernier ?' },
      { role: 'm3llm', text: 'Contexte, méthode (RO sous climat tunisien), résultats (rendement 23% supérieur), limites. Intégrable directement dans ta revue de littérature.' },
    ],
    chatAr: [
      { role: 'user', text: 'نحضّر رسالتي على تحلية مياه البحر في تونس. مقالات حديثة؟' },
      { role: 'm3llm', text: '8 مقالات عبر OpenAlex + arXiv، PDF قابلة للتحميل. الأكثر استشهاد: « Energy efficiency of RO desalination under Tunisian climate »، 142 استشهاد.' },
      { role: 'user', text: 'تنجم تلخّصلي هالآخر؟' },
      { role: 'm3llm', text: 'السياق، الطريقة (RO تحت المناخ التونسي)، النتائج (أداء 23% أحسن)، الحدود. تقدر تدمجو في مراجعة الأدبيات.' },
    ],
  },
  {
    emoji: '📊',
    promise: 'career',
    titleFr: 'Transformer mes données en visuels pro',
    titleAr: 'حوّل معلوماتي لرسوم احترافية',
    hookFr: 'Tableaux, graphiques, frises, organigrammes en HTML interactif ou Plotly.',
    hookAr: 'جداول، رسوم، خطوط زمنية، مخططات في HTML تفاعلي أو Plotly.',
    storyFr: 'Transformez vos données en tableaux, graphiques, cartes de chaleur, frises chronologiques et organigrammes. m3llm génère du HTML interactif ou des graphiques Plotly, prêts à intégrer dans un rapport ou une présentation.',
    storyAr: 'حوّل معلوماتك لجداول، رسوم بيانية، خرائط حرارية، خطوط زمنية و مخططات. m3llm ينتج HTML تفاعلي أو رسوم Plotly، جاهزين للإدماج في تقرير أو عرض.',
    usecasesFr: ['Tableaux et graphiques pour rapports', 'Frises chronologiques d\u2019événements', 'Schémas et organigrammes'],
    usecasesAr: ['جداول و رسوم للتقارير', 'خطوط زمنية للأحداث', 'مخططات و رسوم تنظيمية'],
    valueFr: 'Vos idées, visualisées professionnellement.',
    valueAr: 'أفكارك، متجسدة بشكل احترافي.',
    ctaFr: 'Visualiser mes données',
    ctaAr: 'رسّم معلوماتي',
    chatFr: [
      { role: 'user', text: 'Ventes trimestrielles : Q1 12k, Q2 18k, Q3 15k, Q4 22k. Fais-moi un graphique.' },
      { role: 'm3llm', text: 'Bar chart interactif Plotly généré. Croissance : +50% Q1→Q2, -17% Q2→Q3, +47% Q3→Q4.' },
      { role: 'user', text: 'Exporte en HTML pour mon rapport.' },
      { role: 'm3llm', text: 'Fichier HTML responsive généré, intégrable dans un email ou présentation.' },
    ],
    chatAr: [
      { role: 'user', text: 'مبيعات ربع سنوية: Q1 12k، Q2 18k، Q3 15k، Q4 22k. عملي رسم بياني.' },
      { role: 'm3llm', text: 'Bar chart تفاعلي Plotly. النمو: +50% Q1→Q2، -17% Q2→Q3، +47% Q3→Q4.' },
      { role: 'user', text: 'صدر في HTML لتقريري.' },
      { role: 'm3llm', text: 'ملف HTML ريسبونسيف جاهز، قابل للإدماج في ميل أو عرض.' },
    ],
  },
  // === Vie quotidienne ===
  {
    emoji: '🩺',
    promise: 'daily',
    titleFr: 'Prendre soin de ma santé au naturel',
    titleAr: 'اعتنِ بصحتك بالطبيعي',
    hookFr: 'Conseils préventifs, remèdes naturels, orientation médicale.',
    hookAr: 'نصائح وقائية، علاجات طبيعية، توجيه طبي.',
    storyFr: 'Construit avec des médecins tunisiens, m3llm aborde la pédiatrie, la phytothérapie, et suit les recommandations du ministère tunisien de la Santé, de l\u2019OMS et de médecins tunisiens. Des conseils préventifs, des remèdes naturels simples, et une orientation vers les structures de santé tunisiennes. m3llm ne remplace pas un médecin, mais vous aide à comprendre, prévenir et choisir le bon réflexe.',
    storyAr: 'مبني مع أطباء تونسيين، m3llm يعالج طب الأطفال، العلاج بالنباتات، و يتبع توصيات وزارة الصحة التونسية، منظمة الصحة العالمية و أطباء تونسيين. نصائح وقائية، علاجات طبيعية بسيطة، و توجيه نحو هياكل الصحة التونسية. m3llm ما يعوضش طبيب، لكن يعاونك تفهم، توقّي و تختار التصرف المناسب.',
    usecasesFr: ['Conseil préventif pour un symptôme courant', 'Remède naturel simple', 'Orientation vers la bonne structure de santé'],
    usecasesAr: ['نصيحة وقائية لعرض شائع', 'علاج طبيعي بسيط', 'توجيه نحو الهيكل الصحي المناسب'],
    valueFr: 'La santé au quotidien, avec bon sens.',
    valueAr: 'الصحة في يومك، بحكمة.',
    ctaFr: 'Prendre soin de moi',
    ctaAr: 'اعتنِ بصحتي',
    chatFr: [
      { role: 'user', text: 'J\'ai mal à la gorge depuis ce matin, sans fièvre. Que faire ?' },
      { role: 'm3llm', text: 'Gargarisme eau salée tiède 3×/jour, miel + citron, repos. Si fièvre ou difficulté à avaler → médecin.' },
      { role: 'user', text: 'Une recette naturelle tunisienne ?' },
      { role: 'm3llm', text: 'Thé vert à la menthe fraîche et miel, chaud mais pas brûlant. Évite le café froid sucré.' },
    ],
    chatAr: [
      { role: 'user', text: 'عندي مغص في الحلق من الصباح، بلا حمة. واش نعمل؟' },
      { role: 'm3llm', text: 'غسل الحلق بماء مملح دافئ 3 مرات، عسل + ليمون، راحة. إذا حمة أو صعوبة في البلع → طبيب.' },
      { role: 'user', text: 'وصفة طبيعية تونسية؟' },
      { role: 'm3llm', text: 'أتاي أخضر بالنعناع الطازج و العسل، سخون بما يكفي. تجنّب القهوة الباردة الحلوة.' },
    ],
  },
  {
    emoji: '🌱',
    promise: 'daily',
    titleFr: 'Cultiver mon jardin selon ma région',
    titleAr: 'ازرع بستاني حسب جهتي',
    hookFr: 'Calendrier de plantation, diagnostic, arrosage selon la météo locale.',
    hookAr: 'أجندة زراعة، تشخيص، سقي حسب الطقس المحلي.',
    storyFr: 'Des conseils de culture adaptés au climat tunisien, aux saisons locales et aux variétés régionales. m3llm croise les données botaniques (Trefle) avec la météo (Open-Meteo) pour vous dire quoi planter, quand et comment.',
    storyAr: 'نصائح زراعة مبنية على مناخ تونس، المواسم المحلية و الأصناف الجهوية. m3llm يدمج المعطيات النباتية (Trefle) مع الطقس (Open-Meteo) باش يقلك شنوة تزرع، إمتى و كيفاه.',
    usecasesFr: ['Calendrier de plantation par région', 'Diagnostic de maladies des plantes', 'Conseils d\u2019arrosage selon la météo'],
    usecasesAr: ['أجندة زراعة حسب الجهة', 'تشخيص أمراض النباتات', 'نصائح السقي حسب الطقس'],
    valueFr: 'Une agriculture locale, informée et durable.',
    valueAr: 'فلاحة محلية، مطلوعة و مستدامة.',
    ctaFr: 'Cultiver mon jardin',
    ctaAr: 'ازرع بستاني',
    chatFr: [
      { role: 'user', text: 'Je suis à Tunis, juillet. Quoi planter sur mon balcon ?' },
      { role: 'm3llm', text: 'Météo Tunis : 34°C, vent. Basilic, romarin, tomates cerises en pot. Arrosage tôt le matin.' },
      { role: 'user', text: 'Mes feuilles de tomates ont des taches jaunes. C\'est quoi ?' },
      { role: 'm3llm', text: 'Probablement mildiou ou carence en magnésium. Évite le feuillage mouillé. Envoie une photo pour confirmer.' },
    ],
    chatAr: [
      { role: 'user', text: 'نحنا في تونس، جويلية. شنوة نزرع في بالكوني؟' },
      { role: 'm3llm', text: 'طقس تونس: 34°، ريح. حبق، إكليل، طماطم شيري في أصص. السقي بكري الصباح.' },
      { role: 'user', text: 'ورق الطماطم عندي بقع صفرا. شنوة هذي؟' },
      { role: 'm3llm', text: 'يمكن ميلديو أو نقص مغنيزيوم. تجنّب تبليل الورق. بعث صورة باش نأكد.' },
    ],
  },
  {
    emoji: '🕌',
    promise: 'daily',
    titleFr: 'Vivre ma spiritualité avec rigueur',
    titleAr: 'عيش روحانيتك بالدقة',
    hookFr: 'Horaires de prière, Coran sourcé, Hadiths, suivant l\u2019école malikite.',
    hookAr: 'أوقات الصلاة، قرآن بالمصادر، أحاديث، على المذهب المالكي.',
    storyFr: 'Horaires de prière précis pour votre ville, citations du Coran et des Hadiths avec sources, audio du Coran en récitation. m3llm suit la voie de notre prophète bien-aimé Muhammad ﷺ selon l\u2019école sunnite malikite, la spiritualité d\u2019Al Ghazali, et l\u2019ouverture sur le monde toute tunisienne. Il cite toujours ses sources.',
    storyAr: 'أوقات الصلاة الدقيقة لمدينتك، اقتباسات من القرآن و الحديث بالمصادر، صوت القرآن بالتلاوة. m3llm يتبع طريق نبينا الحبيب محمد ﷺ على المذهب السني المالكي، روحانية الغزالي، و الانفتاح على العالم بنكهة تونسية. يذكر المصادر دائما.',
    usecasesFr: ['Horaires de prière par ville', 'Citations sourcées du Coran/Hadith', 'Audio du Coran en récitation'],
    usecasesAr: ['أوقات الصلاة حسب المدينة', 'اقتباسات بمصادر من القرآن/الحديث', 'صوت القرآن بالتلاوة'],
    valueFr: 'La spiritualité, avec rigueur et sources.',
    valueAr: 'الروحانية، بالدقة و المصادر.',
    ctaFr: 'Vivre ma spiritualité',
    ctaAr: 'عيش روحانيتي',
    chatFr: [
      { role: 'user', text: 'Horaires de prière aujourd\'hui à Sfax ?' },
      { role: 'm3llm', text: 'Sfax : Fajr 4:02, Dhuhr 12:35, Asr 16:15, Maghrib 19:38, Isha 21:05. Méthode : Muslim World League.' },
      { role: 'user', text: 'Cite-moi un verset sur la patience.' },
      { role: 'm3llm', text: '« Et certes la patience est auprès d\'Allah une bonne conduite. » Coran 70:5. Hadith : « La patience est une lumière » (Sahih Muslim 223).' },
    ],
    chatAr: [
      { role: 'user', text: 'أوقات الصلاة اليوم في صفاقس؟' },
      { role: 'm3llm', text: 'صفاقس: الفجر 4:02، الظهر 12:35، العصر 16:15، المغرب 19:38، العشاء 21:05. طريقة الحساب: رابطة العالم الإسلامي.' },
      { role: 'user', text: 'اقرالي آية على الصبر.' },
      { role: 'm3llm', text: '« وما الصبر إلا عند الله » القرآن 70:5. الحديث: « والصبر ضياء » (صحيح مسلم 223).' },
    ],
  },
  {
    emoji: '🏛️',
    promise: 'daily',
    titleFr: 'Réussir mes démarches administratives',
    titleAr: 'انجح في إجراءاتي الإدارية',
    hookFr: 'Passeport, CIN, permis, impôts, CNSS, chaque étape expliquée.',
    hookAr: 'جواز سفر، بطاقة تعريف، رخصة، ضرائب، CNSS, كل خطوة مشروحة.',
    storyFr: 'Démarches administratives tunisiennes expliquées étape par étape : quels documents, quel guichet, quel délai, combien ça coûte. m3llm connaît les institutions, les formulaires et les filières pour éviter les allers-retours inutiles.',
    storyAr: 'إجراءات إدارية تونسية مشروحة خطوة بخطوة: وين الوثائق، وين الكوة، قداش الوقت، قداش التكلفة. m3llm يعرف المؤسسات، الاستمارات و المسالك باش يفاديك الذهاب و الإياب الفاضي.',
    usecasesFr: ['Démarche administrative pas à pas', 'Liste des documents requis', 'Guichet et délai à prévoir'],
    usecasesAr: ['إجراء إداري خطوة بخطوة', 'قائمة الوثائق المطلوبة', 'الكوة و الوقت اللي لازم تتوقع'],
    valueFr: 'Vos démarches administratives, sans stress ni aller-retour inutile.',
    valueAr: 'إجراءاتك الإدارية، بلا قلق و بلا ذهاب و إياب فاضي.',
    ctaFr: 'Planifier mes démarches',
    ctaAr: 'برمج إجراءاتي',
    chatFr: [
      { role: 'user', text: 'Je veux renouveler mon passeport. Quels documents ?' },
      { role: 'm3llm', text: 'CIN + copie, ancien passeport, 2 photos, timbre 40 DT, justificatif de domicile. Dépôt au bureau de la Sûreté Nationale. Délai : 2-3 semaines.' },
      { role: 'user', text: 'Je peux le faire en ligne ?' },
      { role: 'm3llm', text: 'Oui, sur e-bawaba.gov.tn avec un compte e-dinar. RDV + dépôt numérisé en ligne, puis passage pour empreintes seulement.' },
    ],
    chatAr: [
      { role: 'user', text: 'نبغي نجدّد جواز السفر. وين الوثائق؟' },
      { role: 'm3llm', text: 'بطاقة تعريف + نسخة، الجواز القديم، 2 صور، طابع 40 دينار، إثبات سكنى. الإيداع في مكتب الأمن الوطني. الوقت: 2-3 أسابيع.' },
      { role: 'user', text: 'نجم نعملها أونلاين؟' },
      { role: 'm3llm', text: 'إيه، في e-bawaba.gov.tn بحساب e-dinar. موعد + إيداع مصوّر أونلاين، من بعد تعبر للبصمات برك.' },
    ],
  },
  {
    emoji: '🚌',
    promise: 'daily',
    titleFr: 'Me déplacer',
    titleAr: 'نتنقّل',
    hookFr: 'Itinéraires entre villes, correspondances, horaires et coûts.',
    hookAr: 'مسارات بين المدن، مفارق، أوقات و تكاليف.',
    storyFr: 'Itinéraires en transports en commun entre toutes les villes tunisiennes : bus SNTRI, train TGM, louages, métro léger. m3llm connaît les lignes, les correspondances, les horaires de départ et les coûts. De Kasserine à Haouaria, de Tataouine à Bizerte, sans se perdre.',
    storyAr: 'مسارات بالنقل العمومي بين كل المدن التونسية: باص SNTRI، قطار TGM، لواجات، مترو خفيف. m3llm يعرف الخطوط، المفارق، أوقات الانطلاق و التكاليف. من القصرين لحوّارية، من تطاوين لبنزرت, بلا ما تضيع.',
    usecasesFr: ['Itinéraire en transports en commun', 'Correspondances et horaires', 'Coût du trajet par étape'],
    usecasesAr: ['مسار بالنقل العمومي', 'المفارق و الأوقات', 'تكلفة المسار في كل مرحلة'],
    valueFr: 'Vos trajets en commun, optimisés et sans mauvaise surprise.',
    valueAr: 'تنقلاتك بالنقل العمومي، مضبوطة و بلا مفاجأة.',
    ctaFr: 'Planifier mon trajet',
    ctaAr: 'برمج مساري',
    chatFr: [
      { role: 'user', text: 'Comment aller de Kasserine à Haouaria en transports en commun ?' },
      { role: 'm3llm', text: 'Pas de ligne directe. Kasserine → Tunis (SNTRI, 3h, 7h00) → Nabeul (TGM, 1h30) → Haouaria (louage, 45 min). Arrivée ~13h.' },
      { role: 'user', text: 'Combien ça coûte ?' },
      { role: 'm3llm', text: 'SNTRI ~12 DT + TGM ~3 DT + louage ~5 DT = ~20 DT au total. Billet SNTRI en gare ou en ligne.' },
    ],
    chatAr: [
      { role: 'user', text: 'كيفاش نمشي من القصرين لحوّارية بالنقل العمومي؟' },
      { role: 'm3llm', text: 'ما فماش خط مباشر. القصرين → تونس (SNTRI، 3 ساعات، 7:00) → نابل (TGM، ساعة و نصف) → حوّارية (لواج، 45 دقيقة). الوصول ~13:00.' },
      { role: 'user', text: 'قداش تكلف؟' },
      { role: 'm3llm', text: 'SNTRI ~12 دينار + TGM ~3 دينار + لواج ~5 دينار = ~20 دينار. تذكرة SNTRI في المحطة أو أونلاين.' },
    ],
  },
  // === Culture & Loisirs ===
  {
    emoji: '🍽️',
    promise: 'culture',
    titleFr: 'Cuisiner tunisien comme un chef',
    titleAr: 'طبخ تونسي كالأستاذ',
    hookFr: 'La recette du plat le plus demandé, avec illustrations et étapes claires.',
    hookAr: 'وصفة أكلة عليها الطلب أكثر، برسوم و خطوات واضحة.',
    storyFr: 'Toutes les recettes pour tous les moments de la journée et de l\u2019année, illustrées, par étapes, adaptées aux goûts des convives et selon ce que vous avez dans votre beit al-mouna. m3llm connaît les recettes tunisiennes authentiques : couscous, lablabi, brik, tajine, harissa, kamounia. La cuisine de grand-mère, accessible.',
    storyAr: 'كل الوصفات لكل أوقات اليوم و السنة، برسوم، خطوة بخطوة، مكيّفة على ذوق الضيوف و على حسب اللي عندك في بيت المونة. m3llm يعرف الوصفات التونسية الأصيلة: كسكسي، لبلابي، بريك، طاجين، هريسة، كمونية. طبخ الجدة، متوفر.',
    usecasesFr: ['Recette pas à pas d\u2019un plat tunisien', 'Adaptation des quantités selon le nombre de convives', 'Variante régionale d\u2019un plat classique'],
    usecasesAr: ['وصفة خطوة بخطوة لأكلة تونسية', 'تكيف المقادير حسب عدد الضيوف', 'تنويع جهوي لأكلة كلاسيكية'],
    valueFr: 'La cuisine tunisienne, transmise et accessible.',
    valueAr: 'المطبخ التونسي، متوارث و متوفر.',
    ctaFr: 'Cuisiner tunisien',
    ctaAr: 'طبخ تونسي',
    photo: '/slata-mechouia.jpg',
    chatFr: [
      { role: 'user', text: 'Dis-moi comment faire une vraie slata mechouia.' },
      { role: 'm3llm', text: 'Fais griller 4 poivrons, 3 tomates, 1 oignon. Épluche-les, laisse égoutter. Voici le résultat :', image: '/slata-mechouia.jpg', imageAlt: 'Slata mechouia tunisienne' },
      { role: 'user', text: 'Qu\'est-ce que j\'ajoute dedans ?' },
      { role: 'm3llm', text: 'Harissa, huile d\'olive, sel, coriandre fraîche, câpres si tu aimes le piquant. Pour 4 personnes : 1 c.à.s harissa, 4 c.à.s huile d\'olive. Bon appétit !' },
    ],
    chatAr: [
      { role: 'user', text: 'قلّي كيفاش نعمل سلطة مشوية حقيقية.' },
      { role: 'm3llm', text: 'حمّر 4 فلفلات، 3 طماطم، بصلة. قشرهم، صفّيهم. هاو النتيجة:', image: '/slata-mechouia.jpg', imageAlt: 'سلطة مشوية تونسية' },
      { role: 'user', text: 'وش نحط فيها؟' },
      { role: 'm3llm', text: 'هريسة، زيت زيتون، ملح، كسبر خضرا، شوية كبار إذا تحب. لأربعة: ملعقة كبيرة هريسة، 4 ملاعق زيت زيتون. بالصحة!' },
    ],
  },
  {
    emoji: '📰',
    promise: 'culture',
    titleFr: 'Reste informé sans le bruit',
    titleAr: 'ابقى مطلوع بلا ضجيج',
    hookFr: 'Actualités tunisiennes et mondiales, résumées et contextualisées.',
    hookAr: 'أخبار تونس و العالم، ملخّصة و محطوطة في السياق.',
    storyFr: 'Sans biais idéologique et non sans bruit : les grandes sources d\u2019actualités tunisiennes et internationales regroupées pour ne plus louper l\u2019information clé, locale comme internationale. m3llm résume et contextualise, il ne se contente pas de copier des titres.',
    storyAr: 'بلا انحياز أيديولوجي و بلا ضجيج: المصادر الكبيرة للأخبار التونسية و الدولية مجمعة باش ما تفوتش المعلومة الأساسية، المحلية كيما الدولية. m3llm يلخّص و يحط في السياق، ما ينسخش العناوين برك.',
    usecasesFr: ['Briefing matinal personnalisé', 'Suivi d\u2019un sujet spécifique', 'Comparaison des sources'],
    usecasesAr: ['بريفينغ الصباح مخصص', 'متابعة موضوع معين', 'مقارنة المصادر'],
    valueFr: 'L\u2019information qui compte, sans le bruit.',
    valueAr: 'المعلومة اللي تعني، بلا ضجيج.',
    ctaFr: 'M\u2019informer',
    ctaAr: 'اطّلع',
    chatFr: [
      { role: 'user', text: 'Quelles sont les nouvelles du matin en Tunisie ?' },
      { role: 'm3llm', text: '5 titres : économie, sport, politique, société, météo. Sources : TAP, Mosaique, Jawhara FM.' },
      { role: 'user', text: 'Résume-moi l\'actu économique.' },
      { role: 'm3llm', text: 'Dinar stable, inflation en baisse, fonds pour startups annoncé. Tendance observée depuis 3 mois.' },
    ],
    chatAr: [
      { role: 'user', text: 'أخبار الصباح في تونس شنوة؟' },
      { role: 'm3llm', text: '5 عناوين: اقتصاد، رياضة، سياسة، مجتمع، طقس. المصادر: وات، موزاييك، جوهرة.' },
      { role: 'user', text: 'لخّصلي أخبار الاقتصاد.' },
      { role: 'm3llm', text: 'الدينار مستقر، التضخم في هبوط، صندوق للستارت-أپ. اتجاه ملاحظ من 3 أشهر.' },
    ],
  },
  {
    emoji: '♟️',
    promise: 'culture',
    titleFr: 'Progresser aux échecs contre un grand maître',
    titleAr: 'تطور في الشطرنج ضد أستاذ كبير',
    hookFr: 'Un adversaire à votre niveau, puzzles, analyses de parties, comme un vrai club.',
    hookAr: 'خصم على مستواك، ألغاز، تحليل أحزاب, كنادي حقيقي.',
    storyFr: 'Jouez contre m3llm, qui vous offre un adversaire à votre niveau, comme un grand maître patient. Puzzles, parties commentées, analyse de vos erreurs. Progressez comme dans un vrai club d\u2019échecs.',
    storyAr: 'العب ضد m3llm، اللي يعطيك خصم على مستواك, كأستاذ كبير صبور. ألغاز، أحزاب مشروحة، تحليل أخطائك. تطوّر كيما في نادي شطرنج حقيقي.',
    usecasesFr: ['Partie contre un grand maître', 'Puzzles d\u2019échecs', 'Analyse de partie commentée'],
    usecasesAr: ['حزبة ضد أستاذ كبير', 'ألغاز شطرنج', 'تحليل حزبة مشروحة'],
    valueFr: 'Progressez aux échecs, contre un vrai adversaire.',
    valueAr: 'تطور في الشطرنج، ضد خصم حقيقي.',
    ctaFr: 'Jouer aux échecs',
    ctaAr: 'العب شطرنج',
    chatFr: [
      { role: 'user', text: 'Je veux jouer aux échecs. Lance-moi une partie.' },
      { role: 'm3llm', text: 'Adversaire niveau 1500 Elo. Tu joues les Blancs. À toi.' },
      { role: 'user', text: 'e4' },
      { role: 'm3llm', text: 'e5. Défense ouverte. Coups possibles : Cf3, Fc4, d4.' },
      { role: 'user', text: 'Cf3' },
      { role: 'm3llm', text: 'Cc6. Ouverture italienne : Fc4 vise f7. À toi. Tu veux un puzzle tactique après ?' },
    ],
    chatAr: [
      { role: 'user', text: 'نبغي نلعب شطرنج. اطلقلي حزبة.' },
      { role: 'm3llm', text: 'خصم مستوى 1500 Elo. أنت تلعب بالبيض. دورك.' },
      { role: 'user', text: 'e4' },
      { role: 'm3llm', text: 'e5. دفاع مفتوح. حركاتك: Cf3، Fc4، d4.' },
      { role: 'user', text: 'Cf3' },
      { role: 'm3llm', text: 'Cc6. افتتاح إيطالي: Fc4 يستهدف f7. دورك. تبغي لغز تكتيكي بعد؟' },
    ],
  },
  {
    emoji: '⚽',
    promise: 'culture',
    titleFr: 'Vivre le football tunisien comme un commentateur',
    titleAr: 'عيش الكرة التونسية كيما معلّق رياضي',
    hookFr: 'Classements, calendriers, stats joueurs, histoire des clubs, comme un pro.',
    hookAr: 'ترتيب، أجندة، إحصائيات لاعبين، تاريخ الأندية، كيما محترف.',
    storyFr: 'm3llm est votre commentateur sportif personnel. Classements en temps réel, calendriers des matchs, statistiques de joueurs et d\u2019équipes, histoire des clubs tunisiens. Tout le football tunisien, analysé et contextualisé.',
    storyAr: 'm3llm هو معلّقك الرياضي الشخصي. ترتيب في الوقت الحقيقي، أجندة المباريات، إحصائيات اللاعبين و الفرق، تاريخ الأندية التونسية. كل الكرة التونسية، محللة و محطوطة في السياق.',
    usecasesFr: ['Classement et calendrier du championnat', 'Stats d\u2019un joueur ou d\u2019une équipe', 'Histoire d\u2019un club tunisien'],
    usecasesAr: ['ترتيب و أجندة البطولة', 'إحصائيات لاعب أو فريق', 'تاريخ نادي تونسي'],
    valueFr: 'Le football tunisien, avec la passion et la rigueur.',
    valueAr: 'الكرة التونسية، بالشغف و الدقة.',
    ctaFr: 'Vivre le football',
    ctaAr: 'عش الكرة',
    chatFr: [
      { role: 'user', text: 'Donne-moi le classement actuel de la Ligue 1 tunisienne.' },
      { role: 'm3llm', text: '1. Espérance ST, 2. Étoile du Sahel, 3. Club Africain, 4. Sfaxien. L\'Espérance mène avec 3 points d\'avance.' },
      { role: 'user', text: 'Raconte-moi l\'histoire du Derby tunisois.' },
      { role: 'm3llm', text: 'Espérance vs Club Africain, depuis 1924. Plus de 200 derbies, l\'un des plus anciens d\'Afrique. Ambiance légendaire au stade El Menzah.' },
    ],
    chatAr: [
      { role: 'user', text: 'اعطيني ترتيب الرابطة المحترفة الأولى.' },
      { role: 'm3llm', text: '1. الترجي، 2. النجم الساحلي، 3. النادي الإفريقي، 4. الصفاقسي. الترجي قدّام بـ 3 نقاط.' },
      { role: 'user', text: 'احكيلي تاريخ الدربي التونسي.' },
      { role: 'm3llm', text: 'الترجي ضد النادي الإفريقي، من 1924. أكثر من 200 دربي، من أقدم الدربيات في إفريقيا. أجواء أسطورية في ملعب المنزه.' },
    ],
  },
  {
    emoji: '🛍️',
    promise: 'daily',
    titleFr: 'Trouver les bonnes affaires en Tunisie',
    titleAr: 'لقّي أحسن الصفقات في تونس',
    hookFr: 'Annonces Tayara, Affare, Forsa, filtrées par catégorie et date.',
    hookAr: 'إعلانات طيارة، عفارة، فرصة، مفلترة حسب الباب و التاريخ.',
    storyFr: 'm3llm cherche les bonnes affaires sur les sites de petites annonces tunisiens : Tayara, Affare, Forsa. Filtrage par catégorie, localisation, date et prix. Trouvez la perle rare sans scroller pendant des heures.',
    storyAr: 'm3llm يقلّب على الصفقات في مواقع الإعلانات التونسية: طيارة، عفارة، فرصة. تفلترة حسب الباب، المكان، التاريخ و الثمن. لقا الجوهرة بلا ما تفرّط ساعات.',
    usecasesFr: ['Recherche par catégorie et ville', 'Comparaison de prix', 'Filtrage par date d\u2019annonce'],
    usecasesAr: ['بحث حسب الباب و المدينة', 'مقارنة الأثمان', 'تفلترة حسب تاريخ الإعلان'],
    valueFr: 'La bonne affaire, trouvée vite et bien.',
    valueAr: 'الصفقة، ملقاها في وقت و مليح.',
    ctaFr: 'Trouver ma bonne affaire',
    ctaAr: 'لقّي صفقتي',
    chatFr: [
      { role: 'user', text: 'Je cherche un iPhone 13 d\'occasion à Tunis, moins de 1500 DT.' },
      { role: 'm3llm', text: '3 annonces (Tayara + Affare) : 1300 DT Ariana bon état, 1450 DT Tunis centre très bon état, 1200 DT La Marsa état correct. Meilleure affaire : La Marsa.' },
      { role: 'user', text: 'Le vendeur à La Marsa est fiable ?' },
      { role: 'm3llm', text: 'Compte créé en 2021, 8 ventes, note 4.5/5. Demande rencontre en personne + test avant achat.' },
    ],
    chatAr: [
      { role: 'user', text: 'نبغي iPhone 13 مستعمل في تونس، أقل من 1500 دينار.' },
      { role: 'm3llm', text: '3 إعلانات (طيارة + عفارة): 1300 دينار أريانة حالة زينة، 1450 تونس العاصمة حالة زينة برشة، 1200 المرسى حالة مقبولة. أحسن صفقة: المرسى.' },
      { role: 'user', text: 'البائع في المرسى يوثق فيه؟' },
      { role: 'm3llm', text: 'حساب من 2021، 8 مبيعات، نقطة 4.5/5. اطلب لقاء شخصي + تجربة قبل الشراء.' },
    ],
  },
];

// FAQ entries
export const faqEntries: {
  qFr: string;
  qAr: string;
  aFr: string;
  aAr: string;
}[] = [
  {
    qFr: 'm3llm est-il vraiment gratuit ?',
    qAr: 'هل m3llm مجاني فعلا؟',
    aFr: 'Oui. Toutes les capacités listées sur cette page sont gratuites. m3llm est un produit d\u2019ankaboot.io, une initiative tunisienne pour démocratiser l\u2019accès à l\u2019IA.',
    aAr: 'إيه. كل القدرات المذكورة في الصفحة مجانية. m3llm منتج من ankaboot.io، مبادرة تونسية لتعزيز الولوج للذكاء الاصطناعي.',
  },
  {
    qFr: 'm3llm est-il différent de ChatGPT ?',
    qAr: 'هل m3llm مختلف عن ChatGPT؟',
    aFr: 'Oui, sur l\u2019essentiel. m3llm est souverain : pas d\u2019alignement à la politique étrangère américaine, pas de collaboration avec l\u2019industrie de l\u2019armement US, et aucun service de Google, Microsoft ou OpenAI n\u2019est utilisé. Il est hébergé en Tunisie, conçu par des Tunisiens, et parle votre dialecte. Les outils sont réels et adaptés à votre quotidien.',
    aAr: 'إيه، في الجوهري. m3llm مستقل: ما عندناش تأثير بالسياسة الأمريكية، ما عندناش تعاون مع صناعة السلاح الأمريكية، و ما نستعملش خدمات Google ولا Microsoft ولا OpenAI. مخدّم في تونس، يصنعو تونسيين، و يهضر بدارجتك. الأدوات حقيقية و مبنية على يومك.',
  },
  {
    qFr: 'Mes données sont-elles en sécurité ?',
    qAr: 'هل معلوماتي آمنة؟',
    aFr: 'Vos données sont hébergées sur des serveurs en Tunisie. Elles ne quittent pas le pays. Un filtre PII supprime vos données personnelles avant tout traitement. Vous pouvez supprimer votre compte et toutes vos données à tout moment.',
    aAr: 'معلوماتك مخدّمة على سيرفرات في تونس. ما تخرجش من البلاد. فلتر PII يمسح معلوماتك الشخصية قبل أي معالجة. تقدر تحذف حسابك و كل معلوماتك في أي وقت.',
  },
  {
    qFr: 'm3llm parle-t-il vraiment tunisien ?',
    qAr: 'هل m3llm يهضر تونسي فعلا؟',
    aFr: 'Oui. m3llm comprend et répond en arabe tunisien (دارجة). Il connaît le contexte local : les villes, les institutions, la culture, les expressions. Pas besoin de traduire votre pensée en français ou en arabe standard.',
    aAr: 'إيه. m3llm يفهم و يجاوب بالعربية التونسية (دارجة). يعرف السياق المحلي: المدن، المؤسسات، الثقافة، التعبيرات. ما تلزمش تترجم فكرتك للفرنسية ولا العربية الفصحى.',
  },
  {
    qFr: 'm3llm est-il conçu pour ne pas être addictif ?',
    qAr: 'هل m3llm مصمّم باش ما يكونش إدماني؟',
    aFr: 'Oui, c\u2019est une différence fondamentale. m3llm n\u2019utilise pas de techniques d\u2019engagement manipulatoires. Il est honnête avec vous : des réponses vraies, pas des réponses qui vous plaisent. Un filtre anti-mots-toxiques protège les échanges. m3llm est un outil, pas une drogue numérique.',
    aAr: 'إيه، هذي فرق جوهرية. m3llm ما يستعملش تقنيات مكيافة. صريح معاك: جوايب صحيحة، ماشي جوايب تعجبك برك. فلتر ضد الكلمات السيئة يحمي المحادثات. m3llm أداة، ماشي مخدّر رقمي.',
  },
  {
    qFr: 'Puis-je utiliser m3llm pour mon travail / mes études ?',
    qAr: 'هل نجم نستعمل m3llm لخدمتي/دراستي؟',
    aFr: 'Absolument. Étudiants, enseignants, professionnels, parents : m3llm a des outils concrets pour chaque besoin. Devoirs, recherche scientifique, CV en PDF, révisions, actualités, santé, jardinage, cuisine, et plus.',
    aAr: 'أكيد. طلاب، أساتذة، مهنيين، أولياء: m3llm عندو أدوات ملموسة لكل حاجة. واجبات، بحث علمي، CV في PDF، مراجعة، أخبار، صحة، فلاحة، طبخ، و أكثر.',
  },
  {
    qFr: 'm3llm respecte-t-il le boycott BDS ?',
    qAr: 'هل m3llm يلتزم بمقاطعة BDS؟',
    aFr: 'Oui. m3llm n\u2019utilise aucun service israélien, ne route aucune donnée via une infrastructure israélienne, et s\u2019aligne sur le mouvement BDS (Boycott, Désinvestissement, Sanctions). Nous refusons tout partenariat ou dépendance technologique avec l\u2019État d\u2019Israël et ses entités.',
    aAr: 'إيه. m3llm ما يستعملش خدمات إسرائيلية، ما يمرّش معلومات عبر بنية تحتية إسرائيلية، و يلتزم بحركة BDS (المقاطعة، السحب الاستثماري، العقوبات). نرفض أي شراكة أو اعتماد تكنولوجي على دولة إسرائيل و منظماتها.',
  },
  {
    qFr: 'Qui est derrière m3llm ?',
    qAr: 'شكون ورا m3llm؟',
    aFr: 'm3llm est un produit d\u2019ankaboot.io, une initiative tunisienne. Le code source est open source et disponible sur GitHub (github.com/ankaboot-source). Pour toute question, écrivez-nous à aslema@m3llm.cafe.',
    aAr: 'm3llm منتج من ankaboot.io، مبادرة تونسية. الكود المصدري مفتوح و متوفر في GitHub (github.com/ankaboot-source). لأي سؤال، اكتبلنا في aslema@m3llm.cafe.',
  },
  {
    qFr: 'Comment avez-vous construit m3llm ?',
    qAr: 'كيفاش بنيتو m3llm؟',
    aFr: 'm3llm est né d\u2019un nomad hackathon dans la forêt de Rtiba. Son architecture est best-of-breed et OpenSource : OpenWebUI > LiteLLM, un routeur intelligent de modèles qui protège aussi votre vie privée et filtre les comportements toxiques. OpenWebUI est enrichi d\u2019outils, d\u2019une base de connaissances RAG docling, d\u2019un STT local arabophone et de Supabase pour renforcer les capacités des outils. Une couche de sécurité complète l\u2019ensemble. Le serveur est hébergé chez Oxahost, en Tunisie. Nous privilégions les composants OpenSource et m3llm lui-même sera bientôt libéré en OpenSource. Pas de Google, Apple, Facebook ni Microsoft dans le lot : nous ne dépendons d\u2019aucun fournisseur de modèles en particulier et privilégions les modèles OpenSource. ankaboot.io peut vous proposer un m3llm pour votre organisation, un agent intelligent qui sert la stratégie de votre entreprise et de ses collaborateurs en valorisant le savoir et le contexte de l\u2019entreprise. Contactez-nous : contact@ankaboot.io.',
    aAr: 'm3llm تولد في هاكاثون رحّال في غابة الرتيبة. المعمارية متاعو من الأحسن و مفتوحة المصدر: OpenWebUI > LiteLLM، موجّه ذكي للنماذج يحمي خصوصيتك و يفلتر السلوكيات السيئة. OpenWebUI غني بأدوات، قاعدة معرفة RAG بـ docling، تحويل صوت-نص محلي ناطق بالعربية، و Supabase باش يقوّي قدرات الأدوات. طبقة أمنية كمان موجودة. السيرفر مخدّم عند Oxahost في تونس. نفضّلو المكوّنات مفتوحة المصدر و m3llm نفسو غادي يتحرر قريب كمصدر مفتوح. ما عندناش Google ولا Apple ولا Facebook ولا Microsoft في القائمة: ما نعتمدش على أي مزوّد نماذج بالذات و نفضّلو النماذج مفتوحة المصدر. ankaboot.io تقدر تقترحلك m3llm لمؤسستك، وكيل ذكي يخدم استراتيجية شركتك و موظفيك يثمّن معرفة الشركة و سياقها. كونتاكتنا: contact@ankaboot.io.',
  },
];

export const promptCards: { emoji: string; titleFr: string; titleAr: string; teaserFr: string; teaserAr: string }[] = [
  { emoji: '♟️', titleFr: 'Echecs', titleAr: 'مدرب الشطرنج', teaserFr: 'Propose-moi un puzzle d\u2019échecs. Au choix : (1) un puzzle aléatoire...', teaserAr: 'اقترح عليّ لغز شطرنج. بالاختيار: (1) لغز عشوائي...' },
  { emoji: '🌱', titleFr: 'Jardinage', titleAr: 'طبيعة وفلاحة', teaserFr: 'Donne-moi des conseils de jardinage précis pour [type de culture]...', teaserAr: 'اعطيني نصائح فلاحة دقيقة لـ [نوع الزراعة]...' },
  { emoji: '🎓', titleFr: 'Sciences', titleAr: 'بحث علمي', teaserFr: 'Recherche les articles scientifiques les plus récents sur [sujet]...', teaserAr: 'بحث على أحدث المقالات العلمية في [الموضوع]...' },
  { emoji: '📿', titleFr: 'Islam', titleAr: 'أوقات الصلاة، قران وسنة', teaserFr: 'Donne-moi les horaires de prières exacts pour aujourd\u2019hui...', teaserAr: 'اعطيني أوقات الصلاة اليوم...' },
  { emoji: '⚽', titleFr: 'Football', titleAr: 'المعلق الرياضي', teaserFr: 'Donne-moi les dernières nouvelles du football tunisien...', teaserAr: 'اعطيني آخر أخبار الكرة التونسية...' },
  { emoji: '📰', titleFr: 'Actualités', titleAr: 'أخبار تونس ودولي', teaserFr: 'Donne-moi les actualités principales par catégorie...', teaserAr: 'اعطيني الأخبار الرئيسية حسب التصنيف...' },
  { emoji: '🫀', titleFr: 'Santé', titleAr: 'طب طبيعي', teaserFr: 'Propose-moi un conseil ou un remède préventif simple et naturel...', teaserAr: 'اقترح عليّ نصيحة أو علاج وقائي بسيط وطبيعي...' },
  { emoji: '🌚', titleFr: 'Raconte-moi une histoire', titleAr: 'قصة الليل', teaserFr: 'Raconte-moi une histoire pour enfant tunisien.', teaserAr: 'احكيلي قصة لتونسي صغير.' },
  { emoji: '🍽️', titleFr: 'Cuisine', titleAr: 'طبخ تونسي', teaserFr: 'Je veux cuisiner tunisien. Pose-moi les bonnes questions...', teaserAr: 'نبغ نطبخ تونسي. اسقسمني الأسئلة...' },
  { emoji: '🛍️', titleFr: 'Bonnes Affaires', titleAr: 'بيع واشري', teaserFr: 'Trouve-moi une bonne affaire de [catégorie] près de ma localisation...', teaserAr: 'لقّيلي صفقة [تصنيف] قريبة مني...' },
  { emoji: '💻', titleFr: 'Code', titleAr: 'برمج لي بالوشي', teaserFr: 'Aide-moi à développer une application web ou mobile...', teaserAr: 'اعاونني نبرمج تطبيق ويب أو موبايل...' },
  { emoji: '👔', titleFr: 'Emploi', titleAr: 'دبرلي خدمة', teaserFr: 'Je cherche un emploi : dis-moi quel poste, quelle ville...', teaserAr: 'نبغي خدمة: قلّي أي منصب، أي مدينة...' },
  { emoji: '📚', titleFr: 'Études', titleAr: 'الموسوعة المدرسية وتقوية', teaserFr: 'Aide-moi à organiser mes études tunisiennes. Je suis en [classe]...', teaserAr: 'اعاونني نبرمج دراستي. نانا في [قسم]...' },
  { emoji: '🏤', titleFr: 'Administration', titleAr: 'إجراءات إدارية بلا عرق', teaserFr: 'Je veux réussir une démarche administrative tunisienne...', teaserAr: 'نبغ ننجح في إجراء إداري تونسي...' },
];