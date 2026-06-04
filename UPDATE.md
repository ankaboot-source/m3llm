# Mise a Jour Open WebUI v0.9.6 - Guide Complet

## Resume des Changements Majeurs (v0.9.6)

Les nouvelles fonctionnalites qui concernent directement M3LLM :

| Fonctionnalite | Impact pour M3LLM |
|----------------|-------------------|
| **Knowledge Base Folders** | Organisation hierarchique de la connaissance tunisienne (sante, cuisine, traditions...) |
| **Smart Directory Sync** | Synchronisation incrementale avec checksum - plus rapide et moins de requetes API |
| **Filesystem Tool for KB** | Les modeles peuvent naviguer dans les KB avec `ls`, `cat`, `grep`, `find` |
| **File Renaming in KB** | Renommer les fichiers directement dans l'interface |
| **Per-chat Skills Toggle** | Activer/desactiver les skills par conversation |
| **SSR Redirect Protection** | Securite renforcee contre les attaques SSRF via redirections |
| **Persistent Processing Indicator** | Indicateur de traitement persistant apres rechargement de page |
| **Faster Tool-Enabled Completions** | Amelioration des performances pour les chats avec outils |
| **Legacy Word Support** | Support des anciens fichiers .doc en plus de .docx |

## Pre-requis

- Acces au serveur de production (SSH)
- Docker et Docker Compose installes
- Acces au repo `ankaboot-source/open-webui` sur GitHub

## Procedure de Mise a Jour

### 1. Sauvegarde Completa (OBLIGATOIRE)

```bash
# Sur le serveur de production
BACKUP_DATE=$(date +%Y%m%d_%H%M%S)
BACKUP_DIR="/opt/backups/m3llm-${BACKUP_DATE}"
mkdir -p "${BACKUP_DIR}"

# 1.1 Sauvegarder le volume OpenWebUI
docker run --rm \
  -v m3llm_open-webui-data:/source \
  -v "${BACKUP_DIR}:/backup" \
  alpine tar czf "/backup/open-webui-data-${BACKUP_DATE}.tar.gz" -C /source .

# 1.2 Sauvegarder le volume PostgreSQL
docker run --rm \
  -v m3llm_postgres_data:/source \
  -v "${BACKUP_DIR}:/backup" \
  alpine tar czf "/backup/postgres-data-${BACKUP_DATE}.tar.gz" -C /source .

# 1.3 Sauvegarder les fichiers de configuration
cp /opt/m3llm/.env "${BACKUP_DIR}/.env.${BACKUP_DATE}"
cp /opt/m3llm/docker-compose.yml "${BACKUP_DIR}/docker-compose.yml.${BACKUP_DATE}"
tar czf "${BACKUP_DIR}/litellm-config-${BACKUP_DATE}.tar.gz" -C /opt/m3llm/litellm .

# 1.4 Verifier que la sauvegarde est valide
echo "Taille de la sauvegarde OpenWebUI:"
ls -lh "${BACKUP_DIR}/open-webui-data-${BACKUP_DATE}.tar.gz"
echo "Taille de la sauvegarde PostgreSQL:"
ls -lh "${BACKUP_DIR}/postgres-data-${BACKUP_DATE}.tar.gz"
```

### 2. Preparation du Fork GitHub

**Action a effectuer sur GitHub (interface web) :**

1. Se connecter a https://github.com/ankaboot-source/open-webui
2. Aller dans l'onglet **Settings > Manage access** (verifier les droits)
3. Aller dans **Pull requests > New pull request**
4. Cliquer sur **"compare across forks"**
5. Configurer :
   - base repository: `ankaboot-source/open-webui`
   - base: `main`
   - head repository: `open-webui/open-webui`
   - compare: `v0.9.6` (tag)
6. Si le bouton **"Sync fork"** est disponible directement, l'utiliser
7. Sinon, creer la PR et la merger apres verification

**Alternative en ligne de commande (si vous avez clone le fork localement) :**

