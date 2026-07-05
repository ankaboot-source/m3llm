-- Update chitranj RPCs: filter by themes[] array (not primary_theme) + popularity >= 95.
-- This fixes the distribution problem where rare themes (balestraMate, bodenMate, etc.)
-- had 0 puzzles because primary_theme only captured the first matching theme.
-- Now puzzles are matched by ANY theme in their themes[] array.

-- ---------------------------------------------------------------------------
-- RPC: random puzzle by theme + elo band (uses themes[] array contains)
-- ---------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION public.chitranj_random_puzzle(
    p_theme   text DEFAULT NULL,
    p_mate_in int DEFAULT NULL,
    p_elo_min int DEFAULT 0,
    p_elo_max int DEFAULT 9999,
    p_seed    bigint DEFAULT NULL
)
RETURNS json
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = public
AS $$
    WITH candidate AS (
        SELECT *
        FROM chitranj_puzzles
        WHERE (p_theme IS NULL OR themes @> ARRAY[p_theme]::text[])
          AND (p_mate_in IS NULL OR mate_in = p_mate_in)
          AND rating >= p_elo_min
          AND rating <= p_elo_max
          AND popularity >= 95
    )
    SELECT to_jsonb(t)
    FROM (
        SELECT * FROM candidate
        ORDER BY random()
        LIMIT 1
    ) t;
$$;

-- ---------------------------------------------------------------------------
-- RPC: count puzzles by theme (uses themes[] array contains)
-- ---------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION public.chitranj_count_by_theme(
    p_theme   text DEFAULT NULL,
    p_elo_min int DEFAULT 0,
    p_elo_max int DEFAULT 9999
)
RETURNS bigint
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = public
AS $$
    SELECT count(*)
    FROM chitranj_puzzles
    WHERE (p_theme IS NULL OR themes @> ARRAY[p_theme]::text[])
      AND rating >= p_elo_min
      AND rating <= p_elo_max
      AND popularity >= 95;
$$;

-- ---------------------------------------------------------------------------
-- RPC: list themes in pedagogical order (count by themes[] array overlap)
-- ---------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION public.chitranj_themes_ordered()
RETURNS TABLE (
    key text, name_fr text, name_ar text, category text,
    pedagogical_order int, difficulty_floor int,
    puzzle_count bigint
)
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = public
AS $$
    SELECT t.key, t.name_fr, t.name_ar, t.category,
           t.pedagogical_order, t.difficulty_floor,
           COALESCE(c.cnt, 0) AS puzzle_count
    FROM chitranj_themes t
    LEFT JOIN LATERAL (
        SELECT count(*) AS cnt
        FROM chitranj_puzzles p
        WHERE p.themes @> ARRAY[t.key]::text[]
          AND p.popularity >= 95
    ) c ON true
    ORDER BY t.pedagogical_order ASC;
$$;

COMMENT ON TABLE public.chitranj_puzzles IS
    'Curated Lichess puzzle subset (popularity >= 95). Populated by scripts/import_lichess_puzzles.py with weighted per-theme quotas.';