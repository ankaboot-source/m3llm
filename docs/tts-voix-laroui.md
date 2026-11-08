# TTS Derja auto-hébergé — voix Laroui (Habibi-TTS) + gateway deux moteurs

> Statut : prototype validé à l'écoute (nov. 2026). Gateway `serve_tts.py` testé
> localement. Workspace non commité : `models/laroui-voice/` (gitignored — poids,
> audio source YouTube, scripts, README détaillé avec l'historique des itérations).

## Objectif

Remplacer le TTS cloud ElevenLabs d'Open WebUI par des voix **open source
auto-hébergées**, conformément aux principes de souveraineté numérique et de
préservation culturelle de m3llm. Cibles : **Open WebUI et LibreChat**.

## Architecture à trois étages

Un seul service HTTP OpenAI-compatible (`/v1/audio/speech`) expose les deux moteurs
comme **voix sélectionnables** — nécessaire car LibreChat n'accepte qu'un unique
provider TTS (mais une liste de voix), tout comme Open WebUI.

| Usage | Voix | Moteur | Latence (serveur prod 16c) |
|---|---|---|---|
| **Tchat interactif** | `chat-m1..m5`, `chat-f1..f5` | Supertonic-3 (ONNX 99M, `lang=na`) | **~1 s** par phrase (mesuré en local) |
| **Lecture à la demande** | `laroui` | Habibi-TTS Unified `--dialect TUN`, nfe 12 | ~2 s de calcul par s d'audio + fenêtre de référence 7,5 s |
| **Contes pré-générés** (batch nuit) | `laroui-hq` | Habibi-TTS nfe 32 | ~5,6 s de calcul par s d'audio — latence invisible en batch |

« Léger décalage » accepté pour la lecture : la voix Laroui n'est **pas** une voix de
tchat temps réel (la diffusion F5 sur CPU ne descend pas sous ~1,5-2 s d'audio généré
par seconde d'audio, quel que soit le réglage) ; elle sert le contenu patrimonial et
la lecture posée. Un silence de tête de 0,3 s (`LAROUI_LEAD_SILENCE`) cale le début
de lecture.

## La voix Laroui — recette validée

- **Modèle** : [`SWivid/Habibi-TTS`](https://huggingface.co/SWivid/Habibi-TTS) Unified
  (fine-tune F5-TTS ~336M, X-LANCE/SJTU) — conditionnement dialecte **explicite**
  `TUN`. Poids CC-BY-NC-SA-4.0, code MIT. (Le fine-tune communautaire
  `Ghazouaniwala/silma-tts-derja` 150M, CC-BY-NC-4.0, a servi de première base —
  dépassé par Habibi sur tous les plans, gardé en secours.)
- **Référence** : 7,5 s de narration continue d'Abdelaziz Laroui (35,65–43,15 s de la
  vidéo YouTube `SB4-NU6PX-Y`, `highpass=f=80` seul — jamais de lowpass) +
  `ref_text` = transcription **exacte** par ASR tunisien
  (`TuniSpeech-AI/whisper-tunisian-dialect`).
- **Règle d'or : référence < 8 s**. Avec 20 s (hors distribution pour F5/SILMA),
  l'alignement texte/audio dérive → bégaiement, débit « fatigué ». Avec 7,5 s de
  parole continue : contenu quasi intégral, débit vivant ~12 car./s.
- **Paramètres** : ≤ 2 phrases par appel en interactif (le batch chunk-e avec
  cross-fade), `speed 1.0`.

### Qualité mesurée (ECAPA-TDNN cosine vs référence 20 s ; contrôles : archive
### réelle Laroui 0,785, autre locuteur 0,02-0,10)

| Config | s-CPU / s audio | ECAPA | Contenu (ASR tunisien) |
|---|---|---|---|
| Habibi nfe32 (`laroui-hq`) | 64 | **0,850** | intégral |
| Habibi nfe16 | 33 | 0,796 | intégral |
| **Habibi nfe12 (`laroui`) — validé à l'écoute** | ~24 | 0,751 | intégral, articulation à peine floue |
| Habibi nfe8 | ~16 | 0,543 ✗ | F0 effondrée (290 Hz vs 163), incorrigible en post-traitement |
| silma-tts-derja nfe32 | 36 | 0,701 | 2-3 premiers mots parfois avalés |

Coût d'inférence Habibi linéaire en nfe : **2,0 s-CPU par étape et par seconde
d'audio** (mesures croisées nfe32/nfe16). F5 diffuse sur la fenêtre
référence+généré : les textes courts paient les 7,5 s de référence (d'où ~25 s pour
3 s d'audio en nfe12 ; les textes longs amortissent).

## La voix de tchat — Supertonic-3

- [`Supertone/supertonic-3`](https://huggingface.co/Supertone/supertonic-3) : 99M,
  ONNX, 31 langues dont arabe (CER 2,14), 44,1 kHz, 10 voix (M1-M5/F1-F5), mode
  `lang=na` language-agnostic qui encaisse le code-switching fr/derja. Poids
  OpenRAIL-M, code MIT. ⚠️ Projet **archivé** (gelé) — épingler la révision HF.
- Mesuré en local : **0,6-1,0 s** pour une phrase de 3 s d'audio, serveur résident
  (RTF ~0,2-0,3), sans torch (onnxruntime pur) → idéal CPU modeste.
- Limite : arabe MSA-leaning sur texte derja (accent fus'ha) — accepté pour le tchat
  (vitesse prioritaire) ; la voix patrimoniale reste Laroui pour la lecture.
- Alternative étudiée : **Nabra** (Kokoro-82M MSA, Apache-2.0, RTF 0,02-0,095, ONNX
  int8 sherpa-onnx) — exige un pipeline de diacritisation (CATT/camel-tools) ;
  gardée en réserve. **Aucun TTS tunisien léger public n'existe** (LinTO n'a servi
  qu'à l'ASR, TunArTTS sans poids publiés, Lahgtna sans Tunisie) ; voie d'avenir :
  distiller un « Nabra-TUN-7M » communautaire (recette publique + corpus LinTO 93 h
  et TunArTTS 10,5 h disponibles).

## Gateway `serve_tts.py`

`models/laroui-voice/serve_tts.py` — FastAPI/uvicorn, charge les deux moteurs une
fois (démarrage ~9 s poids en cache, ~60 s à froid), inférence sérialisée par lock
global, `TTS_THREADS` threads torch/ONNX. Endpoints : `POST /v1/audio/speech`
(mp3/wav/flac, `speed`, garde `MAX_INPUT_CHARS=3000`), `GET /v1/voices`,
`GET /health`. Auth bearer optionnelle (`TTS_API_KEY`). Monkey-patch
`torchaudio.load`→soundfile intégré (torchcodec cherche CUDA même sans GPU) — le
service est portable sur une installation serveur fraîche, **sans patch manuel de
site-packages**. Mode batch pour les contes :

```bash
python serve_tts.py --batch conte.txt conte_laroui.wav --voice laroui-hq
```

## Déploiement serveur prod (16 cœurs, 23 Go RAM — vérifié nov. 2026)

Le gateway est packagé comme **service compose `tts`** (`Dockerfile.tts` +
`tts/serve_tts.py`), intégré au pipeline CI existant : un push touchant
`docker-compose.yml`, `Dockerfile*` ou `tts/**` déclenche `deploy.yml`, qui
clone/reset le repo dans `~/m3llm-prod` puis `docker compose up -d --build`.
Le build installe torch CPU + f5-tts + supertonic + habibi (`--no-deps`).

```bash
# 1. ONE-SHOT — référence voix Laroui (audio copyrighté, JAMAIS dans git ;
#    stocké comme actif de la release PRIVÉE `laroui-ref-v1` du repo).
#    GitHub → Actions → « Deploy TTS Laroui Reference » → Run workflow :
#    le serveur télécharge les actifs, redémarre tts, vérifie "habibi":true
#    et une synthèse laroui de bout en bout. Idempotent — à relancer après
#    tout rebuild serveur. (Alternative avec SSH direct depuis le poste de
#    dev : scripts/deploy_tts_ref.sh <user@host> [port])

# 2. Déclencher le deploy (CI) : committer/pousser docker-compose.yml + tts/**.
#    Le premier `up` télécharge ~1,7 Go depuis HF dans le volume tts-hf-cache
#    (Habibi Unified + vocos + Supertonic-3). start_period=900s le tolère.

# 3. Vérifier (depuis le serveur — pas de port publié, passer par docker exec) :
ssh <user@host> 'cd ~/m3llm-prod && docker compose logs --tail 20 tts'
ssh <user@host> 'docker exec m3llm-tts curl -s http://127.0.0.1:8787/health'
#    → {"status":"ok","habibi":true,"voices":["laroui","laroui-hq","chat-*",...]}
```

Le conteneur monte `./models/laroui-ref:/ref:ro` ; **sans ces fichiers il démarre
en mode dégradé** (voix `chat-*` servies, `laroui*` → 503) au lieu de crasher —
donc l'ordre 1./2. n'est pas bloquant. `TTS_THREADS=8` (défaut) laisse la moitié
des cœurs à Open WebUI, whisper STT, SearXNG. Réseau interne `m3llm-net` seul
(pas de port publié) ; les UI l'atteignent par le nom de service `tts:8787`.
La clé bearer du gateway = `${AUDIO_TTS_API_KEY}` (secret déjà injecté par CI).

<details><summary>Alternative bare-metal (hors compose, venv + systemd)</summary>

```bash
# Fichiers : tts/serve_tts.py + models/laroui-ref/{ref4_short.wav,ref4_asr_tn.txt}
# → /opt/m3llm-tts/  (~4 Go RAM résidents : Habibi 3,4 + Supertonic 0,5)
python3 -m venv /opt/m3llm-tts/.venv
/opt/m3llm-tts/.venv/bin/pip install torch torchaudio --index-url https://download.pytorch.org/whl/cpu
/opt/m3llm-tts/.venv/bin/pip install f5-tts supertonic fastapi "uvicorn[standard]" soundfile
/opt/m3llm-tts/.venv/bin/pip install --no-deps habibi-tts   # son pin torch<2.9 est intenable
TTS_THREADS=8 TTS_PORT=8787 TTS_API_KEY=<clé> \
  LAROUI_REF_AUDIO=/opt/m3llm-tts/ref4_short.wav \
  LAROUI_REF_TEXT_FILE=/opt/m3llm-tts/ref4_asr_tn.txt \
  /opt/m3llm-tts/.venv/bin/python serve_tts.py
```
Unit systemd : working dir `/opt/m3llm-tts`, variables ci-dessus,
`Restart=on-failure`, `Nice=5`.
</details>

### LibreChat (`librechat/librechat.yaml`)

**Câblé en prod** (8 nov. 2026, migration #244 aboutie — stack compose
`librechat/`, image épinglée `v0.8.9-rc1`, api sur `m3llm-net`) :

```yaml
speech:
  tts:
    # exemption SSRF OBLIGATOIRE pour destination privée — host:port exact,
    # aligné sur le nom de service compose (pas d'URL, pas de CIDR).
    allowedAddresses: ["tts:8787"]
    # >= 4096 caractères, LibreChat découpe en chunks de 1000 synthétisés
    # séquentiellement — borne anti-saturation du gateway (surtout laroui).
    maxInputChars: 3000
    openai:
      # URL COMPLÈTE : LibreChat l'utilise telle quelle (il n'ajoute PAS
      # /audio/speech, contrairement à Open WebUI qui complète la base).
      url: "http://tts:8787/v1/audio/speech"
      apiKey: "${AUDIO_TTS_API_KEY}" # interpolation env du conteneur api
      model: "m3llm-tts"             # ignoré — le gateway route par voix
      voices: ["chat-m1", "chat-f1", "laroui", "laroui-hq"]
  speechTab:
    textToSpeech:
      engineTTS: "external"
      voice: "chat-m1" # défaut stable : sans voix connue du serveur,
      #                  LibreChat en tire une AU HASARD dans `voices`
      cacheTTS: true
      automaticPlayback: false
```

Détails vérifiés dans les sources du tag épinglé (`v0.8.9-rc1`) :

- un seul provider TTS autorisé par section — d'où le gateway multi-voix ;
- `AUDIO_TTS_API_KEY` passé dans l'env du conteneur api
  (`librechat/docker-compose.librechat.yml`) pour l'interpolation `${...}` —
  même clé que le service `tts` du compose racine, aucun secret GitHub en plus ;
- LibreChat n'envoie pas de `response_format` → défaut gateway **mp3**,
  exactement le `Content-Type: audio/mpeg` annoncé au navigateur ;
- garde SSRF au moment de la connexion (`applySSRFSafeAgentIfDirect`) : les
  adresses privées sont bloquées sans l'exemption `host:port` exacte ;
- STT non configuré (le shim whisper reste P2.6) → le micro retombe sur le
  moteur du navigateur (Web Speech API), sans erreur ;
- vérification bout en bout : workflow one-shot
  `.github/workflows/verify_librechat_tts.yml` (JWT forgé dans le conteneur,
  `POST /api/files/speech/tts/manual` en chat-m1 et laroui, `GET .../voices`).
  Exécuté le 8 nov. 2026 : **ALL CHECKS PASSED** — chat-m1 200 `audio/mpeg`
  94 Ko, laroui 200 `audio/mpeg` 20 Ko, dropdown client
  `["chat-m1","chat-f1","laroui","laroui-hq"]`. Piège connu : le middleware
  `uaParser` de LibreChat rejette tout UA non-navigateur sur `/api/files/*`
  (« Illegal request ») — les tests serveur doivent envoyer un vrai UA.

**Contrat zero-config** (issue #272 — l'utilisateur ne doit RIEN régler) :

- Mécanisme (vérifié dans les sources `v0.8.9-rc1`) : `atomWithLocalStorage`
  n'écrit dans le localStorage que sur **modification** ;
  `useSpeechSettingsInit` (monté via `useAppStartup`) applique les défauts
  `speechTab` servis par `/api/files/speech/config` **seulement si la clé est
  absente**. Un profil neuf reçoit donc `engineTTS=external` + `voice=chat-m1`
  automatiquement, sans ouvrir les réglages.
- Migration des profils pollués : **abandonnée** (décision propriétaire —
  aucun utilisateur existant au câblage ; tous les profils seront neufs).
- Garantie anti-tirage-aléatoire : `engineTTS` et `voice` sont appliqués
  atomiquement depuis la même réponse ; le dropdown « external »
  (`ExternalVoiceDropdown`) n'expose que les voix du gateway — l'état incohérent
  « voix navigateur + moteur externe » est inatteignable via l'UI. Trou résiduel
  théorique (bascule manuelle du moteur pendant un échec de fetch config →
  `voice=''` → le serveur tire au hasard dans la liste) : inatteignable en
  l'absence d'utilisateurs préexistants ; le repli aléatoire serveur reste le
  dernier filet, jamais atteint par le chemin par défaut.
- E2E navigateur : `.github/workflows/verify_librechat_tts_browser.yml`
  (Playwright depuis le runner, URL publique, compte synthétique
  `tts-e2e-*@m3llm.local` jetable) — inscription UI → assert des défauts dans
  localStorage **sans aucune interaction réglages** → requête read-aloud au
  format exact du client (FormData multipart + Bearer) → `audio/mpeg`.
  Exécuté le 8 nov. 2026 (run 42524350544) : **ALL BROWSER CHECKS PASSED** —
  localStorage du profil neuf `{"engineTTS":"external","voice":"chat-m1",
  "cacheTTS":true,"automaticPlayback":false}`, `/config/get` 200, `POST
  /api/files/speech/tts/manual` 200 `audio/mpeg` 104 738 o.

**Quirks `v0.8.9-rc1` découverts par l'E2E** (pièges pour tout test futur) :

- `POST /api/auth/register` **n'auto-login pas** sur ce déploiement : le
  formulaire de connexion se re-rend sur `/c/new` (URL trompeuse) — le
  détecter par la **présence du champ `#password`**, jamais par l'URL, puis
  se logger explicitement.
- La vraie route config speech du client est **`/api/files/speech/config/get`**
  (`/api/files/speech/config` → 404).
- L'access token vit **en mémoire** (`axios.defaults.headers.Authorization`
  via `setTokenHeader`), pas dans localStorage ; le refresh est un cookie
  httpOnly. Une sonde JS doit capturer l'en-tête `Authorization` des requêtes
  de l'app ou appeler `POST /api/auth/refresh` — jamais lire un token
  hypothétique dans localStorage.

### Open WebUI

**Bascule effectuée en prod** (7 nov. 2026) via le workflow one-shot
`.github/workflows/switch_openwebui_tts.yml` (re-exécutable) : la config audio
vit en **base** (clés `audio.tts.*`, les env ne seedent que l'absent) — le
workflow s'authentique en admin (signin, sinon JWT forgé avec
`WEBUI_SECRET_KEY`), écrit `engine=openai`, base `http://tts:8787/v1`
(Open WebUI ajoute `/audio/speech`), clé = `AUDIO_TTS_API_KEY`, model
`m3llm-tts`, voix `chat-m1`, en round-trippant le STT whisper à l'identique,
puis teste `/api/v1/audio/speech` en chat-m1 et laroui.

Équivalent manuel : Admin → Paramètres → Audio → TTS, moteur
OpenAI-compatible, URL `http://tts:8787/v1`, clé = `AUDIO_TTS_API_KEY`, voix
`chat-m1` (tchat) ou `laroui` / `laroui-hq` (lecture). Les variables
`.env.example` (`AUDIO_TTS_ENGINE=openai`, `AUDIO_TTS_OPENAI_API_BASE_URL`,
`AUDIO_TTS_OPENAI_API_KEY` injectée par `generate_env.sh`) couvrent les
installations fraîches.

⚠️ Voix par utilisateur : si un compte a une voix ElevenLabs sauvegardée dans
ses réglages personnels, le read-aloud l'enverra telle quelle (le gateway
répondra 400 « voix inconnue ») — re-sélectionner `chat-m1`/`laroui` dans les
réglages audio du compte.

## Éthique & licences

- Abdelaziz Laroui (1940–1985) : usage = **préservation culturelle** (m3llm).
  Ne jamais faire tenir à cette voix des propos trompeurs ; toujours signaler
  l'audio comme généré par IA. Audio source YouTube : gardé hors git.
- Poids non commerciaux : Habibi Unified **CC-BY-NC-SA-4.0**, silma-derja
  CC-BY-NC-4.0 — compatible usage culturel m3llm. Supertonic-3 : OpenRAIL-M
  (auto-hébergement sans restriction pratique). Pour du commercial : modèles
  Apache-2.0 uniquement (Habibi ALG/EGY/IRQ/MAR/MSA — pas de tunisien ; ou
  fine-tune sur LinTO CC-BY).

## Reproduction (workspace local)

```bash
cd models/laroui-voice
.venv-tts/bin/python serve_tts.py                    # gateway (2 moteurs)
.venv-tts/bin/python serve_tts.py --batch t.txt o.wav --voice laroui-hq
# contrôles qualité
.venv-tts/bin/python verify_one.py output/x.wav      # ASR contenu (tunisien)
.venv-tts/bin/python sim_score2.py candidates2/ref3_hassriya.wav output/x.wav  # ECAPA
```

## Suite possible

1. ✅ **Déployé et câblé sur les DEUX interfaces** (nov. 2026) : service
   compose `tts` (deploy.yml), référence via `deploy_tts_ref.yml` (release
   privée `laroui-ref-v1`), bascule Open WebUI via `switch_openwebui_tts.yml`
   (tests bout en bout chat-m1 3,8 s / laroui 76 s), LibreChat via
   `speech.tts` dans `librechat/librechat.yaml` (deploy-librechat.yml,
   vérification one-shot `verify_librechat_tts.yml`).
2. STT Derja en face (LinTO ASR / whisper-tunisian déjà en prod en ct2) pour un
   pipeline vocal complet.
3. Batch de contes Laroui (corpus حكّايات) pré-générés la nuit en `laroui-hq`.
4. Veille « Nabra-TUN » : recette de distillation publique + données tunisiennes
   disponibles → voix derja légère quand un fine-tune communautaire aboutit.
5. Écoute humaine + mini-MOS interne avant exposition utilisateur.
