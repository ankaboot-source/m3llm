# Career Tunisia

Assistant de candidature pour la Tunisie — génération de CV en PDF et lettres de motivation en DOCX modifiable.

## Fonctionnalités

- **parse_job_offer** — Parse le texte d'une offre d'emploi copiée-collée
- *(Le profil utilisateur est construit directement par l'LLM à partir du CV texte brut)*
- **generate_cv** — Génère un CV Markdown adapté à l'offre
- **generate_cover_letter** — Génère une lettre de motivation (FR ou AR selon l'offre)
- **create_pdf_documents** — Génère le CV (PDF) + la lettre de motivation (DOCX modifiable) et les upload sur Supabase Storage

## Configuration

Les valves suivantes doivent être configurées :

| Valve | Description |
|-------|-------------|
| `supabase_url` | URL du projet Supabase |
| `supabase_service_role_key` | Clé service_role pour les opérations Storage |
| `bucket_name` | Nom du bucket Supabase Storage (défaut: `career`) |
| `pdf_purge_days` | Jours avant purge des PDFs (défaut: 30) |

## Format des entrées pour `generate_cv`, `generate_cover_letter`, `create_pdf_documents`

Les trois outils acceptent `user_profile` et `job_offer` comme **dict Python OU chaîne JSON**. Si une chaîne est passée, elle est `json.loads`-ée en interne — pas besoin de sérialiser manuellement.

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
3. L'utilisateur choisit une offre trouvée OU colle sa propre offre → `parse_job_offer` si offre collée. L'LLM pose alors des questions ciblées sur le CV/profil pour construire/affiner le profil selon les exigences du poste.
4. `generate_cv` / `generate_cover_letter` → contenu Markdown reformulé pour maximiser l'adéquation avec l'offre
5. `create_pdf_documents` → CV (PDF) + lettre de motivation (DOCX) uploadés sur Supabase, URLs retournées