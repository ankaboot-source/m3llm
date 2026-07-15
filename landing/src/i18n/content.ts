import type { Lang } from './ui';

export const content: Record<Lang, Record<string, string>> = {
  fr: {
    // Meta
    title: 'm3llm — votre assistant tunisien',
    // Hero
    motto: 'À votre service, exclusivement !',
    inputPlaceholder: 'Vas-y, je peux t\u2019aider ?',
    ctaPrimary: 'Créer un compte',
    ctaSecondary: 'Se connecter',
    // Value props (anti-ChatGPT narrative)
    pillar1Title: 'Aucun alignement US',
    pillar1Desc: 'Pas de politique étrangère américaine. Pas de collaboration avec l\u2019industrie de l\u2019armement US. Vos valeurs restent les vôtres.',
    pillar2Title: 'Hébergé en Tunisie',
    pillar2Desc: 'Conçu et opéré par des Tunisiens, sur des serveurs tunisiens. Vos données ne quittent pas le pays.',
    pillar3Title: 'Outils réels, savoir réel',
    pillar3Desc: 'Des outils qui font le travail : recherche scientifique, CV en PDF, nouvelles, jardinage, coach d\u2019apprentissage. Pas du blabla.',
    // Capabilities
    capabilitiesHeading: 'Ce que m3llm sait faire',
    capabilitiesSubheading: 'Chaque capacité est un vrai outil, pas une démo. Cliquez pour voir le détail.',
    metaFree: 'Gratuit',
    metaDialect: 'En arabe tunisien',
    // Prompt grid
    promptHeading: 'Essayez maintenant',
    cardHint: 'Inscrivez-vous pour essayer',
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
    footerCopyright: '© 2026 m3llm — un produit ankaboot.io',
    // Legal modal bodies
    termsBody: `m3llm est édité par ankaboot.io.

En utilisant m3llm, vous acceptez les présentes conditions.

m3llm est un assistant tunisien, conçu et opéré depuis la Tunisie. Les services sont destinés à un usage personnel et légal. Vous vous engagez à ne pas utiliser m3llm à des fins illégales ou nuisibles.

Pendant une période transitoire, m3llm peut recourir à des fournisseurs de modèles d'intelligence artificielle tiers, sélectionnés à la main parmi les options les plus sûres, dans le respect d'une politique stricte de non-utilisation des GAFAM (Google, Apple, Facebook/Meta, Amazon, Microsoft).

m3llm est fourni « tel quel », sans garantie d'exactitude absolue. ankaboot.io ne saurait être tenu responsable des conséquences liées à l'utilisation des réponses fournies.

Pour toute question : aslema@m3llm.cafe`,
    privacyBody: `m3llm est édité par ankaboot.io.

Vos données sont traitées conformément à la Loi organique n° 2004-63 du 27 juillet 2004 relative à la protection des données à caractère personnel, sous le contrôle de l'Instance Nationale de Protection des Données à Caractère Personnel (INPDP).

Ce que nous collectons : uniquement ce qui est nécessaire pour personnaliser votre expérience — votre nom, vos préférences, votre langue. Rien de plus.

Ce que nous ne faisons pas :
- Nous ne vendons pas vos données.
- Nous ne les partageons pas avec des tiers.
- Vos données sont hébergées en Tunisie et ne quittent pas le pays.

Pendant une période transitoire, les requêtes peuvent être traitées par des fournisseurs de modèles tiers, sélectionnés à la main parmi les options les plus sûres, dans le respect d'une politique stricte de non-utilisation des GAFAM (Google, Apple, Facebook/Meta, Amazon, Microsoft).

Vos droits : accès, rectification, suppression, opposition. Pour exercer ces droits : aslema@m3llm.cafe

En cas de litige, vous pouvez saisir l'INPDP (https://www.inpdp.tn).`,
    // Language picker
    langSwitchTo: '3arbi tounsi',
    langCurrent: 'français',
  },
  ar: {
    // Meta
    title: 'm3llm — مساعدك التونسي',
    // Hero
    motto: 'في خدمتك، فقط!',
    inputPlaceholder: 'تفضّل، نجم نعاونك؟',
    ctaPrimary: 'إشترك الآن',
    ctaSecondary: 'تسجيل الدخول',
    // Value props (anti-ChatGPT narrative)
    pillar1Title: 'ما عندناش تأثير أمريكي',
    pillar1Desc: 'ما عندناش سياسة خارجية أمريكية. ما عندناش تعاون مع صناعة السلاح الأمريكية. قيمك تبقى قيمك.',
    pillar2Title: 'مخدّم في تونس',
    pillar2Desc: 'يصنعو تونسيين و يخدم في تونس على سيرفرات تونسية. معلوماتك ما تخرجش من البلاد.',
    pillar3Title: 'أدوات حقيقية، معرفة حقيقية',
    pillar3Desc: 'أدوات تخدم خدمة حقيقية: بحث علمي، CV في PDF، أخبار، فلاحة، كوتش تعليم. ماشي كلام فارغ.',
    // Capabilities
    capabilitiesHeading: 'وش ينعرف يعمل m3llm',
    capabilitiesSubheading: 'كل قدرة هي أداة حقيقية، ماشي ديمو. انقر باش تشوف التفاصيل.',
    metaFree: 'مجاني',
    metaDialect: 'بالعربية التونسية',
    // Prompt grid
    promptHeading: 'جرّب الآن',
    cardHint: 'إشترك باش تجرب',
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
    footerCopyright: '© 2026 m3llm — منتج ankaboot.io',
    // Legal modal bodies
    termsBody: `m3llm منتج ankaboot.io.

وقت تستعمل m3llm، توافق على الشروط هاذي.

m3llm هو مساعد تونسي، مصنوع و مخدّم في تونس. الخدمات مخصّصة لاستعمال شخصي و قانوني. تلتزم ما تستعملش m3llm لغايات غير قانونية أو ضارّة.

في فترة انتقالية، m3llm ينجم يستعمل مزوّدين خارجيين لنماذج الذكاء الاصطناعي، مختارين يدويّا من بين أنجح الخيارات، مع سياسة صارمة بعدم استعمال GAFAM (Google، Apple، Facebook/Meta، Amazon، Microsoft).

m3llm يتعطى «كيما هو»، بلا ضمان دقّة مطلقة. ankaboot.io ما يتسمّش مسؤول على النتائج المتعلّقة باستعمال الجوايب.

أي سؤال: aslema@m3llm.cafe`,
    privacyBody: `m3llm منتج ankaboot.io.

معلوماتك تتعامل وفق القانون العضوي رقم 2004-63 المؤرخ في 27 جويلية 2004 المتعلق بحماية المعطيات ذات الطابع الشخصي، تحت إشراف الهيئة الوطنية لحماية المعطيات ذات الطابع الشخصي (INPDP).

وش نجمّعو: برك اللي لازم باش نكيّفو تجربتك — إسمك، تفضيلاتك، لغتك. ما نزيدوش.

وش ما نعملوش:
- ما نبيعوش معلوماتك.
- ما نقاسموهاش مع أحد.
- معلوماتك مخدّمة في تونس و ما تخرجش من البلاد.

في فترة انتقالية، الطلبات ينجم يتكلّف بيها مزوّدين خارجيين لنماذج الذكاء الاصطناعي، مختارين يدويّا من بين أنجح الخيارات، مع سياسة صارمة بعدم استعمال GAFAM (Google، Apple، Facebook/Meta، Amazon، Microsoft).

حقوقك: الوصول، التصحيح، الحذف، المعارضة. باش تمارسهم: aslema@m3llm.cafe

في حالة نزاع، تنجم تتّصل بـ INPDP (https://www.inpdp.tn).`,
    // Language picker
    langSwitchTo: 'français',
    langCurrent: '3arbi tounsi',
  },
};

