# Career Tunisia

Assistant de candidature pour la Tunisie — scraping d'offres d'emploi et génération de CV/lettres en Markdown.

## Fonctionnalités

- *(Le profil utilisateur est construit directement par l'LLM à partir du CV texte brut)*
- *(L'analyse d'une offre collée par l'utilisateur est faite directement par l'LLM — pas d'outil dédié)*
- **generate_cv** — Génère un CV Markdown adapté à l'offre
- **generate_cover_letter** — Génère une lettre de motivation (FR ou AR selon l'offre)

## Format des entrées pour `generate_cv`, `generate_cover_letter`

Les deux outils acceptent `user_profile` et `job_offer` comme **dict Python OU chaîne JSON**. Si une chaîne est passée, elle est `json.loads`-ée en interne — pas besoin de sérialiser manuellement.

Champs de profil tolérés en français OU en anglais :

| Champ | Clé FR | Clé EN |
|-------|--------|--------|
| `experience[i]` | `intitule`, `entreprise`, `duree` | `title`, `company`, `period` |
| `education[i]` | `diplome`, `etablissement`, `annee` | `degree`, `school`, `period` |
| `languages` | `[{langue, niveau}, …]` | `[{language, level}, …]` |

`languages` accepte aussi une simple liste de chaînes (`["Arabe", "Français"]`). En cas d'entrée invalide, l'outil retourne `{"error": "Invalid ... (expected dict or JSON string)"}` au lieu de lever une exception.

## Workflow type (job-first)

1. L'LLM demande quel emploi l'utilisateur cherche (mots-clés, ville, contrat, expérience). Le CV est optionnel à ce stade.
2. `search_jobs(user_profile="", keywords=..., location=...)` cherche immédiatement des offres sur 7 sites tunisiens, pilotée par les mots-clés/localisation (profil vide = recherche par mots-clés).
3. L'utilisateur choisit une offre trouvée OU colle sa propre offre → l'LLM analyse l'offre collée en direct (extraction de title/company/location/required_skills/language, etc.). L'LLM pose alors des questions ciblées sur le CV/profil pour construire/affiner le profil selon les exigences du poste.
4. `generate_cv` / `generate_cover_letter` → contenu Markdown reformulé pour maximiser l'adéquation avec l'offre
5. L'LLM construit le JSON structuré → `generate_docx("resume"|"cover_letter", json)` → `convert_docx_to_pdf(docx_url)` → URLs DOCX + PDF sur Supabase