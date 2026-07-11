<!-- START OF README -->

<p align="center">
  <img src="openweb-ui/static/static/m3llm-avatar.png" alt="m3llm Logo" width="150"/>
</p>

<h1 align="center">m3llm - معلّم</h1>

<p align="center">
  Self-hosted Tunisian AI Agent — Digital sovereignty, cultural preservation, privacy-first
</p>

<p align="center">
  <a href="https://m3llm.cafe"><img src="https://img.shields.io/badge/Live%20Demo-m3llm.cafe-25c160?style=for-the-badge" alt="Live Demo"/></a>
  <a href="./AGPL-3.0.txt"><img src="https://img.shields.io/badge/License-AGPL%20v3-blue.svg" alt="License: AGPL v3"/></a>
  <a href="https://docker.com/"><img src="https://img.shields.io/badge/Docker-2496ED?style=for-the-badge&logo=docker" alt="Docker"/></a>
  <img src="https://img.shields.io/badge/Python-3.9+-3776AB?style=for-the-badge&logo=python" alt="Python 3.9+"/>
</p>

---

## About

**m3llm** is a self-hosted Tunisian Chat Agent that represents a decolonial approach to AI — reclaiming digital sovereignty while preserving linguistic and cultural identity through modern large language models.

The project is built on four core principles:

- **Digital Sovereignty**: Self-hosted infrastructure, no cloud dependencies
- **Privacy-by-Design**: PII protection via integrated LiteLLM guardrails + anti-toxicity filtering
- **Cultural Preservation**: Tunisian dialect (Darija), local knowledge bases, traditional wisdom
- **Open Source**: AGPLv3 licensed, community-driven development

---

## Architecture

```
User ──HTTPS──► Caddy ──► Open WebUI ──► LiteLLM ──► OpenRouter ──► Models
                              │               │              │
                              │               ├── PostgreSQL  ├── Guardrails
                              │               └── Prometheus   └── Budget Router
                              │
                              ├── Redis (WebSocket + Config Sync)
                              ├── Supabase (pgvector / Auth)
                              └── Fail2ban (Brute-force protection)
```

### Services

| Service | Image | Purpose |
|---------|-------|---------|
| **caddy** | caddy:2-alpine | Reverse proxy HTTPS, compression gzip/zstd |
| **open-webui** | m3llm-prod-open-webui:latest (built from fork + openweb-ui/ patches) | User interface |
| **litellm** | ghcr.io/berriai/litellm:main-v1.83.10 | LLM proxy with routing, budgets, guardrails |
| **db** | postgres:16-alpine | LiteLLM database |
| **redis** | redis:7-alpine | WebSocket manager + config sync |
| **prometheus** | prom/prometheus | LiteLLM metrics |
| **plugin-sync** | python:3.11-alpine | Plugin synchronization to OpenWebUI |
| **fail2ban** | crazymax/fail2ban:latest | Brute-force login protection (iptables DOCKER-USER chain) |

---

## Features

### Language & Culture
- Tunisian Arabic dialect (Darija) with MSA fallback
- Auto-translation pipeline
- Islamic tools, proverbs, traditional wisdom
- Tunisian holidays and cultural calendar

### Privacy & Safety
- Real-time PII masking (phone numbers, CIN, CNSS, CNAM, passport)
- Content moderation (slurs filter for Arab-Tunisian, French, English)
- User data encryption

### Capabilities
- Web search (Serper)
- RAG with pgvector embeddings via LiteLLM
- Image generation (kharbech / FLUX.2)
- Text-to-Speech (ElevenLabs multilingual)
- Speech-to-Text support

---

## Installation

### Prerequisites