// Capabilities with rich storytelling: each has a narrative, use cases, and value.
// Weather removed. Flashcards renamed to Coach.
export const capabilities: {
  emoji: string;
  titleFr: string;
  titleAr: string;
  storyFr: string;
  storyAr: string;
  usecasesFr: string[];
  usecasesAr: string[];
  valueFr: string;
  valueAr: string;
}[] = [
  {
    emoji: '🔬',
    titleFr: 'Recherche scientifique',
    titleAr: 'بحث علمي',
    storyFr: 'Cherchez les articles les plus récents sur n\u2019importe quel sujet, téléchargez les PDF, obtenez des résumés. m3llm interroge OpenAlex, arXiv, Semantic Scholar et PubMed en une seule requête.',
    storyAr: 'بحث على أحدث المقالات في أي موضوع، حمّل الـ PDF، خوذ ملخصات. m3llm يسقسي OpenAlex و arXiv و Semantic Scholar و PubMed في طلب واحد.',
    usecasesFr: ['Recherche bibliographique pour thèse/mémoire', 'Veille scientifique sur un domaine', 'Téléchargement de PDF via miroir Sci-Hub'],
    usecasesAr: ['بحث ببليوغرافي للرسائل و المذكرات', 'متابعة علمية في مجال', 'تحميل PDF عبر مرآة Sci-Hub'],
    valueFr: 'Accès au savoir mondial, gratuitement, en tunisien.',
    valueAr: 'ولوج للمعرفة العالمية، مجانا، بالتونسي.',
  },
  {
    emoji: '🌱',
    titleFr: 'Jardinage & agriculture',
    titleAr: 'فلاحة و بستنة',
    storyFr: 'Des conseils de culture adaptés au climat tunisien, aux saisons locales et aux variétés régionales. m3llm croise les données botaniques (Trefle) avec la météo (Open-Meteo) pour vous dire quoi planter, quand et comment.',
    storyAr: 'نصائح زراعة مبنية على مناخ تونس، المواسم المحلية و الأصناف الجهوية. m3llm يدمج المعطيات النباتية (Trefle) مع الطقس (Open-Meteo) باش يقلك شنوة تزرع، إمتى و كيفاه.',
    usecasesFr: ['Calendrier de plantation par région', 'Diagnostic de maladies des plantes', 'Conseils d\u2019arrosage selon la météo'],
    usecasesAr: ['أجندة زراعة حسب الجهة', 'تشخيص أمراض النباتات', 'نصائح السقي حسب الطقس'],
    valueFr: 'Une agriculture locale, informée et durable.',
    valueAr: 'فلاحة محلية، مطلوعة و مستدامة.',
  },
  {
    emoji: '📝',
    titleFr: 'Emploi & carrière',
    titleAr: 'خدمة و مسار مهني',
    storyFr: 'Générez un CV professionnel en PDF et une lettre de motivation en DOCX, prêts à envoyer. m3llm cherche aussi les offres d\u2019emploi sur les sites tunisiens et vous aide à préparer les entretiens.',
    storyAr: 'أنتج CV احترافي في PDF و خطاب ترشّح في DOCX، جاهزين للإرسال. m3llm يقلّب أيضا عروض الشغل في المواقع التونسية و يعاونك تحضّر للمقابلات.',
    usecasesFr: ['CV en PDF + lettre en DOCX', 'Recherche d\u2019offres sur sites tunisiens', 'Simulation d\u2019entretien d\u2019embauche'],
    usecasesAr: ['CV في PDF + خطاب في DOCX', 'بحث على عروض في مواقع تونسية', 'محاكاة مقابلة شغل'],
    valueFr: 'Votre candidature se démarque, sans payer un coach.',
    valueAr: 'ترشّحك يبان، بلا ما تخلص كوتش.',
  },
  {
    emoji: '📰',
    titleFr: 'Actualités',
    titleAr: 'أخبار',
    storyFr: 'Toutes les nouvelles de Tunisie et du monde, agrégées depuis les sources RSS et les sites locaux, classées par catégorie. m3llm résume et contextualise, il ne se contente pas de copier des titres.',
    storyAr: 'كل الأخبار من تونس و العالم، مجمعة من مصادر RSS و المواقع المحلية، مصنفة حسب الباب. m3llm يلخّص و يحط في السياق، ما ينسخش العناوين برك.',
    usecasesFr: ['Briefing matinal personnalisé', 'Suivi d\u2019un sujet spécifique', 'Comparaison des sources'],
    usecasesAr: ['بريفينغ الصباح مخصص', 'متابعة موضوع معين', 'مقارنة المصادر'],
    valueFr: 'L\u2019information qui compte, sans le bruit.',
    valueAr: 'المعلومة اللي تعني، بلا ضجيج.',
  },
  {
    emoji: '🎓',
    titleFr: 'Coach d\u2019apprentissage',
    titleAr: 'كوتش تعليم',
    storyFr: 'Un coach qui vous apprend progressivement tout ce que vous voulez, avec évaluation et mémoire de vos progrès. m3llm crée des sessions de flashcards interactives, teste vos connaissances et adapte la difficulté à votre niveau.',
    storyAr: 'كوتش يعلمك بالتدريج كل اللي تحب، مع تقييم و ذاكرة لتطورك. m3llm يصنع جلسات بطاقات تعليمية تفاعلية، يختبر معلوماتك و يكيف الصعوبة على مستواك.',
    usecasesFr: ['Révisions pour examens tunisiens', 'Apprentissage d\u2019une nouvelle compétence', 'Suivi de progression par thème'],
    usecasesAr: ['مراجعة للامتحانات التونسية', 'تعلم مهارة جديدة', 'متابعة التطور حسب الموضوع'],
    valueFr: 'Apprenez à votre rythme, retenez pour de bon.',
    valueAr: 'تعلّم على وترك، احفظ للباقي.',
  },
  {
    emoji: '📊',
    titleFr: 'Visuels & données',
    titleAr: 'رسوم و بيانات',
    storyFr: 'Transformez vos données en tableaux, graphiques, cartes de chaleur, frises chronologiques et organigrammes. m3llm génère du HTML interactif ou des graphiques Plotly, prêts à intégrer dans un rapport ou une présentation.',
    storyAr: 'حوّل معلوماتك لجداول، رسوم بيانية، خرائط حرارية، خطوط زمنية و مخططات. m3llm ينتج HTML تفاعلي أو رسوم Plotly، جاهزين للإدماج في تقرير أو عرض.',
    usecasesFr: ['Tableaux et graphiques pour rapports', 'Frises chronologiques d\u2019événements', 'Schémas et organigrammes'],
    usecasesAr: ['جداول و رسوم للتقارير', 'خطوط زمنية للأحداث', 'مخططات و رسوم تنظيمية'],
    valueFr: 'Vos idées, visualisées professionnellement.',
    valueAr: 'أفكارك، متجسدة بشكل احترافي.',
  },
  {
    emoji: '🕌',
    titleFr: 'Islam & spiritualité',
    titleAr: 'إسلام و روحانية',
    storyFr: 'Horaires de prière précis pour votre ville, citations du Coran et des Hadiths avec sources, audio du Coran en récitation. m3llm respecte les écoles juridiques et cite toujours ses sources.',
    storyAr: 'أوقات الصلاة الدقيقة لمدينتك، اقتباسات من القرآن و الحديث بالمصادر، صوت القرآن بالتلاوة. m3llm يحترم المذاهب و يذكر المصادر دائما.',
    usecasesFr: ['Horaires de prière par ville', 'Citations sourcées du Coran/Hadith', 'Audio du Coran en récitation'],
    usecasesAr: ['أوقات الصلاة حسب المدينة', 'اقتباسات بمصادر من القرآن/الحديث', 'صوت القرآن بالتلاوة'],
    valueFr: 'La spiritualité, avec rigueur et sources.',
    valueAr: 'الروحانية، بالدقة و المصادر.',
  },
  {
    emoji: '♟️',
    titleFr: 'Jeu d\u2019échecs',
    titleAr: 'لعب الشطرنج',
    storyFr: 'Jouez contre m3llm, qui utilise Stockfish pour vous offrir un adversaire à votre niveau. Puzzles, parties commentées, analyse de vos erreurs. Le moteur Sunfish sert de repli si Stockfish est indisponible.',
    storyAr: 'العب ضد m3llm، اللي يستعمل Stockfish باش يعطيك خصم على مستواك. ألغاز، أحزاب مشروحة، تحليل أخطائك. محرك Sunfish يخدم كبديل إذا ما كانش Stockfish.',
    usecasesFr: ['Partie contre Stockfish', 'Puzzles d\u2019échecs', 'Analyse de partie commentée'],
    usecasesAr: ['حزبة ضد Stockfish', 'ألغاز شطرنج', 'تحليل حزبة مشروحة'],
    valueFr: 'Progressez aux échecs, contre un vrai moteur.',
    valueAr: 'تطور في الشطرنج، ضد محرك حقيقي.',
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
    aFr: 'Oui, sur l\u2019essentiel. m3llm n\u2019est pas aligné sur la politique étrangère américaine et ne collabore pas avec l\u2019industrie de l\u2019armement US. Il est hébergé en Tunisie, conçu par des Tunisiens, et parle votre dialecte. Les outils sont réels et adaptés à votre quotidien.',
    aAr: 'إيه، في الجوهري. m3llm ما متأثرش بالسياسة الخارجية الأمريكية و ما يتعاونش مع صناعة السلاح الأمريكية. مخدّم في تونس، يصنعو تونسيين، و يهضر بدارجتك. الأدوات حقيقية و مبنية على يومك.',
  },
  {
    qFr: 'Mes données sont-elles en sécurité ?',
    qAr: 'هل معلوماتي آمنة؟',
    aFr: 'Vos données sont hébergées sur des serveurs en Tunisie. Elles ne quittent pas le pays. Vous pouvez supprimer votre compte et toutes vos données à tout moment.',
    aAr: 'معلوماتك مخدّمة على سيرفرات في تونس. ما تخرجش من البلاد. تقدر تحذف حسابك و كل معلوماتك في أي وقت.',
  },
  {
    qFr: 'm3llm parle-t-il vraiment tunisien ?',
    qAr: 'هل m3llm يهضر تونسي فعلا؟',
    aFr: 'Oui. m3llm comprend et répond en arabe tunisien (دارجة). Il connaît le contexte local : les villes, les institutions, la culture, les expressions. Pas besoin de traduire votre pensée en français ou en arabe standard.',
    aAr: 'إيه. m3llm يفهم و يجاوب بالعربية التونسية (دارجة). يعرف السياق المحلي: المدن، المؤسسات، الثقافة، التعبيرات. ما تلزمش تترجم فكرتك للفرنسية ولا العربية الفصحى.',
  },
  {
    qFr: 'Puis-je utiliser m3llm pour mon travail / mes études ?',
    qAr: 'هل نجم نستعمل m3llm لخدمتي/دراستي؟',
    aFr: 'Absolument. Étudiants, enseignants, professionnels, parents : m3llm a des outils concrets pour chaque besoin. Recherche scientifique, CV en PDF, révisions, actualités, jardinage, et plus.',
    aAr: 'أكيد. طلاب، أساتذة، مهنيين، أولياء: m3llm عندو أدوات ملموسة لكل حاجة. بحث علمي، CV في PDF، مراجعة، أخبار، فلاحة، و أكثر.',
  },
  {
    qFr: 'Qui est derrière m3llm ?',
    qAr: 'شكون ورا m3llm؟',
    aFr: 'm3llm est un produit d\u2019ankaboot.io, une initiative tunisienne. Le code source est open source et disponible sur GitHub (github.com/ankaboot-source). Pour toute question, écrivez-nous à aslema@m3llm.cafe.',
    aAr: 'm3llm منتج من ankaboot.io، مبادرة تونسية. الكود المصدري مفتوح و متوفر في GitHub (github.com/ankaboot-source). لأي سؤال، اكتبلنا في aslema@m3llm.cafe.',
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