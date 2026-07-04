-- Seed chitranj_themes with pedagogical ordering.
--
-- Run after the migration 20260704000001_chitranj_puzzles.sql.
-- Idempotent: uses ON CONFLICT (key) DO UPDATE.
-- Pedagogical ordering: from simplest tactical motifs to advanced mate patterns.
-- difficulty_floor = suggested minimum Elo where the theme becomes accessible.

INSERT INTO public.chitranj_themes (key, name_fr, name_ar, description_fr, description_ar, category, pedagogical_order, difficulty_floor)
VALUES
  -- Mate-in lengths (simplest, taught first)
  ('mateIn1', 'Mat en 1', 'كش ملك في خطوة واحدة', 'Trouver le coup qui donne échec et mat immédiatement.', 'ابحث عن الخطوة التي تعطي كش ملك فوراً.', 'mateIn', 10, 400),
  ('mateIn2', 'Mat en 2', 'كش ملك في خطوتين', 'Forcer le mat en deux coups (ton coup + réponse adverse + ton coup final).', 'إجبار الكش في خطوتين.', 'mateIn', 20, 600),
  ('mateIn3', 'Mat en 3', 'كش ملك في ثلاث خطوات', 'Combinaison de mat en trois coups.', 'تركيب الكش في ثلاث خطوات.', 'mateIn', 30, 800),
  ('mateIn4', 'Mat en 4', 'كش ملك في أربع خطوات', 'Mat en quatre coups, plus complexe.', 'كش ملك في أربع خطوات.', 'mateIn', 40, 1000),
  ('mateIn5', 'Mat en 5', 'كش ملك في خمس خطوات', 'Mat en cinq coups, calcul profond requis.', 'كش ملك في خمس خطوات.', 'mateIn', 50, 1200),

  -- Basic tactical motifs (foundational tactics)
  ('fork', 'Fourchette', 'الشوكة', 'Attaquer deux pièces simultanément avec une seule pièce.', 'مهاجمة قطعتين في نفس الوقت بقطعة واحدة.', 'tactical', 60, 600),
  ('pin', 'Clouage', 'التثبيت', 'Immobiliser une pièce qui ne peut bouger sans exposer une pièce plus valuable.', 'تثبيت قطعة لا يمكن تحريكها دون كشف قطعة أغلى.', 'tactical', 70, 700),
  ('skewer', 'Broche', 'السيخ', 'Attaquer une pièce qui, en bougeant, expose une pièce derrière elle.', 'مهاجمة قطعة تكشف ما خلفها عند تحركها.', 'tactical', 80, 700),
  ('discoveredAttack', 'Attaque à la découverte', 'الهجوم المكتشف', 'Bouger une pièce qui révèle une attaque d''une autre pièce.', 'تحريك قطعة يكشف هجوماً من قطعة أخرى.', 'tactical', 90, 900),
  ('discoveredCheck', 'Échec à la découverte', 'كشف ملك مكتشف', 'Attaque à la découverte qui donne échec.', 'هجوم مكتشف يعطي كش ملك.', 'tactical', 100, 900),
  ('doubleCheck', 'Échec double', 'كشف ملك مزدوج', 'Échec par deux pièces simultanément (le roi doit bouger).', 'كش ملك بقطعتين في نفس الوقت.', 'tactical', 110, 1000),
  ('hangingPiece', 'Pièce en prise', 'قطعة معلقة', 'Identifier et capturer une pièce non défendue.', 'تحديد وأخذ قطعة غير محمية.', 'tactical', 120, 500),
  ('capturingDefender', 'Prendre le défenseur', 'أخذ المدافع', 'Capturer la pièce qui défend une autre pièce.', 'أخذ القطعة التي تحمي قطعة أخرى.', 'tactical', 130, 800),

  -- Intermediate tactics
  ('deflection', 'Déviation', 'الانحراف', 'Forcer une pièce à quitter sa case défensive.', 'إجبار قطعة على مغادرة موقعها الدفاعي.', 'tactical', 140, 900),
  ('attraction', 'Attraction', 'الجذب', 'Attirer une pièce (souvent le roi) vers une case défavorable.', 'جذب قطعة (غالباً الملك) إلى خانة سيئة.', 'tactical', 150, 1000),
  ('interference', 'Interférence', 'التدخل', 'Bloquer une ligne de défense en interposant une pièce.', 'قطع خط الدفاع بإقحام قطعة.', 'tactical', 160, 1000),
  ('clearance', 'Dégagement', 'التخلي', 'Libérer une case ou une ligne pour une autre pièce.', 'تفريغ خانة أو خط لقطعة أخرى.', 'tactical', 170, 1000),
  ('intermezzo', 'Coup intermédiaire', 'الضربة المتوسطة', 'Jouer un coup intermédiaire avant le coup attendu.', 'لعب ضربة وسطية قبل الضربة المتوقعة.', 'tactical', 180, 1100),
  ('zugzwang', 'Zugzwang', 'تسوخفانغ', 'Forcer l''adversaire à jouer un coup qui empire sa position.', 'إجبار الخصم على لعب ضربة تزيد موقعه سوءاً.', 'tactical', 190, 1200),
  ('quietMove', 'Coup silencieux', 'الضربة الهادئة', 'Un coup qui ne donne pas échec ni ne capture, mais prépare le mat.', 'ضربة هادئة تحضر الكش.', 'tactical', 200, 1100),
  ('sacrifice', 'Sacrifice', 'التضحية', 'Donner du matériel pour un avantage positionnel ou un mat.', 'التخلي عن مادة مقابل أفضلية أو كش.', 'tactical', 210, 1100),
  ('xRayAttack', 'Attaque en rayon X', 'هجوم الأشعة السينية', 'Attaquer à travers une pièce adverse.', 'مهاجمة عبر قطعة خصم.', 'tactical', 220, 1200),

  -- Named mate patterns (advanced, taught after basic tactics)
  ('backRankMate', 'Mat du couloir', 'كش الصف الثامن', 'Mat par la tour/dame sur la 8e rangée, roi bloqué par ses pions.', 'كش بالقلعة/الوزير على الصف الثامن.', 'matePattern', 230, 700),
  ('smotheredMate', 'Mat étouffé', 'الكش الخانق', 'Mat par cavalier où le roi est entouré par ses propres pièces.', 'كش بالحصان والملك محاط بقطعه.', 'matePattern', 240, 1000),
  ('anastasiaMate', 'Mat d''Anastasie', 'كش أناستازيا', 'Mat par tour+cavalier contre roi sur le côté de l''échiquier.', 'كش بالقلعة والحصان ضد ملك على الحافة.', 'matePattern', 250, 1100),
  ('arabianMate', 'Mat arabe', 'الكش العربي', 'Mat par tour+cavalier, roi au coin.', 'كش بالقلعة والحصان والملك في الزاوية.', 'matePattern', 260, 1100),
  ('hookMate', 'Mat du crochet', 'كش الخطاف', 'Mat par tour+cavalier+pion.', 'كش بالقلعة والحصان والبيدق.', 'matePattern', 270, 1100),
  ('bodenMate', 'Mat de Boden', 'كش بودن', 'Mat par deux fous en croisé.', 'كش بفيلين متقاطعين.', 'matePattern', 280, 1200),
  ('doubleBishopMate', 'Mat des deux fous', 'كش الفيلين', 'Mat par deux fous coordonnés.', 'كش بفيلين منسقين.', 'matePattern', 290, 1100),
  ('operaMate', 'Mat de l''Opéra', 'كش الأوبرا', 'Mat par tour+dame contre roi au coin.', 'كش بالقلعة والوزير ضد ملك في الزاوية.', 'matePattern', 300, 1200),
  ('cornerMate', 'Mat du coin', 'كش الزاوية', 'Mat contre roi au coin de l''échiquier.', 'كش ضد ملك في زاوية الرقعة.', 'matePattern', 310, 1000),
  ('epauletteMate', 'Mat à épaulettes', 'كش الكتف', 'Mat où le roi est bloqué par ses propres pièces (épaulettes).', 'كش والملك محاط بقطعه (أكتاف).', 'matePattern', 320, 1100),
  ('killBoxMate', 'Mat en boîte', 'كش الصندوق', 'Mat où le roi est enfermé dans une boîte par 3 pièces.', 'كش والملك محبوس في صندوق بثلاث قطع.', 'matePattern', 330, 1200),
  ('vukovicMate', 'Mat de Vuković', 'كش فوكوفيتش', 'Mat par tour+cavalier, roi sur le côté.', 'كش بالقلعة والحصان والملك على الجانب.', 'matePattern', 340, 1300),
  ('dovetailMate', 'Mat en queue d''aronde', 'كش الذيل', 'Mat où le roi a deux cases de fuite bloquées par ses pièces.', 'كش والملك له خانتان محجوبتان بقطعه.', 'matePattern', 350, 1300),
  ('balestraMate', 'Mat en balestra', 'كش الباليسترا', 'Mat par dame+cavalier.', 'كش بالوزير والحصان.', 'matePattern', 360, 1300),
  ('blindSwineMate', 'Mat du sanglier aveugle', 'كش الخنزير الأعمى', 'Mat par deux tours sur la 7e/8e rangée.', 'كش بقلعتين على الصف السابع/الثامن.', 'matePattern', 370, 1300),
  ('morphysMate', 'Mat de Morphy', 'كش مورفي', 'Mat par tour+dame contre roi au coin.', 'كش بالقلعة والوزير والملك في الزاوية.', 'matePattern', 380, 1300),
  ('pillsburysMate', 'Mat de Pillsbury', 'كش بيلسبوري', 'Mat par dame+cavalier contre roi au coin.', 'كش بالوزير والحصان والملك في الزاوية.', 'matePattern', 390, 1300),
  ('swallowstailMate', 'Mat en queue d''hirondelle', 'كش ذيل السنونو', 'Mat où le roi est bloqué par deux pièces adjacentes.', 'كش والملك محجوب بقطعتين متجاورتين.', 'matePattern', 400, 1300),
  ('triangleMate', 'Mat en triangle', 'كش المثلث', 'Mat par dame+cavalier formant un triangle.', 'كش بالوزير والحصان يشكلان مثلثاً.', 'matePattern', 410, 1300),

  -- Game phases
  ('opening', 'Ouverture', 'الافتتاحية', 'Puzzles des 10-15 premiers coups.', 'ألغاز أول 10-15 خطوة.', 'phase', 500, 800),
  ('middlegame', 'Milieu de partie', 'منتصف اللعبة', 'Puzzles du milieu de partie.', 'ألغاز منتصف اللعبة.', 'phase', 510, 800),
  ('endgame', 'Finale', 'النهاية', 'Puzzles de finale.', 'ألغاز النهاية.', 'phase', 520, 900),

  -- Endgame types
  ('rookEndgame', 'Finale de tour', 'نهاية القلعة', 'Finales avec tours.', 'نهايات بالقلعة.', 'endgame', 600, 1000),
  ('pawnEndgame', 'Finale de pions', 'نهاية البيدق', 'Finales avec pions.', 'نهايات بالبيدق.', 'endgame', 610, 1000),
  ('knightEndgame', 'Finale de cavalier', 'نهاية الحصان', 'Finales avec cavaliers.', 'نهايات بالحصان.', 'endgame', 620, 1000),
  ('bishopEndgame', 'Finale de fou', 'نهاية الفيل', 'Finales avec fous.', 'نهايات بالفيل.', 'endgame', 630, 1000),
  ('queenEndgame', 'Finale de dame', 'نهاية الوزير', 'Finales avec dame.', 'نهايات بالوزير.', 'endgame', 640, 1000),
  ('queenRookEndgame', 'Finale dame+tour', 'نهاية الوزير والقلعة', 'Finales avec dame et tour.', 'نهايات بالوزير والقلعة.', 'endgame', 650, 1100),

  -- Attacks
  ('kingsideAttack', 'Attaque sur l''aile roi', 'هجوم جهة الملك', 'Attaque sur le roque roi.', 'هجوم على جهة الملك.', 'attack', 700, 1000),
  ('queensideAttack', 'Attaque sur l''aile dame', 'هجوم جهة الوزير', 'Attaque sur le roque dame.', 'هجوم على جهة الوزير.', 'attack', 710, 1000),
  ('attackingF2F7', 'Attaque sur f2/f7', 'هجوم على f2/f7', 'Attaque le point faible f2 (blancs) ou f7 (noirs).', 'هجوم على نقطة الضعف f2 أو f7.', 'attack', 720, 900),

  -- Special
  ('enPassant', 'En passant', 'الالتقاط العابر', 'Capture en passant.', 'أخذ في المرور.', 'special', 800, 800),
  ('castling', 'Roque', 'التبييت', 'Puzzles impliquant le roque.', 'ألغاز تتضمن التبييت.', 'special', 810, 800),
  ('promotion', 'Promotion', 'الترقية', 'Promotion de pion en dame/pièce.', 'ترقية البيدق إلى وزير/قطعة.', 'special', 820, 900),
  ('underPromotion', 'Sous-promotion', 'الترقية الناقصة', 'Promotion en cavalier/fou/tour.', 'ترقية إلى حصان/فيل/قلعة.', 'special', 830, 1100),
  ('advancedPawn', 'Pion avancé', 'البيدق المتقدم', 'Pion passé ou avancé près de la promotion.', 'بيدق متقدم قرب الترقية.', 'special', 840, 900),
  ('trappedPiece', 'Pièce piégée', 'قطعة محاصرة', 'Identifier une pièce sans case de fuite.', 'تحديد قطعة بلا مهرب.', 'special', 850, 900),
  ('defensiveMove', 'Coup défensif', 'الضربة الدفاعية', 'Coup qui défend une position.', 'ضربة دفاعية تحمي الموقع.', 'special', 860, 900),

  -- Outcome (cross-cutting, high pedagogical order)
  ('advantage', 'Avantage', 'الأفضلية', 'Gagner un avantage matériel ou positionnel (200-600cp).', 'الحصول على أفضلية مادية أو مركزية.', 'outcome', 900, 800),
  ('crushing', 'Écrasement', 'السحق', 'Obtenir un avantage écrasant (≥600cp).', 'الحصول على أفضلية ساحقة.', 'outcome', 910, 1000),
  ('equality', 'Égalité', 'المساواة', 'Rétablir l''égalité (≤200cp).', 'إعادة التوازن.', 'outcome', 920, 900),

  -- Source quality (highest order, for advanced study)
  ('master', 'Partie de maître', 'لعبة أستاذ', 'Puzzles issus de parties de maîtres.', 'ألغاز من ألعاب الأساتذة.', 'source', 1000, 1200),
  ('masterVsMaster', 'Maître vs Maître', 'أستاذ ضد أستاذ', 'Puzzles de parties entre maîtres.', 'ألغاز بين أساتذة.', 'source', 1010, 1200),
  ('superGM', 'Super-GM', 'سوبر أستاذ كبير', 'Puzzles de super-grands-maîtres.', 'ألغاز من ألعاب كبار الأساتذة.', 'source', 1020, 1300),
  ('playerGames', 'Parties de joueurs', 'ألعاب اللاعبين', 'Puzzles de parties de joueurs amateurs/confirmés.', 'ألغاز من ألعاب اللاعبين.', 'source', 1030, 800),

  -- Difficulty/length (cross-cutting)
  ('short', 'Court (2 coups)', 'قصير (خطوتان)', 'Puzzle court en 2 coups.', 'لغز قصير في خطوتين.', 'difficulty', 1100, 600),
  ('long', 'Long (3 coups)', 'طويل (3 خطوات)', 'Puzzle long en 3 coups.', 'لغز طويل في 3 خطوات.', 'difficulty', 1110, 800),
  ('veryLong', 'Très long (4+)', 'طويل جداً (4+)', 'Puzzle très long, 4 coups ou plus.', 'لغز طويل جداً 4 خطوات أو أكثر.', 'difficulty', 1120, 1000),
  ('oneMove', 'Un coup', 'خطوة واحدة', 'Puzzle en un seul coup.', 'لغز في خطوة واحدة.', 'difficulty', 1130, 500),

  -- Healthy mix (for general practice)
  ('mix', 'Mix sain', 'مزيج صحي', 'Mélange équilibré de thèmes pour pratique générale.', 'مزيج متوازن للممارسة العامة.', 'special', 1200, 800)
ON CONFLICT (key) DO UPDATE SET
    name_fr = EXCLUDED.name_fr,
    name_ar = EXCLUDED.name_ar,
    description_fr = EXCLUDED.description_fr,
    description_ar = EXCLUDED.description_ar,
    category = EXCLUDED.category,
    pedagogical_order = EXCLUDED.pedagogical_order,
    difficulty_floor = EXCLUDED.difficulty_floor;