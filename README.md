# m3llm - Agent Chat Tunisien

Agent chat tunisien basé sur OpenWebUI-LiteLM, enrichi de plugins et scripts orientés tunisiens.

## Structure

```
m3llm/
├── config/
│   ├── .env.example    # Variables d'environnement (copier vers .env)
│   └── SYSTEM_PROMPT.md # Identité et prompt système m3llm
├── plugins/
│   ├── filters/      # Filtres OpenWebUI
│   │   ├── tunisian_holiday_filter/
│   │   ├── msa_tunisien_filter/
│   │   └── wisdom/
│   ├── pipes/        # Pipes OpenWebUI
│   │   └── gardener/
│   └── tools/       # Outils
│       └── scisearch/
├── assets/
│   ├── logo.png
│   └── greetings_cache.json
├── docker/          # Config Docker (à venir)
└── infra/          # Config Infrastructure (nginx, etc.)
```

## Installation

1. Cloner le repo
2. Copier `config/.env.example` vers `.env` et ajouter vos clés API
3. Installer les dépendances Python si nécessaire

## Dépendances

- `hijridate` - Conversion calendrier hijri
- `aladhan` - Horaires de prière
- `pydantic` - Validation de configuration

## Plugins

### Filters

- **tunisian_holiday_filter**: Vœux pour les fêtes tunisiennes et islamiques
- **msa_tunisien_filter**: Filtre MSA tunisien

### Pipes

- **gardener**: Recherche de plantes maghrébines via Trefle API

### Tools

- **scisearch**: Recherche scientifique

## License

MIT