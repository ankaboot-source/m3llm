# OpenWebUI v0.9.6 → v0.10.2 Update Design

**Date**: 2026-07-03
**Status**: Approved
**Strategy**: Bump du tag + cleanup proactif (Approach B)

## 1. Portée

### Objectif
Passer le fork OpenWebUI de v0.9.6 à v0.10.2 (build-from-source) et nettoyer les workarounds v0.9.6 qui ne sont plus nécessaires.

### Stratégie
- Bump du `TAG` dans `scripts/build_openwebui.sh` (v0.9.6 → v0.10.2).
- Re-validation des 5 patches `app.html` contre le nouveau upstream v0.10.2.
- Cleanup proactif des workarounds v0.9.6.

### Hors scope
- Migration vers image Docker officielle.
- Adoption des nouvelles fonctionnalités v0.10.x (Event functions, arena mode, webhooks).
- Patches LiteLLM (indépendants).
- Refactor de `custom.css` ou des assets statiques.

### Déploiement
Direct en prod via CI `deploy.yml` existante, sans backup (choix utilisateur).

## 2. Changements de code

### 2.1 Bump du tag
- `scripts/build_openwebui.sh` ligne 10 : `TAG="v0.9.6"` → `TAG="v0.10.2"`.

### 2.2 Re-validation des 5 patches `app.html`
Récupérer le `app.html` upstream v0.10.2 et faire un diff contre notre version patchée. Les 5 patches à valider :
- **(A)** custom.css `<link>` injection après loader.js.
- **(B)** `logo.src` → `/static/m3llm-coffee-animated.gif`.
- **(C)** `<img id="logo-her">` splash image.
- **(D)** progress-bar color `#6d3b07`.
- **(E)** Force light theme (supprime `matchMedia`, force `localStorage.theme='light'`).

Si un patch ne s'applique plus tel quel, l'adapter au nouveau HTML. Le patch (E) sera examiné pour voir si v0.10.x offre un config setting équivalent (cleanup).

### 2.3 Cleanup des workarounds v0.9.6
- **`sync_plugins.py` ligne ~1040** : commentaire sur le bug de cache `POST /api/v1/models/model/update`. Tester si le workaround `refresh_models_cache` (`GET /api/v1/models?refresh=true`) est toujours nécessaire en v0.10.2. Si le bug est fixé, simplifier le code.
- **`sync_plugins.py`** : nettoyer toute référence v0.9.6 dans les commentaires.
- **`sub_agent.py` lignes 765, 1588** : références v0.9.6 à mettre à jour.

### 2.4 Mise à jour des références de version
- `UPDATE.md` : titre "Mise a Jour Open WebUI v0.9.6" → v0.10.2.
- `.env.example` ligne 3 : référence version.
- `scripts/build_openwebui.sh` : commentaire d'en-tête si présent.

## 3. Risques et mitigations

| Risque | Niveau | Mitigation |
|---|---|---|
| Migrations DB Alembic (non-rollbackable) | 🟡 Moyen | `UVICORN_WORKERS=1` déjà set. v0.10.2 fixe le crash SQLite #26403. Surveiller les logs au démarrage. |
| Patches app.html cassés | 🟡 Moyen | Diff upstream v0.10.2 vs notre version avant build. Adapter si besoin. |
| `WEBUI_SECRET_KEY` perdu | 🔴 Élevé | Non-set explicitement → auto-généré et stocké dans le volume `open-webui-data`. Ne pas toucher au volume. |
| Workaround `refresh_models_cache` supprimé alors que bug persiste | 🟡 Moyen | Tester le comportement sur v0.10.2 avant de supprimer. Si doute, garder le workaround. |
| Filter `outlet` hook maintenant actif sur API requests | 🟡 Moyen | Vérifier qu'aucun filtre m3llm ne casse sur les requêtes API streaming. |
| Structured output rendering changé | 🟡 Faible | Pas d'exports chat critiques dans m3llm. À surveiller. |

### Rollback plan
En cas d'échec, restaurer l'image `m3llm-prod-open-webui:latest` précédente (garder le tag `:v0.9.6` avant le rebuild). La DB migrée n'est pas rollbackable, d'où l'importance de valider les patches avant le build.

## 4. Vérification et validation

### Avant build
1. Récupérer `app.html` upstream v0.10.2, diff contre notre version patchée → valider les 5 patches.
2. Vérifier que le workaround `refresh_models_cache` est toujours nécessaire (test API).

### Après build, avant deploy
3. Démarrer le container localement, vérifier :
   - Healthcheck `GET /api/v1/auths/signin` répond (200/401, pas 404).
   - Les 5 patches app.html visuellement fonctionnels (logo, splash, progress bar, theme, custom.css link).
   - `custom.css` chargé (branding m3llm présent).
   - Filtres m3llm (`error_handler`, `msa_tunisien_filter`, `holiday_filter`) ne cassent pas sur API streaming.
4. Lancer `pytest` (tests plugins) pour confirmer qu'aucune regression côté sync_plugins.py.

### Post-deploy
5. Surveiller logs démarrage — migrations Alembic complètent sans erreur.
6. Smoke test : login, chat basique, un tool plugin (ex. scisearch), un filtre.