```bash
git clone https://github.com/ankaboot-source/open-webui.git /tmp/open-webui-fork
cd /tmp/open-webui-fork

git remote add upstream https://github.com/open-webui/open-webui.git
git fetch upstream --tags

# Creer une branche de mise a jour
git checkout -b update/v0.9.6

# Merger le tag v0.9.6
git merge v0.9.6 --no-edit

# Si conflits, les resoudre manuellement
git add .
git commit -m "Merge Open WebUI v0.9.6"

# Pousser sur le fork
git push origin update/v0.9.6

# Creer la PR via GitHub CLI ou interface web
```

### 3. Deploiement sur le Serveur

```bash
cd /opt/m3llm

# 3.1 Tirer les derniers changements du repo M3LLM (configuration)
git pull origin main

# 3.2 Mettre a jour le .env avec les nouvelles variables
# Copier les nouvelles variables depuis .env.example vers .env
grep -E '^(AIOHTTP_CLIENT_ALLOW_REDIRECTS|IFRAME_CSP|ENABLE_KB_EXEC|MINERU_FILE_EXTENSIONS|MCP_INITIALIZE_TIMEOUT)' .env.example

# 3.3 Reconstruire l'image fork de base (tire la derniere version du fork GitHub)
docker build -t m3llm/fork-base https://github.com/ankaboot-source/open-webui.git#main

# 3.4 Forcer la reconstruction de l'image overlay OpenWebUI
# Dockerfile.openwebui COPY openweb-ui/ par-dessus l'image fork de base
docker compose stop open-webui
docker compose rm -f open-webui

# Netoyer le cache de build pour forcer la reconstruction
docker compose build --no-cache open-webui

# 3.5 Redemarrer les services
docker compose up -d open-webui

# 3.6 Surveiller les logs pour verifier le demarrage
docker compose logs -f open-webui --tail 100
```

### 4. Synchronisation des Plugins et Knowledge Base

```bash
# Attendre que OpenWebUI soit completement demarre (verifier les logs d'abord)
docker compose --profile sync run --rm plugin-sync
```

### 5. Verification Post-Mise a Jour

#### 5.1 Verification de Version
```bash
# Verifier la version dans les logs
docker compose logs open-webui --tail 20 | grep -i "version\|open.webui"
```

#### 5.2 Tests de Fonctionnalites Critiques
- [ ] Connexion utilisateur (Google OAuth)
- [ ] Chat basique avec le modele m3llm
- [ ] Generation d'image (kharbech)
- [ ] Recherche web (serper)
- [ ] Plugins tunisiens : scisearch, gardener, chitranj, tunisian_news
- [ ] Filtres : error_handler, msa_tunisien_filter
- [ ] Knowledge Base (acces aux documents sante, cuisine, etc.)
- [ ] Text-to-Speech (ElevenLabs)

#### 5.3 Verification de la Knowledge Base
```bash
# Verifier que les fichiers KB sont accessibles
curl -s "https://m3llm.cafe/api/v1/knowledge/" \
  -H "Authorization: Bearer ${ADMIN_TOKEN}" | jq '. | length'
```

### 6. Rollback (en cas de probleme)

```bash
cd /opt/m3llm

# Identifier la date de backup
BACKUP_DATE="20250602_120000"  # A adapter
BACKUP_DIR="/opt/backups/m3llm-${BACKUP_DATE}"

# 6.1 Arreter les services
docker compose down

# 6.2 Restaurer le volume OpenWebUI
docker run --rm \
  -v m3llm_open-webui-data:/target \
  -v "${BACKUP_DIR}:/backup" \
  alpine sh -c "rm -rf /target/* && tar xzf /backup/open-webui-data-${BACKUP_DATE}.tar.gz -C /target"

# 6.3 Restaurer PostgreSQL (si necessaire)
docker run --rm \
  -v m3llm_postgres_data:/target \
  -v "${BACKUP_DIR}:/backup" \
  alpine sh -c "rm -rf /target/* && tar xzf /backup/postgres-data-${BACKUP_DATE}.tar.gz -C /target"

# 6.4 Restaurer les fichiers de configuration
cp "${BACKUP_DIR}/.env.${BACKUP_DATE}" .env
cp "${BACKUP_DIR}/docker-compose.yml.${BACKUP_DATE}" docker-compose.yml

# 6.5 Reconstruire l'image fork de base
docker build -t m3llm/fork-base https://github.com/ankaboot-source/open-webui.git#main

# 6.6 Redemarrer les services (overlay construit depuis Dockerfile.openwebui)
docker compose up -d
```

