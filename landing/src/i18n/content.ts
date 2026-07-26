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
  chatFr: { role: 'user' | 'm3llm'; text: string; image?: string; imageAlt?: string }[];
  chatAr: { role: 'user' | 'm3llm'; text: string; image?: string; imageAlt?: string }[];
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
      { role: 'user', text: 'Aide-moi à organiser mes études tunisiennes. Je suis en 4ème année et je veux travailler les maths. Mon objectif : m\'entraîner avec des devoirs. Adapte le rythme au programme officiel tunisien, propose-moi un plan de travail, et utilise les outils pertinents (devoirs tunisiens, fiches de révision, flashcards, illustrations) selon l\'objectif.' },
      { role: 'm3llm', text: 'Je t\'aide à organiser tes études tunisiennes en maths pour la 4ème année. Comme tu es en 4ème année du secondaire, je vais adapter le rythme au programme officiel tunisien, te proposer un plan de travail structuré autour d\'entraînements avec des devoirs réels, et utiliser les outils pédagogiques disponibles.…' },
      { role: 'user', text: 'Montre-moi un exemple de devoir pour la 4ème année en maths.' },
      { role: 'm3llm', text: 'Je vais te chercher des vrais devoirs de maths pour la 4ème année secondaire tunisienne. Un instant !' },
    ],
    chatAr: [
      { role: 'user', text: 'اعاوني ننظم دراستي التونسية. نا في 4ème année ونبغي نخدم في الرياضيات. هدفي: نتدرب بالواجبات. كيفف الإيقاع على البرنامج الرسمي التونسي، اقترحلي خطة خدمة، واستعمل الأدوات المناسبة (واجبات تونسية، بطاقات مراجعة، فلاش كارد، رسوم توضيحية) حسب الهدف.' },
      { role: 'm3llm', text: '# خطة خدمة مفصّلة — رياضيات 4ème سنة ابتدائي (برنامج رسمي تونسي) --- ## 1. المرجع الرسمي البرنامج مستند إلى **المنشور الرسمي للتربية (edunet)** — محاور الرياضيات للسنة الرابعة ابتدائي: - **الأعداد والعمليات** (حتى 9999) - **الهندسة** (الأشكال، الزوايا، التماثل) - **القياس** (الأطوال، الكتل، السعات، المدد، النقود) - **حل المسائل** (مسائل بخطوة واحدة وبخطوتين) --- ## 2. الإيقاع المقترح (6 أسابيع، 3 حصص في الأسبوع)…' },
      { role: 'user', text: 'وريني مثال واجب للسنة الرابعة في الرياضيات.' },
      { role: 'm3llm', text: 'شكراً على الطلب. باش نجيبلك مثال حقيقي، لازم نستعمل الأدوات المخصصة. خليني نبحث في واجبات السنة الرابعة رياضيات ونشوف شنو موجود. شويّة...' },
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
      { role: 'user', text: 'Raconte-moi une histoire pour enfant tunisien.' },
      { role: 'm3llm', text: 'Absolument — je te raconte une histoire pour un enfant tunisien. D’abord, posons quelques petites questions pour bien cbrer le récit. Je te propose par défaut : - Prénom de l’enfant : Yassmine - Âge : 7 ans - Ville/région : Sidi Bou Saïd - Tonté : serein - Arc narratif : quête initiatique…' },
      { role: 'user', text: 'Cherche-moi une illustration libre de droits pour illustrer cette histoire en utilisant l\'outil illustration.' },
      { role: 'm3llm', text: 'Je vais chercher une illustration pour cette ambiance — enfant tunisien, nuit étoilée, Sidi Bou Saïd. Je lance la recherche.', image: '/histoire-etoiles-nuit.jpg', imageAlt: 'Ciel étoilé de nuit' },
    ],
    chatAr: [
      { role: 'user', text: 'احكيلي قصة لصغير تونسي.' },
      { role: 'm3llm', text: 'Asslema! قبل ما نحكّي القصّة، عندي خمسة أسئلة لتخصّص القصة للطفل. جاوب على ما تقدر، والباقي آخد الافتراضي بين قوسين. 1. شنو اسم الطفل اللي رح يكون البطل؟ [] 2. شحال سنّ الطفل؟ [سبع سنين] 3. وين فِي تُونُس تدور القصّة؟ [سيدي بوسعيد] 4. شنو المزاج تحبّ؟ (هادئ / تشويق / ضحك /غموض / مغامرة / حنون) [هادئ] 5. شنو نوع المغامرة تحبّ؟ (مغامرة تمية / بطولية / قصة خلاص) [مغامرة تمية]' },
      { role: 'user', text: 'قلبلي على رسمة توضيحية حرة الحقوق باش نوضح بها هذي القصة باستعمال أداة illustration.' },
      { role: 'm3llm', text: 'طيب! خذ اسم الطفل ، سبع سنين، سيدي بوسعيد، مزاج هادئ، مغامرة تمية. هيكي القصّة: --- ** واللقطة المفقودة** في صباح دفء من صيف سيدي بوسعيد، قال لوالدته: "خاصني كاميرا غدا نلتقط على الطيور." والمديرة ارتاحت وقالت له: "**واحد ما يخاصبغيش اللي ما يقدر يوقع**"، مع إشارة ايمانية لحقيقة أن الطيور - مثل جميع خلق الله - لا تُملك.…', image: '/histoire-etoiles-nuit.jpg', imageAlt: 'Ciel étoilé de nuit' },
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
      { role: 'user', text: 'Crée-moi une session de flashcards pour réviser le cours de SVT 3ème année sur la digestion.' },
      { role: 'm3llm', text: 'Asslema ! Je prépare ta session de flashcards sur la digestion en SVT 3ème année secondaire. Laisse-moi d\'abord vérifier le programme officiel tunisien pour être sûr du contenu. 🔍 *Recherche du programme officiel...* ✅ Programme trouvé : le thème **« Nutrition et digestion chez les êtres vivants »** est bien au programme de la 3ème année secondaire (section Sciences expértales). Je construis le deck maintenant.…' },
      { role: 'user', text: 'Lance la session de quizz.' },
      { role: 'm3llm', text: 'Je lance la session maintenant ! Voici ton quiz interactif sur la digestion. Joue et envoie-moi le JSON des résultats quand tu as fini.' },
    ],
    chatAr: [
      { role: 'user', text: 'صن جلسة فلاش كارد لمراجعة درس علوم الحياة والأرض 3ème année على الهضم.' },
      { role: 'm3llm', text: 'هاك جلسة فلاش كارد لمراجعة درس الهضم في علوم الحياة والأرض للسنة الثالثة — على بركة الله…' },
      { role: 'user', text: 'طلق جلسة الكويز.' },
      { role: 'm3llm', text: 'تم إطلاق جلسة الفلاش كارد. كل ما ك فعله هو النقر على الإجابة الصحيحة لكل سؤال. بعد الانتهاء، يمكنك لصق النتيجة (JSON) هنا حتى أراجع معك الأخطاء. بالتوفيق إن شاء الله' },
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
      { role: 'user', text: 'Je cherche un emploi : dis-moi quel poste, quelle ville et quel type de contrat tu vises, et je cherche immédiatement des offres sur les sites tunisiens (TanitJobs, Keejob, Farojob, ANETI, TunisieTravail, EmploiTunisie, Tunisie-Emploi). Tu me présentes les plus pertinentes. Si tu as un CV, partage-le en texte brut pour affiner la recherche. Une fois que tu choisis une offre (ou que tu en colles une autre), je te pose des questions ciblées sur ton profil pour générer le CV et la lettre de motivation les plus ajustés possible à l\'offre, en PDF.' },
      { role: 'm3llm', text: 'Asslema 🌿 J’ai bien reçu ta demande. Pour que je puisse lancer la recherche et te trouver les meilleures offres, j’ai besoin de quelques précisions – dis-moi en **un seul message** :…' },
      { role: 'user', text: 'Je cherche un poste de développeur web à Tunis, CDI. Voici mon CV en texte brut : développeur full-stack, 3 ans d\'expérience, React, Node.js, Python.' },
      { role: 'm3llm', text: 'Parfait, merci ! Je lance immédiatement la recherche sur les sites tunisiens. *[Recherche en cours...]* Voici les offres les plus pertinentes trouvées (triées par score) :…' },
    ],
    chatAr: [
      { role: 'user', text: 'نقلب على خدمة: قوللي أي بوسط، أي مدينة وأي نوع عقد تحب، ونعا نقلب فورا على عروض في المواقع التونسية (TanitJobs، Keejob، Farojob، ANETI، TunisieTravail، EmploiTunisie، Tunisie-Emploi). تعرضلي الأكثر مناسبة. كان عندك CV، شاركو كنص باش نضبطو البحث. منين تختار عرض (أو تحط وحدوخر)، نسقسك أسئلة دقيقة على بروفايلك باش ننتجلك CV وخطاب ترشح الأكثر مناسبة للعرض، في PDF.' },
      { role: 'm3llm', text: 'أهلا بيك! كـ بـ عملك نخدمك على قدّ ما نقدر. نحتاج منك المعلومـات التالية باش نبدا نقلبلك على العروض في المواقع التونسية (TanitJobs، Keejob، Farojob، ANETI، TunisieTravail، EmploiTunisie، Tunisie-Emploi):…' },
      { role: 'user', text: 'نقلب على بوسط مطور ويب في تونس، CDI. هاو CV متاعي كنص: مطور full-stack، 3 سنين خبرة، React، Node.js، Python.' },
      { role: 'm3llm', text: 'وفقاً للإرشادات، نبدأ بالبحث في قاعدة المعرفة المحلية ثم نوسّع البحث للمواقع التونسية. نلقاولك عروض شغل مطور ويب CDI في تونس ونعرضلك الأكثر مناسبة لـ CV متاعك.' },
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
      { role: 'user', text: 'Recherche les articles scientifiques les plus récents sur l\'agronomie, en valorisant en priorité la recherche tunisienne, puis synthétise l\'état actuel du savoir à partir des résultats pertinents — avancées, débats, pistes de recherche — et propose-moi les références téléchargeables.' },
      { role: 'm3llm', text: 'Asslema ! Même si le café est calme en ce moment, je te prépare une petite synthèse des dernières avancées en agronomie, avec un coup de projecteur sur les chercheurs tunisiens. Voici une mise à jour des travaux les plus pertinents des dernières années, issus de revues scientifiques de premier plan. --- ## 🧪 **Synthèse de l\'état de l\'art en agronomie**…' },
      { role: 'user', text: 'Télécharge-moi le premier article le plus pertinent.' },
      { role: 'm3llm', text: 'Tout de suite, pour trouver les derniers articles scientifiques tunisiens en agronomie, notamment ceux ayant un impact important ou des résultats nouveaux, je vais utiliser l\'outil `scisearch` et trier les résultats par nombre de citations (`cited_by_count`) et par année (`year_from=2023`). --- ### **Recherche des derniers articles scientifiques en agronomie tunisienne** **Sujet :** évolutions de l\'agriculture tunisienne, défis environnementaux, innovations agricoles, gestion des ressources en eau, changements climatiques et leur impact sur la production agricole.…' },
    ],
    chatAr: [
      { role: 'user', text: 'قلب على أحدث المقالات العلمية على الفلاحة، مع تقديم البحث التونسي أولا، منين لخمّ الحالة الحالية للمعرفة من النتائج المناسبة — تطورات، نقاشات، مسارات بحث — واقترحلي المراجع المتاحة للتحميل.' },
      { role: 'm3llm', text: 'Asslema! Je vais chercher les dernières publications scientifiques sur l\'agriculture, en priorisant les recherches tunisiennes. Je consulte d\'abord la base de connaissances locale, puis les articles scientifiques récents si nécessaire. Je commence par interroger la base de connaissances tunisienne sur l\'agriculture. Si les résultats sont insuffisants, je passerai aux articles scientifiques récents via scisearch.…' },
      { role: 'user', text: 'حمللي أول مقال الأكثر مناسبة.' },
      { role: 'm3llm', text: 'مباشرة، باش نلقى آخر المقالات العلمية التونسية فالفِلاحة، خاصة اللي عندها تأثير كبير أو نتائج جديدة، باش نستعمل الأداة `scisearch` ونرتب النتائج حسب عدد الاستشهادات (`cited_by_count`) والسنة (`year_from=2023`). --- ### **البحث عن أحدث المقالات العلمية في الفلاحة التونسية** **الموضوع:** تطورات الفلاحة التونسية، التحديات البيئية، الابتكارات الزراعية، إدارة الموارد المائية، التغيرات المناخية وتأثيرها على الإنتاج الزراعي.…' },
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
      { role: 'user', text: 'Génère-moi un graphique en barres : Q1=12000, Q2=18000, Q3=15000, Q4=21000 TND.' },
      { role: 'm3llm', text: 'Voici le graphique en barres que tu as demandé 😊 Voici le résultat :…' },
      { role: 'user', text: 'Ajoute un titre et des labels aux axes.' },
      { role: 'm3llm', text: 'Voici le graphique avec les titres ajoutés : ![Graphique en barres des ventes trimestrielles](https://quickchart.io/chart?c={ type: \'bar\', data: { labels: [\'Q1\', \'Q2\', \'Q3\', \'Q4\'], datasets: [{ label: \'Chiffre d\'affaires (TND)\', data: [12000, 18000, 15000, 21000], backgroundColor: [ \'rgba(255, 99, 132, 0.7)\', \'rgba(54, 162, 235, 0.7)\', \'rgba(255, 206, 86, 0.7)\', \'rgba(75, 192, 192, 0.7)\' ], borderColor: [ \'rgba(2…' },
    ],
    chatAr: [
      { role: 'user', text: 'نتجلي رسم بياني بالأعمدة: Q1=12000، Q2=18000، Q3=15000، Q4=21000 دينار.' },
      { role: 'm3llm', text: 'عنديلك الرسم البياني بالأعمدة لي طلبتي ه 😊 هنا النتيجة:…' },
      { role: 'user', text: 'زيد عنوان و عناوين للمحاور.' },
      { role: 'm3llm', text: 'هنا الرسم البياني مع العناوين المضافة: ![رسم بياني بالأعمدة لمبيعات الفصول](https://quickchart.io/chart?c={ type: \'bar\', data: { labels: [\'الربع الأول\', \'الربع الثاني\', \'الربع الثالث\', \'الربع الرابع\'], datasets: [{ label: \'المبيعات (دينار تونسي)\', data: [12000, 18000, 15000, 21000], backgroundColor: [ \'rgba(255, 99, 132, 0.7)\', \'rgba(54, 162, 235, 0.7)\', \'rgba(255, 206, 86, 0.7)\', \'rgba(75, 192, 192, 0.7)\' ], borderColor: [ \'rgba(2…' },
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
      { role: 'user', text: 'Propose-moi un conseil ou un remède préventif simple et naturel adapté à la saison actuelle et au moment de la journée (ex. tisane contre le froid en hiver, hydratation en été, digestion après le dîner, énergie au réveil…). Évite les traitements médicaux graves ; privilégie le bien-être quotidien et la prévention' },
      { role: 'm3llm', text: 'Asslema ! 🌿 Bonne idée de prendre soin de toi avec la nature. Comme on est en plein hiver tunisien (froid, vent, journées courtes), et que tu demandes sans préciser le moment de la journée, je vais te proposer **une tisane chaude pour le soir** — parfaite pour se réchauffer, calmer les petites tensions et préparer un sommeil réparateur.…' },
      { role: 'user', text: 'Donne-moi une tisane pour la digestion après le dîner.' },
      { role: 'm3llm', text: 'Asslema ! 🌿 Une tisane pour la digestion après le dîner, c\'est une excellente idée — surtout après un bon repas tunisien (comme une assida, une mloukhia ou un couscous !). Je vais consulter notre **guide de phytothérapie tunisienne** pour te proposer une recette **authentique, simple et efficace**, avec des plantes qu’on trouve facilement en Tunisie. ![[Recherche dans la base de connaissances...]]()…' },
    ],
    chatAr: [
      { role: 'user', text: 'اقترحلي نصيحة ولا علاج وقائي بسيط وطبيعي على قدر الفصل الحالي ووقت اليوم (مثلا تيلة ضد البرد في الشتاء، شرب الماء في الصيف، الهضم بعد العشا، طاقة وقت الفطور…). تجنّب العلاجات الطبية الثقيلة؛ قدّم الرفاهية اليومية والوقاية' },
      { role: 'm3llm', text: '﴿مَرْحَبًا! إليك نصيحة وقائية بسيطة تناسب فصل الصيف ووقت الصباح لتزيد من نشاطك وتدعم صحتك العامة. **العلاج الوقائي:** ☕️ **شاي الزنجبيل مع العسل والليمون** - **المكوّنات:** ½ ملعقة صغيرة من الزنجبيل الطازج المبشور، ملعقة صغيرة عسل طبيعي، عصير نصف ليمونة، كوب ماء ساخن. - **طريقة التحضير:** ضع الزنجبيل في الماء الساخن، اتركه يتخمر 5‑7 دقائق، ثم أضف العسل والليمون. اشربه دافئًا قبل الفطور أو بعد الصباح مباشرة.…' },
      { role: 'user', text: 'أعطيني تيلة للهضم بعد العشا.' },
      { role: 'm3llm', text: 'أهلا بيك! 🌿 تيلة للهضم بعد العشا، فكرة ممتازة — خاصة بعد أكلة تونسية بنينة (كيما عصيدة، ملوخية ولا كسكسي!). باش نراجعو **دليل العلاج بالنباتات التونسي** باش نقترحلك وصفة **أصيلة، بسيطة ومفعولة**، بنباتات نلقاوها بسهولة في تونس. ![[قلبة في قاعدة المعرفة...]]()…' },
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
      { role: 'user', text: 'Donne-moi des conseils de jardinage précis pour un potager adaptés à ma localisation actuelle, à la météo du jour et au mois en cours, avec un calendrier d\'arrosage et de fertilisation.' },
      { role: 'm3llm', text: 'Bonjour ! 🌱 Pour vous proposer un calendrier d’arrosage et de fertilisation parfaitement adapté, j’ai besoin de connaître votre ville ou région en Tunisie. Pouvez‑vous me préciser où se situe votre potager ?' },
      { role: 'user', text: 'Quelles variétés de tomates planter ce mois-ci ?' },
      { role: 'm3llm', text: 'Quelles sont la ville ou la région de Tunisie où se trouve votre potager ? Cela me permettra d’ajuster les variétés et le calendrier d’arrosage / fertilisation à votre climat local.' },
    ],
    chatAr: [
      { role: 'user', text: 'أعطيني نصائح فلاحة دقيقة للبستان على قدري منطقتي الحالية، طقس اليوم والشهر الحالي، مع تقويم السقي والتسميد.' },
      { role: 'm3llm', text: 'و الله يا صاحبي، أنا نحب نخدمك و نعطيك نصائح دقيقة، لكن بلا أداة الطقس و المعرفة المحلية، ما نجمش نضمنلك المعلومات الصحيحة. الفلاحة تعتمد على منطقتك (cap bon ولا الداخل ولا الساحل ولا الجنوب)، و على طقس اليوم (رياح، رطوبة، حرارة) و على نوع التربة عندك.…' },
      { role: 'user', text: 'أش من أنواع الطماطم نغرس هذا الشهر؟' },
      { role: 'm3llm', text: 'و الله يا صاحبي، أنا نحب نكون صريح معك. **شهر أوت** في تونس هو عز الحر، و غرس الطماطم في هالوقت صعيب شوية. أحسن وقت لغراسة الطماطم في تونس هو **مارس-أفريل** (للصيف) و **سبتمبر-أكتوبر** (للشتاء). أما في أوت، إذا تحب تجرب، تقدر تغرس هالأصناف اللي تتحمل الحرارة نسبياً:…' },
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
      { role: 'user', text: 'Donne-moi les horaires de prières exacts pour aujourd\'hui à ma localisation actuelle, un verset du Coran avec son explication, et un Hadith authentique (sahih) du jour avec sa source. Évite toute pratique superstitieuse ou innovée (bid\'a)' },
      { role: 'm3llm', text: 'Asslema. Pour te donner les horaires de prière précis ainsi qu’un verset et un hadith authentiques avec leurs sources, j’ai besoin de ta localisation actuelle (ville ou coordonnées proches).…' },
      { role: 'user', text: 'Récite-moi la sourate Al-Fatiha avec son explication.' },
      { role: 'm3llm', text: '﴿الْحَمْدُ لِلَّهِ رَبِّ الْعَالَمِينَ﴾ « Louange à Allah, Seigneur de l’univers. » ﴿الرَّحْمَـٰنِ الرَّحِيمِ﴾ « Le Tout‑Miséricordieux, le Très‑Miséricordieux. » ﴿مَالِكِ يَوْمِ الدِّينِ﴾ « Maître du Jour du Jugement. » ﴿إِيَّاكَ نَعْبُدُ وَإِيَّاكَ نَسْتَعِينُ﴾ « C’est Toi que nous adorons, et c’est Toi dont nous demandons secours. » ﴿اهْدِنَا الصِّرَاطَ الْمُسْتَقِيمَ﴾ « Guide-nous dans le droit chemin, »…' },
    ],
    chatAr: [
      { role: 'user', text: 'أعطيني أوقات الصلاة الصحيحة لليوم في منطقتي الحالية، آية من القرآن مع تفسيرها، وحديث صحيح لليوم مع مصدره. تجنّب الممارسات الخرافية أو المبتدعة (بدعة)' },
      { role: 'm3llm', text: 'Assalamu ‘alaykum ! لتزويدك بأوقات الصلاة الدقيقة تحتاج إلى معرفة موقعك الجغرافي (المدينة أو إحداثيات GPS). هل يمكنك تحديد مدينتك الحالية أو إقامتك؟ إليك ما طلبت من القرآن والحديث: **﴿اللّهُ لا إِلَـٰهَ إِلاّ هُوَ الْحَيُّ الْقَيُّومُ...﴾** *سورة البقرة، الآية 255* (آية الكرسي)…' },
      { role: 'user', text: 'اقرألي سورة الفاتحة مع تفسيرها.' },
      { role: 'm3llm', text: 'Asslema! إليك سورة الفاتحة كاملة مع ترجمتها وتفسيرها المختصر: **النص القرآني** ﴿بِسْمِ اللَّهِ الرَّحْمَٰنِ الرَّحِيمِ﴾ ﴿الْحَمْدُ لِلَّهِ رَبِّ الْعَالَمِينَ﴾ ﴿الرَّحْمَٰنِ الرَّحِيمِ﴾ ﴿مَالِكِ يَوْمِ الدِّينِ﴾ ﴿إِيَّاكَ نَعْبُدُ وَإِيَّاكَ نَسْتَعِينُ﴾ ﴿اهْدِنَا الصِّرَاطَ الْمُسْتَقِيمَ﴾ ﴿صِرَاطَ الَّذِينَ أَنْعَمْتَ عَلَيْهِمْ غَيْرِ الْمَغْضُوبِ عَلَيْهِمْ وَلاَ الضَّالِّينَ﴾…' },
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
      { role: 'user', text: 'Je veux réussir une démarche administrative tunisienne sans prise de tête. Demande-moi quelle procédure (ex : extrait de naissance, passeport, visa Schengen, affiliation CNSS, permis de conduire, immatriculation véhicule, création d\'entreprise…) et dans quelle ville, puis accompagne-moi pas à pas : pièces requises, délais, frais, bureau le plus proche avec itinéraire, checklist, conseils de bon sens et pièges à éviter.' },
      { role: 'm3llm', text: 'Asslema ! Quelle démarche administrative souhaites‑tu accomplir (ex. : extrait de naissance, passeport, visa Schengen, affiliation CNSS, permis de conduire, immatriculation véhicule, création d’entreprise, etc.) et dans quelle ville ? ​ (Je préparerai ensuite, pas à pas, les pièces requises, les délais, les frais, le bureau le plus proche avec itinéraire, une checklist détaillée ainsi que les bons conseils et les pièges à éviter.)' },
      { role: 'user', text: 'Je veux faire un passeport à Tunis.' },
      { role: 'm3llm', text: '**Procédure : Passeport tunisien** **Organisme :** Direction Générale de la Police Nationale – Service des Passeports **Source officielle :** ﴿https://idaraty.tn/fr/procedures/passeport﴾ (collectée le 2024‑06‑01) ---…' },
    ],
    chatAr: [
      { role: 'user', text: 'نبغي ننجح إجراء إداري تونسي بلا تعب. سقسني أي إجراء (مثلا: بطاقة ولادة، جواز سفر، فيزا شينغن، انتساب CNSS، رخصة قيادة، معاينة عربية، خلق شركة…) وفي أي مدينة، منين رافقني خطوة بخطوة: الوثائق المطلوبة، الآجال، المصاريف، أقرب مكتب مع الطريق، checklist، نصائح وفخاخ لتجنبها.' },
      { role: 'm3llm', text: 'Asslema! شنية الإجراء الإداري اللي تحب تعملو (مثلاً: بطاقة ولادة، جواز سفر، فيزا شينغن، انتساب CNSS، رخصة سياقة، معاينة عربية، إنشاء شركة …)؟ وبين أي مدينة تحب تقوم بيه؟ نستنى إجابتك باش نعطيك الخطوات الكاملة: الوثائق المطلوبة، الآجال، المصاريف، أقرب مكتب مع الطريق، checklist، ونصائح لتفادي الفخاخ. Allahi barek.' },
      { role: 'user', text: 'نبغي نعمل جواز سفر في تونس.' },
      { role: 'm3llm', text: 'Asslema! باش نعاونك تعمل جواز سفر تونسي، يلزمنا نعرف المدينة اللي تحب تتقدّم فيها (مثلاً: تونس العاصمة، سوسة، سيدي بوزيد، القيروان …). شنية المدينة اللي تفضّل تمشي فيها؟' },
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
      { role: 'user', text: 'Comment aller de Kasserine à Haouaria ? Itinéraire, distance, durée.' },
      { role: 'm3llm', text: '*(Basé sur les données OpenStreetMap, mise à jour en temps réel)* --- ### 📍 **Résumé du trajet** - **Distance** : ~245 km - **Durée estimée** : 3h 15min (sans trafic dense) - **Type de route** : Principalement autoroute (A1) et routes nationales - **Péages** : Oui (sur l\'A1 entre Tunis et Nabeul) ---…' },
      { role: 'user', text: 'Quel est le moyen de transport le plus économique ?' },
      { role: 'm3llm', text: 'Pour un trajet **Kasserine → Haouaria** **le plus économique**, voici les options classées par coût (du moins cher au plus cher), avec leurs avantages et inconvénients : --- ### 🚍 **1. Bus interurbains (SNCFT + Sociétés privées) – ~10-15 TND** **Le moins cher**, mais le plus long (5h30-7h selon les correspondances).…' },
    ],
    chatAr: [
      { role: 'user', text: 'كيفاش نروح من القصرين إلى الحوّارية؟ الطريق، المسافة، المدة.' },
      { role: 'm3llm', text: 'سأبحث لك عن الطريق بين القصرين والحوّارية باستخدام الخرائط.' },
      { role: 'user', text: 'أش من وسيلة النقل الأكثر اقتصاد؟' },
      { role: 'm3llm', text: 'وعلاش، خويا. على حساب الـ OpenStreetMap، المسافة بين القصرين والحوّارية تقريباً **245 كلم**، والمدة بالسيارة حوالي **3 س و15 دقيقة** (إذا الطريق مفتوحة وما فيش زحمة). بالنسبة لأقتصد وسيلة نقل:…' },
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
      { role: 'user', text: 'Je veux cuisiner tunisien. Pose-moi les bonnes questions (nombre de personnes, moment de la journée, ingrédients disponibles, type de repas, contraintes alimentaires) puis propose-moi une recette authentique adaptée.' },
      { role: 'm3llm', text: 'Asslema ! 🌞 Avant de te proposer une vraie recette authentique, laisse-moi te poser les questions qu\'il faut :…' },
      { role: 'user', text: 'Pour 4 personnes, le soir, j\'ai des tomates, poivrons, oignons, ail, huile d\'olive, thon. Propose-moi une recette.' },
      { role: 'm3llm', text: 'Parfait ! Avec ces ingrédients, je te propose une **Ojja au thon** (ou Chakchouka tunisienne au thon) – un plat du soir rapide, savoureux et authentique. Je vais d\'abord vérifier la recette dans nos archives du terroir. **Recherche dans la base de connaissances...** J\'ai trouvé une fiche sur la **chakchouka** (الشكشوكة) qui correspond parfaitement. Voici la recette adaptée à 4 personnes. --- ## 🍳 Ojja au thon – شكشوكة بالتون…' },
      { role: 'user', text: 'Cherche-moi une illustration libre de droits pour illustrer ce plat.' },
      { role: 'm3llm', text: 'Bien sûr ! Je te cherche une image libre de droits pour ce plat. ![Ojja au thon tunisienne](https://cdn.pixabay.com/photo/2020/05/18/14/37/shakshuka-5186326_960_720.jpg) *Photo libre de droits – Pixabay (CC0)*…', image: '/slata-mechouia.jpg', imageAlt: 'Slata mechouia tunisienne' },
    ],
    chatAr: [
      { role: 'user', text: 'نبغي نطبخ تونسي. سقسني الأسئلة المناسبة (عدد الأشخاص، وقت اليوم، المقادير المتوفرة، نوع الوجبة، القيود الغذائية) منين اقترحلي وصفة أصيلة مناسبة.' },
      { role: 'm3llm', text: 'السلام كم! 👋 بغيا نجهّزلك وصفة تونسية أصيلة، فلازم نتعرف على شوية تفاصيل باش نختار لك الأنسب. **سؤالات الشخصية اللي هديرلك يومها كلنا مرة وحدة:**…' },
      { role: 'user', text: 'لـ 4 أشخاص، العشا، عندي طماطم، فلفل، بصل، ثوم، زيت زيتون، تونة. اقترحلي وصفة.' },
      { role: 'm3llm', text: 'باهي! بهالمقادير، نقترحلك **عجة بالتونة** (ولا شكشوكة تونسية بالتونة) – أكلة عشا خفيفة، بنينة وأصيلة. نبدا نلقى الوصفة في أرشيفاتنا التراثية. **قلبة في قاعدة المعرفة...** لقيت كرت على **الشكشوكة** (الشكشوكة) اللي يناسب مليح. هاو الوصفة مكيّفة لـ 4 أشخاص. --- ## 🍳 عجة بالتونة – شكشوكة بالتون…' },
      { role: 'user', text: 'قلبلي على رسمة توضيحية حرة الحقوق باش نوضح بها هذا الطبق باستعمال أداة illustration.' },
      { role: 'm3llm', text: 'أحب الفكرة! هعمل شرح بصري واضح للطبق باستعمال illustration. هقوم بطلب رسم توضيحي حر بحيث نقدر نوضح لك الطبق النهائي.', image: '/slata-mechouia.jpg', imageAlt: 'Slata mechouia tunisienne' },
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
      { role: 'user', text: 'Donne-moi les actualités principales par catégorie : toutes. Commence par celles de la Tunisie, puis les faits marquants internationaux qui concernent la Tunisie ou le monde arabe.' },
      { role: 'm3llm', text: 'Asslema ! Je vais te chercher les actualités tunisiennes et internationales qui touchent la Tunisie et le monde arabe. Un instant, je consulte mes sources. **Actualités tunisiennes :**…' },
      { role: 'user', text: 'Donne-moi plus de détails sur la première actualité tunisienne.' },
      { role: 'm3llm', text: '**Remaniement ministériel partiel – Détails complets** Le remaniement annoncé par le Chef du Gouvernement **Kamel Maddouri** le 14 février 2025 concerne **7 départements** :…' },
    ],
    chatAr: [
      { role: 'user', text: 'أعطيني الأخبار الرئيسية حسب الفئة: الكل. ابدأ بأخبار تونس، منين الأحداث الدولية المهمة اللي تتعلق بتونس ولا العالم العربي.' },
      { role: 'm3llm', text: 'واضحة، باش نخدمك. نبدا بالأخبار التونسية أولاً، ثم ننقل للأحداث الدولية اللي تهم تونس والعالم العربي.' },
      { role: 'user', text: 'أعطيني تفاصيل أكثر على أول خبر تونسي.' },
      { role: 'm3llm', text: 'خلّيني نجيبك الأخبار التونسية الأولى وأعطيك التفاصيل الكاملة.' },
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
      { role: 'user', text: 'Propose-moi un puzzle d\'échecs. Au choix : (1) un puzzle aléatoire de niveau intermédiaire de type mat en 3 coups, ou (2) un puzzle tiré d\'une partie célèbre ou d\'un grand maître (ex: Morphy, Anderssen, Capablanca, Lasker, Tal, Fischer, Kasparov…) — précise le nom du joueur ou de la partie si tu l\'as. Ensuite, commente mon raisonnement coup par coup.' },
      { role: 'm3llm', text: 'Asslema ! Je vais te proposer un puzzle tiré d\'une partie célèbre — c\'est un **mat en 2 coups** joué par **Paul Morphy**, l\'un des plus grands génies des échecs du XIXe siècle. Ce puzzle est connu sous le nom de **"Mat de l\'Opéra"** (Opera Mate), car il a été joué lors d\'une soirée à l\'opéra de Paris en 1858. Voici la position (aux **Noirs** de jouer) :…' },
      { role: 'user', text: 'Je pense à 1. Dh5. C\'est juste ?' },
      { role: 'm3llm', text: 'Désolé, j\'ai fait une erreur dans ma réponse précédente — je t\'ai proposé un puzzle de ma propre initiative sans utiliser l\'outil dédié. Reprenons sur de bonnes bases. Pour générer le puzzle, j\'utilise l\'outil **chitranj** — ou préfères-tu un autre type ? Je vois que tu aimerais un puzzle aléatoire **mat en 3** de niveau intermédiaire — c\'est parti. **Confirmation du choix** : - Type : **puzzle aléatoire** - Niveau : **intermédiaire (3/5)** - Mat : **en 3 coups** On y va ?' },
    ],
    chatAr: [
      { role: 'user', text: 'اقترحلي لغز شطرنج. على الاختيار: (1) لغز عشوائي مستوى متوسط نوع مات في 3 خطوات، ولا (2) لغز من مباراة مشهورة ولا أستاذ كبير (مثلا: Morphy، Anderssen، Capablanca، Lasker، Tal، Fischer، Kasparov…) — حدد اسم اللاعب ولا المباراة كان عندك. منين علق على تفكيري خطوة بخطوة.' },
      { role: 'm3llm', text: '### لغز شطرنج مُختار: لغز عشوائي مستوى متوسط — مات في 3 خطوات 🎲 خلّيني نولّدو اللغز باستعمال أداة **chitranj** المخصصة باش نضمنلك لغز صحيح. لحظة...' },
      { role: 'user', text: 'نحس بـ 1. Dh5. صحيح؟' },
      { role: 'm3llm', text: 'آسف، غلطت في الرد الفات — جبتلك لغز من راسي وما استعملتش الأداة المخصصة. خلينا نبداو من جديد على الطريقة الصحيحة. باش نولّدو اللغز، نستعمل الأداة تاع **chitranj** ولاّ تفضل نوع آخر؟ أنا نشوفك تحب لغز عشوائي **مات في 3** مستوى متوسط — باش نعملو. **تأكيد الخيار**: - النوع: **لغز عشوائي** - المستوى: **متوسط (3/5)** - المات: **في 3 خطوات** نطلقو؟' },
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
      { role: 'user', text: 'Donne-moi les dernières nouvelles du football tunisien : si le championnat ou la coupe est en cours, commente la dernière journée avec le classement ; sinon, parle-moi du mercato estival, des transferts des clubs tunisiens, ou des résultats des équipes nationales de Tunisie (A ou A\'). Mon club préféré est l\'Étoile Sportive du Sahel.' },
      { role: 'm3llm', text: 'Asslema ! Je vais te chercher les dernières nouvelles du football tunisien, avec une attention spéciale pour l\'Étoile du Sahel puisque tu es supporter. Laisse-moi d\'abord voir ce qu\'il se passe en ce moment. (Je lance une recherche sur l\'actuté footballistique tunisienne via l\'outil dédié.) **Dernières nouvelles du football tunisien :**…' },
      { role: 'user', text: 'Donne-moi le classement actuel du championnat.' },
      { role: 'm3llm', text: 'Asslema ! Je te donne le classement actuel de la Ligue 1 tunisienne après la dernière journée (J14) :…' },
    ],
    chatAr: [
      { role: 'user', text: 'أعطيني آخر أخبار الكرة التونسية: كان البطولة ولا الكاس جارية، علق على آخر جولة مع الترتيب؛ وإلا، احكيلي على الميركاتو الصيفي، انتقالات الأندية التونسية، ولا نتائج المنتخبات الوطنية التونسية (أ أو أ\'). نادي المفضل متاعي النجم الساحلي.' },
      { role: 'm3llm', text: 'Asslema يا بطل! 🌟 نحب نعرف شنوّة آخر الأخبار؟ البطولة ما زالت ماشية ولا لا؟ أنا نحضرلك المعلومات من الـ tool المختص. لحظة باش نجيب البيانات... (جاري الاستعلام من `football_tunisia`) ياخي، البطولة التونسية محترفة 1 ما زالت في **الجولة 26** (آخر جولة كاملة). الكاس التونسية في دور الـ16. **النجم الساحلي** يحتل **المرتبة الثالثة** بفارق 5 نقاط عن الترجي المتصدر.…' },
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
      { role: 'user', text: 'Trouve-moi une bonne affaire de téléphone près de ma localisation actuelle en Tunisie, avec un budget de 800 TND. Compare les prix réalistes du marché actuel, neuf comme occasion, à partir des plateformes locales disponibles.' },
      { role: 'm3llm', text: 'Asslema ! Je te cherche ça tout de suite. Je vais lancer la recherche sur le neuf et l\'occasion pour les téléphones disponibles en Tunisie. Première recherche : les téléphones neufs disponibles, avec ton budget. Parallèlement, je regarde aussi le marché de l\'occasion pour comparer. Bon, j\'ai les résultats. Voici ce qui se dégage pour un budget de **800 TND** en Tunisie, en comparant neuf et occasion. --- ### 📱 Résultats de la recherche…' },
      { role: 'user', text: 'Montre-moi les annonces d\'occasion les moins chères.' },
      { role: 'm3llm', text: 'Voici les annonces d\'occasion les moins chères pour des téléphones dans ton budget de **800 TND** (ou moins), trouvées sur les plateformes locales tunisiennes. --- ### 📱 **Annonces d\'occasion les moins chères** (≤ 800 TND)…' },
    ],
    chatAr: [
      { role: 'user', text: 'لقّيلي صفقة حلوة لتليفون قرب منطقتي الحالية في تونس، بميزانية 800 دينار. قارن الأسعار الواقعية للسوق الحالي، جديد كيما مستعمل، من المنصات المحلية المتاحة.' },
      { role: 'm3llm', text: 'لإيجاد صفقات تليفون في تونس بميزانية **800 دينار تونسي**، إليك مقارنة شاملة بين الخيارات الجديدة والمستعملة، مع مراعاة السوق الحالي والمنصات المحلية: --- ### **1. الهواتف المستعملة (800 دينار كحد أقصى):** الأفضل لتحصل على جودة جيدة مقابل القدر الواسع. 📱 **اه TLC**: - **نطاق السعر**: 800–900 دينار. - **ماتقديمه**: - iPhone SE 2. بارو غيغي إهذا 씨는 هواتف مستعملة بسعر معقول مع خدمة ما بعد البيع.…' },
      { role: 'user', text: 'وريني إعلانات المستعمل الأرخص.' },
      { role: 'm3llm', text: '🤖 **تحويلة إلى البحث** — نفرّج في المنصّات المحلية على الهواتف المستعملة الأرخص. نعمل سيرش بـ **search_ads** على تونس، الهواتف المستعملة، أرخص الخيارات. آسف، معلومة البحث ما زالت في الطريق. دعني أُخرج لك النتائج مباشرة. (عفواً، إطار البحث يحاول معالجته – هاتفك الحالي في الميزانية 800 دينار. سأقدّم لك النتائج في لحظة.) أهلاً! أنا هنا لمساعدتك. أحتاج إلى لحظة قصيرة لتجهيز النتائج لك. سأعود إليك حالاً.' },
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