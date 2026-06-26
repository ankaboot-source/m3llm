# Career Tunisia

Assistant de candidature pour la Tunisie — génération de CV en PDF et lettres de motivation en DOCX modifiable.

## Fonctionnalités

- **build_user_profile** — Parse le texte d'un CV en profil structuré
- **parse_job_offer** — Parse le texte d'une offre d'emploi copiée-collée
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

## Workflow type

1. L'utilisateur partage son CV (texte)
2. `build_user_profile` → profil structuré stocké en mémoire
3. L'utilisateur copie-colle une offre d'emploi
4. `parse_job_offer` → offre structurée
5. `generate_cv` / `generate_cover_letter` → contenu Markdown
6. `create_pdf_documents` → CV (PDF) + lettre de motivation (DOCX) uploadés sur Supabase, URLs retournées