## Nouvelles Variables d'Environnement (v0.9.6)

Les variables suivantes ont ete ajoutees dans `.env.example` et doivent etre activees dans `.env` :

| Variable | Description | Valeur Recommandee |
|----------|-------------|-------------------|
| `AIOHTTP_CLIENT_ALLOW_REDIRECTS` | Bloque les redirections 3xx (SSRF) | `false` |
| `IFRAME_CSP` | CSP pour les iframes internes | `"default-src 'self'; script-src 'none'"` |
| `ENABLE_PROFILE_IMAGE_URL_FORWARDING` | Autoriser le forwarding d'images externes | `false` |
| `PROFILE_IMAGE_MAX_DATA_LENGTH` | Taille max des images profil (bytes) | `50000` |
| `PROFILE_IMAGE_ALLOWED_MIME_TYPES` | Types MIME autorises pour avatars | `image/png,image/jpeg,image/gif,image/webp` |
| `ENABLE_KB_EXEC` | Activer le filesystem tool pour KB | `true` |
| `KB_EXEC_MAX_OUTPUT_LENGTH` | Taille max de sortie du tool KB | `10000` |
| `KB_EXEC_TIMEOUT` | Timeout du tool KB (secondes) | `30` |
| `MINERU_FILE_EXTENSIONS` | Extensions traitees par MinerU | `.pdf,.docx,.pptx,.xlsx` |
| `ENABLE_LEGACY_DOC_SUPPORT` | Support des .doc anciens | `true` |
| `MCP_INITIALIZE_TIMEOUT` | Timeout handshake MCP | `30` |

## Changements dans docker-compose.yml

- Mise a jour des variables d'environnement pour `plugin-sync` pour supporter la synchronisation incrementale Knowledge Base
- Le build d'OpenWebUI utilise maintenant `Dockerfile.openwebui` (overlay local) au lieu du fork directement. Le fork est pre-construit dans `m3llm/fork-base`, puis `openweb-ui/` est copie par-dessus.

## Attention : Points de Vigilance

### Migrations de Base de Donnees
OpenWebUI v0.9.6 inclut potentiellement des migrations de schema. **Le rollback n'est pas possible sans restauration de la base.** La sauvegarde PostgreSQL est donc critique.

### Compatibilite des Plugins
Les nouvelles permissions introduites en v0.9.6 (`public_skills`, `public_calendars`) peuvent affecter le comportement des plugins existants. Monitorer les logs de `plugin-sync` apres la mise a jour.

### Performance
La v0.9.6 optimise le chargement des tool-enabled chats et la recherche web. Si vous observez des relentissements, verifier :
- La configuration Redis (WebSocket)
- Les limites de connexions PostgreSQL
- Le cache des modeles (`ENABLE_QUERIES_CACHE`)

## Calendrier Recommande

| Etape | Quand | Qui |
|-------|-------|-----|
| Sauvegarde | Jour J, H-1 | DevOps |
| Sync fork GitHub | Jour J, H-2 | Maintainer |
| Deploiement | Creneau faible trafic (matin tunisien) | DevOps |
| Tests | Immediatement apres deploiement | QA + Dev |
| Rollback si KO | Dans l'heure suivant le deploiement | DevOps |
| Communication | Apres validation | Com |

## Contact en Cas de Probleme

- Checklist de verification : voir section 5 ci-dessus
- Logs critiques : `docker compose logs -f open-webui litellm`
- Rollback immediat : section 6
