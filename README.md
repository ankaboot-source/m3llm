<!-- START OF README -->

<p align="center">
  <img src="static/assets/m3llm-avatar.png" alt="m3llm Logo" width="150"/>
</p>

<h1 align="center">m3llm - Tunisian Chat Agent</h1>

<p align="center">
  <strong>A Tunisian Chat Agent for Cultural Sovereignty & Privacy-First AI</strong>
  <audio controls autoplay><source src="static/audio/greeting.mp3" type="audio/mpeg"></audio>
</p>

## Why m3llm? ☀️

**m3llm** is a self-hosted Tunisian Chat Agent that represents a decolonial approach to AI - reclaiming our digital sovereignty while preserving our linguistic and cultural identity through modern large language models.

### Core Principles

- **Digital Sovereignty**: Self-hosted infrastructure, no cloud dependencies
- **Privacy-by-Design**: PII protection via integrated Litellm + anti-toxic behavior filtering
- **Cultural Preservation**: Tunisian dialect (MSA), local knowledge bases + popular proverbs/stories
- **Open Source**: AGPLv3 licensed, community-driven development

## Features ⌀

- **Language Support**: Tunisian Arabic dialect with MSA fallback
- **Auto-Translator**: MSA to Tunisian dialect translation module
- **Cultural Filters**: Tunisian holidays, local wisdom, Islamic tools
- **Knowledge Base**: Local plant database, football info, health guides + proverbs/stories
- **Security Stack**: Fail2Ban + Caddy + multi-router architecture
- **Anti-Toxic Behavior**: Content filtering for harmful language

## Quick Start 🐟

```bash
# Clone and setup
git clone https://github.com/ankaboot-source/m3llm.git
cd m3llm

# Configure environment
cp config/.env.example .env
# Edit .env with your API keys

# Install dependencies
pip install litellm pydantic aladhan hijridate

# Run (Docker setup coming soon)
python main.py
```

## Project Structure 📍

```
m3llm/
├── config/           # System configuration & environment
├── plugins/          # Modular tools & filters
│   ├── filters/      # Cultural filters (holidays, MSA)
│   └── tools/        # Specialized tools (sports, health, plants)
├── static/           # Assets & avatars
├── knowledge/        # Local knowledge bases
└── infra/            # Infrastructure configs
```

## Available Tools 🛠️

| Tool | Description | Status |
|------|-------------|--------|
| `scisearch` | Scientific research tool | ✅ |
| `gardener` | Maghreb plant database | ✅ |
| `football_tunisia` | Tunisian football data | ✅ |
| `tunisian_news` | Local news aggregator | ✅ |
| `conseil_sante_tunisie` | Health advice tool | ✅ |
| `tunisian_islamic_tools` | Prayer times, Ramadan | ✅ |
| `proverbs_stories` | Traditional proverbs/stories | ✅ |

## Technical Stack 📌

- **Multi-Router Architecture**: Routes queries to appropriate tools based on language/dialect
- **PII Protection**: Litellm + custom toxic behavior filtering
- **Local Processing**: No external data leakage

## Deployment Options 🛫

### Docker (Recommended)
```bash
# Docker setup available in [docs/deployment.md](docs/deployment.md)```

### Manual Installation
See [docs/deployment.md](docs/deployment.md) for detailed instructions.

## Contributing 🢝

We welcome contributions that align with our decolonial and privacy values:

1. Fork & create feature branch
2. Ensure AGPLv3 compliance
3. Add cultural/tools modules in `plugins/` (add proverbs/stories tool)
4. Submit PR with clear documentation

## License 📖

This project is licensed under **AGPLv3** - see [LICENSE](LICENSE) for details.

## Connect With Us 🌏

- GitHub: [@ankaboot-source](https://github.com/ankaboot-source)
- Built with ❤️ for the Tunisian community

---

<p align="center">
  <em>Making AI serve our communities, not exploit them.</em>
</p>