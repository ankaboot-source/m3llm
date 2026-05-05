<!-- START OF README -->


<p align="center">
  <img src="static/assets/m3llm-avatar.png" alt="m3llm Logo" width="150"/>
</p>

<h1 align="center">m3llm - معلّم</h1>

## Why m3llm?

**m3llm** is a self-hosted Tunisian Chat Agent that represents a decolonial approach to AI - reclaiming our digital sovereignty while preserving our linguistic and cultural identity through modern large language models.

### Core Principles

- **Digital Sovereignty**: Self-hosted infrastructure, no cloud dependencies
- **Privacy-by-Design**: PII protection via integrated Litellm + anti-toxic behavior filtering
- **Cultural Preservation**: Tunisian dialect (MSA), local knowledge bases + popular proverbs/stories
- **Open Source**: AGPLv3 licensed, community-driven development

## Features

- **Language Support**: Tunisian Arabic dialect with MSA fallback & auto-translation
- **Medicinal Knowledge**: General medicine & natural remedies database
- **Cultural Resources**: Tunisian holidays, local wisdom, Islamic tools + proverbs/stories
- **Security Stack**: Fail2Ban + Caddy + multi-router architecture
- **Content Safety**: Toxicity detection & cultural context analysis

## Knowledge Base 📚

### Knowledge Modules
- **Proverbs & Stories**: Traditional Tunisian wisdom and folktales
- **Medicinal Plants**: Local flora with therapeutic uses
- **Cultural Practices**: Ramadan traditions, Tunisian holidays
- **Local Folklore**: Regional myths and historical anecdotes

All content is carefully curated to maintain cultural authenticity while ensuring modern relevance and accessibility.

## Deployment Options 🛫

### Multi-Agent Architecture
- **Routing System**: Smart query routing based on:
  - Language detection (MSA/Tunisian Arabic)
  - Content sensitivity analysis
  - Cultural context matching
- **Privacy Layers**:
  - Real-time PII masking
  - Content moderation pipeline
  - Local data encryption

## Contributing

We welcome contributions that align with our decolonial and privacy values:

1. **Documentation Improvements**
2. **Medical Knowledge Expansion**
3. **Cultural Content Development**
4. **Modular Tools Integration**


## Technical Implementation 🧠

### Plugin Architecture
- **Modular System**: Plugins for:
  - Cultural filters
  - Specialized tools
  - Knowledge modules
- **Knowledge Integration**:
  - Semantic search across knowledge bases
  - Context-aware response generation
  - Cultural context preservation

##  Adding environment variables

This step is required to persist UI and system configurations for LiteLLM and OpenWebUI

### Source:

LiteLLM
- https://docs.litellm.ai/docs/proxy/config_settings


OpenWebUI
- https://docs.openwebui.com/reference/env-configuration/



### Sensitive variables

1- Add your secret variable to [.env.example](https://github.com/ankaboot-source/m3llm/blob/main/.env.example) (MUST HAVE `YOUR_` PREFIX)

Example:

`LITELLM_MASTER_KEY=YOUR_LITELLM_MASTER_KEY`

2- Add the secret value to GitHub secrets

3- Pass the secret to the [deployment workflow](https://github.com/ankaboot-source/m3llm/blob/main/.github/workflows/deploy.yml) (Follow the examples found in same workflow)

### Non secret variables

- Add the plain value of your variable directly to [.env.example](https://github.com/ankaboot-source/m3llm/blob/main/.env.example)

Example: 

`WEBUI_NAME=m3llm`