- Docker + Docker Compose v2+
- Domain name with DNS pointing to your server (m3llm.cafe, litellm.m3llm.cafe)
- API keys:
  - [OpenRouter](https://openrouter.ai/) (LLM providers)
  - [Google Cloud](https://console.cloud.google.com/) (OAuth)
  - [Serper](https://serper.dev/) (web search)
  - [ElevenLabs](https://elevenlabs.io/) (TTS)
  - [Supabase](https://supabase.com/) (pgvector + auth)

### Production (GitHub Actions)

The recommended deployment uses GitHub Actions for automatic deployment via SSH.

1. **Fork or clone the repository:**
   ```bash
   git clone https://github.com/ankaboot-source/m3llm.git
   cd m3llm
   ```

2. **Configure GitHub Secrets** in your repository settings:
   - `DATABASE_URL` — Supabase connection string
   - `WEBUI_SECRET_KEY` — Open WebUI session secret
   - `GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET` — OAuth credentials
   - `WEBUI_ADMIN_EMAIL` / `WEBUI_ADMIN_PASSWORD` — Admin account
   - `SERPER_API_KEY` — Web search API key
   - `AUDIO_TTS_API_KEY` — ElevenLabs API key
   - `OPENROUTER_API_KEY` — OpenRouter API key
   - `LITELLM_MASTER_KEY` — LiteLLM proxy master key
   - `LITELLM_SALT_KEY` — LiteLLM JWT salt
   - `LITELLM_DB_PASSWORD` — PostgreSQL password for LiteLLM
   - `INTERNAL_AUTH_TOKEN` — Internal auth token for Caddy
   - `SUPABASE_SERVICE_ROLE_KEY` — Supabase service role key (required for SQL trigger vault sync)

   3. **Configure GitHub Variables:**
   - `SSH_IP_M3LLM` — Server IP address
   - `SSH_USERNAME_M3LLM` — SSH username
   - `WEBUI_ADMIN_EMAIL` — Admin email (already a secret for some uses)

4. **Deploy:**
   ```bash
   docker compose up -d
   ```

   The GitHub Actions workflow will:
   - Clone the repository on your server
   - Generate `.env` from `.env.example` + secrets
   - Build patched LiteLLM image (applies streaming fixes)
   - Build patched OpenWebUI image (`scripts/build_openwebui.sh` — clones fork, applies `openweb-ui/` overrides, applies build-time sed patches including the [opaque-origin postMessage bridge hotfix](https://github.com/open-webui/open-webui/issues/26912), builds)
   - Run `docker compose up -d`
   - Sync plugins to OpenWebUI
   - Sync budgets to LiteLLM

#### How the .env file works

The `.env` file is generated by merging two sources:

1. **`.env.example`** — Versioned template with non-secret variables and default values
2. **GitHub Secrets** — Injected via the deployment script

The CD script filters out lines containing `YOUR_` from `.env.example` and appends the secrets:
```bash
cat <<EOF > .env
$(cat .env.example | grep -v "YOUR_")

# ---- SENSITIVE SECRETS (Injected from GitHub) ----
DATABASE_URL='${DATABASE_URL}'
...
EOF
```

Variables prefixed with `YOUR_` in `.env.example` are placeholders that get replaced by GitHub secrets. Non-secret variables (feature flags, performance tuning, internal URLs) are kept as-is from `.env.example`.

Some variables use Docker Compose substitution in `docker-compose.yml` (like `RAG_OPENAI_EMBEDDING_API_KEY: ${LITELLM_MASTER_KEY}`) and are resolved at runtime.

#### Self-hosted Supabase & Monitoring

Self-hosted Supabase (Docker compose, .env...) and full monitoring (Grafana/Prometheus/Loki) are deployed and managed from a dedicated repo: [ankaboot-source/ansible-supabase](https://github.com/ankaboot-source/ansible-supabase). Edge function secrets (LiteLLM keys, internal auth tokens, etc.) must be added in that repo's workflows and Supabase Docker compose templates to be available at runtime.

### Local Development

1. **Copy the template and configure:**
   ```bash
   cp .env.example .env
   # Edit .env and fill in your API keys
   ```

2. **Start the services:**
   ```bash
   docker compose up -d
   ```

3. **Sync plugins (optional):**
   ```bash
   docker compose --profile sync run --rm plugin-sync
   ```

4. **Access:**
   - Open WebUI: http://localhost:3000
   - LiteLLM dashboard: http://localhost:4000

### Configuration

#### LiteLLM (`litellm/config-litellm.yaml`)

Controls models, routing strategy, budgets, and guardrails.

- **model_list**: Define the models available via LiteLLM proxy
- **budget_list**: User budgets with daily/monthly limits
- **router_settings**: Routing strategy (`latency-based-routing`), timeout (12s), retries (2)
- **guardrails**: PII masking patterns and slurs filter

#### OpenWebUI (`.env`)

Controls feature flags, performance tuning, and integrations.

Key variables:
- `TASK_MODEL_EXTERNAL` — Model for background tasks (titles, tags)
- `RAG_EMBEDDING_ENGINE` — Embedding provider (openai for LiteLLM)
- `CONTENT_EXTRACTION_ENGINE` — Document parser (docling for production)
- `ENABLE_WEBSOCKET_SUPPORT` / `REDIS_URL` — WebSocket configuration

#### Speech-to-Text (Whisper)

STT uses OpenWebUI's local engine (`AUDIO_STT_ENGINE=` empty) backed by **faster-whisper** (CTranslate2 runtime). The model is `oddadmix/whisper-large-v3-turbo-arabic-dialectal` — a Whisper-large-v3-turbo fine-tune for Arabic dialectal speech, converted to CTranslate2 `int8` format.

Key variables (see `.env.example` `# ---- STT` section):
- `WHISPER_MODEL` — path inside the container to the CT2-converted model (`/app/backend/data/whisper/whisper-ar-dialectal-ct2`)
- `WHISPER_LANGUAGE=ar` — force Arabic decoding (empty = auto-detect)
- `WHISPER_MULTILINGUAL=true` — required for non-English models
- `WHISPER_COMPUTE_TYPE=int8` — quantization (CPU-friendly; use `float16` on GPU)
- `WHISPER_VAD_FILTER=true` — trim silence before transcription

The converted model lives in `./models/whisper-ar-dialectal-ct2/` on the host, mounted read-only into the container. This directory is gitignored — it is generated on the prod server by `scripts/convert_whisper_model.sh` (runs automatically during deploy, idempotent).

To change the STT model: edit `MODEL_ID` / `OUTPUT_NAME` / `QUANTIZATION` at the top of `scripts/convert_whisper_model.sh`, update the `WHISPER_MODEL` env var and volume mount in `docker-compose.yml`, then push to `main`.

> **Note:** `AUDIO_STT_MODEL` is a dead variable for the local engine — OpenWebUI's `audio.py` never imports it when `AUDIO_STT_ENGINE` is empty. STT is driven entirely by `WHISPER_MODEL`.

#### Caddy (`caddy/Caddyfile`)

Reverse proxy configuration.

- Domain routing (m3llm.cafe, litellm.m3llm.cafe)
- Allowed IPs for LiteLLM access
- Compression (gzip zstd)

#### PostgreSQL (docker-compose.yml)

Tuning is applied via the `command` directive:
```yaml
command: >
  postgres
  -c shared_buffers=128MB
  -c work_mem=4MB
  -c max_connections=50
```

#### Fail2ban

Protects the Open WebUI login endpoint from brute-force attacks. Monitors Caddy's access logs for failed sign-in attempts (`POST /api/v1/auths/signin` → HTTP 400). After 5 failures within 10 minutes, the offending IP is banned for 24 hours via iptables rules injected into Docker's `DOCKER-USER` chain (port 443/tcp).

Configuration files: `fail2ban/filter.d/openwebui.conf`, `fail2ban/jail.d/openwebui.local`, `fail2ban/action.d/iptables-docker.conf`.

---

## Models & Routing

| Group | Models | Use Case | Strategy |
|-------|--------|---------|----------|
| **m3llm** | poolside/laguna-m.1:free, nvidia/nemotron-3-super-120b:free, minimax/minimax-m2.5:free, z-ai/glm-4.5-air:free | Main chat | latency-based, timeout 12s, 2 retries |
| **namoos** | poolside/laguna-xs.2:free, nvidia/nemotron-3-nano-30b:free, minimax/minimax-m2.5:free, liquid/lfm-2.5-1.2b-instruct:free | Background tasks (titles, tags, autocomplete) | latency-based |
| **kharbech** | black-forest-labs/flux.2-klein-4b | Image generation | single, drop_params |

### Routing Strategy

LiteLLM uses **latency-based routing** — it routes requests to the model that responds fastest. This optimizes for response time while using free tier models.

Timeouts are set to 12 seconds with 2 retries to stay under 15 seconds total response time.

---

## Plugin System

The project uses OpenWebUI's plugin architecture:

- **Functions (filters)** — Transform or filter responses in the pipeline
- **Tools** — External API integrations

### Available Plugins

**Filters:**
- `error_handler` — Converts API errors to bilingual (Arabic/French) messages
- `msa_tunisien_filter` — Translates MSA to Tunisian dialect
- `tunisian_holiday_filter` — Tunisian calendar integration

**Tools:**
- `scisearch` — Academic papers (OpenAlex/arXiv/Sci-Hub)
- `gardener` — Tunisia weather (100+ cities) + plant care
- `football_tunisia` — Tunisian football news and scores
- `tunisian_islamic_tools` — Islamic tools (prayer times, hijri dates)
- `tunisian_news` — Tunisian news aggregation
- `tunisian_ads` — Tunisian classifieds

Each plugin has its own README with configuration instructions.

---

## Adding Environment Variables

Variables are managed in three categories:

### 1. Secrets (require GitHub Secrets)

Add a placeholder to `.env.example` with the `YOUR_` prefix:
```bash
LITELLM_MASTER_KEY=YOUR_LITELLM_MASTER_KEY
```

Add the actual value to GitHub Secrets, then reference it in `.github/workflows/deploy.yml`.

### 2. Non-secrets (direct in .env.example)

Add the variable directly to `.env.example`:
```bash
WEBUI_NAME=m3llm
ENABLE_BASE_MODELS_CACHE=true
```

These are automatically propagated by the CD pipeline.

### 3. Docker Compose substitutions

For variables that require runtime resolution, add to the `environment` section in `docker-compose.yml`:
```yaml
environment:
  RAG_OPENAI_EMBEDDING_API_KEY: ${LITELLM_MASTER_KEY}
```

Docker Compose resolves `${VAR}` at runtime from the `.env` file or GitHub Actions environment.

---

## Contributing

We welcome contributions that align with our decolonial and privacy values:

1. **Documentation Improvements** — README, inline docs, wiki
2. **Medical Knowledge Expansion** — Medicinal plants, health resources
3. **Cultural Content Development** — Proverbs, stories, traditions
4. **Modular Tools Integration** — New API integrations
5. **Plugin Development** — Filters and tools for OpenWebUI

### Testing

Run tests with pytest:
```bash
pytest
```

For individual plugins:
```bash
pytest plugins/tools/scisearch/test_*.py
```

---

## License

This project is licensed under the GNU Affero General Public License v3.0 — see [AGPL-3.0.txt](./AGPL-3.0.txt).

<!-- END OF README -->
