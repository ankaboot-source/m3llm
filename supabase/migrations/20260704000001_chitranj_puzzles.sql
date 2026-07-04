-- Chitranj puzzle library (Lichess DB subset, popularity >= 80)
-- Tables: chitranj_themes (theme metadata + pedagogical ordering)
--        chitranj_puzzles (curated puzzle subset)
-- RLS: service_role full access, anon read-only.

-- ---------------------------------------------------------------------------
-- Theme metadata
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.chitranj_themes (
    key              text PRIMARY KEY,
    name_fr          text NOT NULL,
    name_ar          text NOT NULL,
    description_fr   text,
    description_ar   text,
    category         text NOT NULL,           -- tactical | matePattern | mateIn | phase | endgame | attack | difficulty | outcome | source | special
    pedagogical_order int NOT NULL DEFAULT 0, -- ordering for progressive learning
    difficulty_floor  int NOT NULL DEFAULT 0,-- suggested min Elo for this theme
    created_at       timestamptz NOT NULL DEFAULT now()
);

-- ---------------------------------------------------------------------------
-- Curated puzzles (popularity >= 80, stable rating, sub-sampled per theme/elo)
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.chitranj_puzzles (
    puzzle_id        text PRIMARY KEY,
    fen              text NOT NULL,           -- position BEFORE opponent's move
    moves            text NOT NULL,           -- space-separated UCI (full line)
    rating           int NOT NULL,
    rating_deviation int NOT NULL,
    popularity       int NOT NULL,
    nb_plays         bigint NOT NULL DEFAULT 0,
    themes           text[] NOT NULL DEFAULT '{}',
    opening_tags     text[] NOT NULL DEFAULT '{}',
    game_url         text,
    mate_in          int,                     -- 1..5 if a mateInN theme present, else NULL
    primary_theme    text,                    -- dominant theme for progression (FK-ish to chitranj_themes.key)
    elo_band         int NOT NULL DEFAULT 0,  -- floor of rating bucket (e.g. 800,1000,...,2400)
    created_at       timestamptz NOT NULL DEFAULT now()
);

-- Indexes for the common query patterns used by chitranj tools
CREATE INDEX IF NOT EXISTS idx_chitranj_puzzles_primary_theme
    ON public.chitranj_puzzles (primary_theme);
CREATE INDEX IF NOT EXISTS idx_chitranj_puzzles_mate_in
    ON public.chitranj_puzzles (mate_in);
CREATE INDEX IF NOT EXISTS idx_chitranj_puzzles_rating
    ON public.chitranj_puzzles (rating);
CREATE INDEX IF NOT EXISTS idx_chitranj_puzzles_elo_band
    ON public.chitranj_puzzles (elo_band);
CREATE INDEX IF NOT EXISTS idx_chitranj_puzzles_themes_gin
    ON public.chitranj_puzzles USING gin (themes);
CREATE INDEX IF NOT EXISTS idx_chitranj_puzzles_primary_theme_elo
    ON public.chitranj_puzzles (primary_theme, elo_band);

-- ---------------------------------------------------------------------------
-- Row Level Security
-- ---------------------------------------------------------------------------
ALTER TABLE public.chitranj_themes ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.chitranj_puzzles ENABLE ROW LEVEL SECURITY;

-- Public read access (anon + authenticated) — puzzles are CC0, themes are metadata.
DROP POLICY IF EXISTS chitranj_themes_read ON public.chitranj_themes;
CREATE POLICY chitranj_themes_read ON public.chitranj_themes
    FOR SELECT USING (true);

DROP POLICY IF EXISTS chitranj_puzzles_read ON public.chitranj_puzzles;
CREATE POLICY chitranj_puzzles_read ON public.chitranj_puzzles
    FOR SELECT USING (true);

-- Service role (backend) has full access — enforced by Supabase for service_role.
-- No INSERT/UPDATE/DELETE policies for anon/authenticated: only the service role
-- (used by the import script and chitranj tool) can mutate.

-- ---------------------------------------------------------------------------
-- RPC: random puzzle by theme + elo band (used by start_chess_puzzle)
-- Returns a single JSON row with the puzzle fields.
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
        WHERE (p_theme IS NULL OR primary_theme = p_theme)
          AND (p_mate_in IS NULL OR mate_in = p_mate_in)
          AND rating >= p_elo_min
          AND rating <= p_elo_max
          AND popularity >= 80
    )
    SELECT to_jsonb(t)
    FROM (
        SELECT * FROM candidate
        ORDER BY
            CASE WHEN p_seed IS NOT NULL
                 THEN setseed(((p_seed % 1000000)::float / 1000000.0)::double precision)
                 ELSE 0
            END,
            random()
        LIMIT 1
    ) t;
$$;

-- ---------------------------------------------------------------------------
-- RPC: count puzzles by theme (for progression / availability checks)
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
    WHERE (p_theme IS NULL OR primary_theme = p_theme)
      AND rating >= p_elo_min
      AND rating <= p_elo_max
      AND popularity >= 80;
$$;

-- ---------------------------------------------------------------------------
-- RPC: list themes in pedagogical order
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
    LEFT JOIN (
        SELECT primary_theme, count(*) AS cnt
        FROM chitranj_puzzles
        WHERE popularity >= 80
        GROUP BY primary_theme
    ) c ON c.primary_theme = t.key
    ORDER BY t.pedagogical_order ASC;
$$;

COMMENT ON TABLE public.chitranj_puzzles IS
    'Curated Lichess puzzle subset (popularity >= 80). Populated by scripts/import_lichess_puzzles.py.';
COMMENT ON TABLE public.chitranj_themes IS
    'Theme metadata with pedagogical ordering for progressive learning.';