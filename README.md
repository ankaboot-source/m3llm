<!-- START OF README -->

<p align="center">
  <img src="static/assets/m3llm-avatar.png" alt="m3llm Logo" width="150"/>
</p>

<h1 align="center">m3llm - Agent Chat Tunisien</h1>

<p align="center">
  <strong>A Tunisian LLM Agent for Cultural Sovereignty & Privacy-First AI</strong>
</p>

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-AGPL-blue.svg" alt="License: AGPLv3"></a>
  <a href="https://github.com/ankaboot-source/m3llm/stargazers"><img src="https://img.shields.io/github/stars/ankaboot-source/m3llm?style=social" alt="Stars"></a>
  <a href="https://github.com/ankaboot-source/m3llm/network/members"><img src="https://img.shields.io/github/forks/ankaboot-source/m3llm?style=social" alt="Forks"></a>
</p>

## Why m3llm? 🌍

**m3llm** is a privacy-first, self-hosted LLM agent built for the Tunisian community. It represents a **decolonial approach** to AI - reclaiming our digital sovereignty while preserving our linguistic and cultural identity.

### Core Principles

- **Digital Sovereignty**: Self-hosted infrastructure, no cloud dependencies
- **Privacy-by-Design**: PII protection via integrated Litellm, local processing
- **Cultural Preservation**: Tunisian dialect (MSA), local knowledge bases
- **Open Source**: AGPLv3 licensed, community-driven development

## Features ⚡

- **Language Support**: Tunisian Arabic dialect with MSA fallback
- **Cultural Filters**: Tunisian holidays, local wisdom, Islamic tools
- **Knowledge Base**: Local plant database, football info, health guides
- **Security Stack**: Fail2Ban + Caddy for production deployment
- **PII Protection**: Built-in anonymization via Litellm

## Quick Start 🚀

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

## Project Structure 📂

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

## Available Tools 🔧

| Tool | Description | Status |
|------|-------------|--------|
| `scisearch` | Scientific research tool | ✅ |
| `gardener` | Maghreb plant database | ✅ |
| `football_tunisia` | Tunisian football data | ✅ |
| `tunisian_news` | Local news aggregator | ✅ |
| `conseil_sante_tunisie` | Health advice tool | ✅ |
| `tunisian_islamic_tools` | Prayer times, Ramadan | ✅ |

## Security & Privacy 🛡️

Built with enterprise-grade security for self-hosted deployments:

- **Fail2Ban**: Brute-force attack protection
- **Caddy**: Modern reverse proxy with TLS
- **Litellm PII Masking**: Automatic sensitive data redaction
- **Local Processing**: No external data leakage

## Deployment Options 🏗️

### Docker (Recommended)
```bash
# Coming soon - docker-compose.yaml by contributor
docker-compose up -d
```

### Manual Installation
See [docs/deployment.md](docs/deployment.md) for detailed instructions.

## Contributing 🤝

We welcome contributions that align with our decolonial and privacy values:

1. Fork & create feature branch
2. Ensure AGPLv3 compliance
3. Add cultural/tools modules in `plugins/`
4. Submit PR with clear documentation

See [CONTRIBUTING.md](CONTRIBUTING.md) for guidelines.

## License 📚

This project is licensed under **AGPLv3** - see [LICENSE](LICENSE) for details.

## Connect With Us 🌐

- GitHub: [@ankaboot-source](https://github.com/ankaboot-source)
- Built with ❤️ for the Tunisian community

---

<p align="center">
  <em>Making AI serve our communities, not exploit them.</em>
</p>