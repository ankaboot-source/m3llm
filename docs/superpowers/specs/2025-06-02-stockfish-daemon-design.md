# Stockfish Daemon — Client/Serveur UCI via TCP

## Contexte

Actuellement, le plugin `chitranj` utilise `chess.engine.SimpleEngine.popen_uci("stockfish")`
pour lancer un processus Stockfish local à l'intérieur du conteneur OpenWebUI. Le fork
OpenWebUI (`ankaboot-source/open-webui`) n'inclut pas Stockfish dans son image Docker,
ce qui fait que le fallback Sunfish (pure Python, plus faible) est systématiquement utilisé.

## Objectif

Remplacer le lancement de processus local par un service Stockfish dédié dans
`docker-compose.yml`, exposé via UCI-over-TCP. Le plugin `chitranj` se connecte
à ce service en utilisant l'API native `asyncio` + `chess.engine.UciProtocol` au
lieu de `SimpleEngine.popen_uci()`.

## Architecture

```
┌─────────────────┐        UCI over TCP (port 4081)       ┌──────────────────┐
│  open-webui      │ ────────────────────────────────────> │  stockfish       │
│  (chitranj)      │                                       │  (socat + sf)    │
│  m3llm-net       │                                       │  m3llm-net       │
└─────────────────┘                                       └──────────────────┘
```

- **Service `stockfish`** : image Alpine avec `stockfish` + `socat`.
  `socat TCP-LISTEN:4081,fork,reuseaddr EXEC:stockfish` expose Stockfish sur le réseau Docker.
- **Plugin `chitranj`** : utilise `asyncio.open_connection()` + `chess.engine.UciProtocol`
  pour se connecter au service. Connexion persistante pendant la durée de vie du plugin.
- **Fallback Sunfish** : conservé si la connexion TCP à Stockfish échoue.

## Changements par fichier

### `docker-compose.yml`

Ajout du service `stockfish` :

```yaml
  stockfish:
    image: niklasf/stockfish:16
    container_name: m3llm-stockfish
    entrypoint: ["/bin/sh", "-c"]
    command:
      - "apk add --no-cache socat && socat TCP-LISTEN:4081,fork,reuseaddr EXEC:/usr/local/bin/stockfish,pty,stderr"
    restart: unless-stopped
    healthcheck:
      test: ["CMD", "nc", "-z", "localhost", "4081"]
      interval: 10s
      timeout: 5s
      retries: 3
      start_period: 5s
    networks:
      - m3llm-net
```

Notes :
- L'image `niklasf/stockfish:16` inclut Stockfish 16 dans `/usr/local/bin/stockfish`.
  Basé sur Alpine, on peut ajouter `socat` via `apk add`.
- Si l'image n'est pas disponible, alternative : `FROM alpine:3.20` + `apk add stockfish socat`.
  On peut utiliser un `build` local dans le docker-compose avec un petit Dockerfile.
- Port choisi : 4081 (arbitraire, non standard).

### `plugins/tools/chitranj/chitranj.py`

Refonte de `ChessEngine` :

1. **Suppression** de `popen_uci` et du constructeur basé sur `stockfish_path`.
2. **Nouveau constructeur** `ChessEngine(host, port)`.
3. **Connexion TCP asynchrone** via `asyncio.open_connection` + `chess.engine.UciProtocol`.
4. `play()` et `analyse()` deviennent `async` et utilisent `protocol.play()`/`protocol.analyse()`
   directement (API async native de python-chess).
5. `configure_difficulty()` envoie les options UCI via `protocol.send_line()`.
6. Gestion de reconnexion automatique si le socket est fermé.
7. `quit()` nettoie proprement (`transport.close()`).

Nouvelles valves (remplacent `stockfish_path`) :
- `stockfish_host: str = "stockfish"`
- `stockfish_port: int = 4081`

SunfishAdapterWrapper reste inchangé (fallback synchrone, les appels côté sunfish utilisent `asyncio.to_thread`).

### `plugins/tools/chitranj/test_unit.py` et `test_integration.py`

- **Unit tests** : mock `asyncio.open_connection` et `UciProtocol` pour tester l'initialisation,
  la configuration Elo, `play()`, `analyse()`, et le fallback Sunfish.
- **Integration tests** : lancer un serveur TCP local qui simule Stockfish (répond aux commandes UCI
  de base : `uci`, `uciok`, `isready`, `readyok`, `position`, `go`, `bestmove`).

### `AGENTS.md`

Ajouter une mention du service `stockfish` comme dépendance optionnelle pour le plugin chitranj.

## Gestion d'erreurs

Toutes les erreurs de connexion TCP et les timeouts UCI passent par `error_handler`
(conformément aux Coding Rules de AGENTS.md).

## Non-concernés

- Le fork `ankaboot-source/open-webui` n'est pas modifié.
- Le `sync_plugins.py` n'est pas modifié (le plugin est injecté comme avant).
- Les autres plugins ne sont pas impactés.
