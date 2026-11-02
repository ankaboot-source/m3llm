# Voix Derja clonée — Abdelaziz Laroui (silma-tts-derja)

> Statut : prototype validé objectivement (nov. 2026). Workspace local non commité :
> `models/laroui-voice/` (gitignored — poids, audio source YouTube, scripts, README détaillé).

## Objectif

Remplacer à terme le TTS cloud ElevenLabs d'Open WebUI par une voix **tunisienne,
open source et auto-hébergée**, conformément aux principes de souveraineté numérique
et de préservation culturelle de m3llm. Première réalisation : clonage zero-shot de la
voix du conteur **Abdelaziz Laroui** (حكّايات, patrimoine oral tunisien) à partir d'un
extrait de 20 s.

## Stack

| Brique | Choix | Licence |
|---|---|---|
| TTS | [`Ghazouaniwala/silma-tts-derja`](https://huggingface.co/Ghazouaniwala/silma-tts-derja) — fine-tune F5-TTS/SILMA 150M sur corpus LinTO tunisien (~93 h) | poids **CC-BY-NC-4.0**, code MIT |
| Clonage | zero-shot F5 : référence = 20 s de narration Laroui (vidéo YouTube `hWx0Wsvp_1k`, segment 5:00–15:00, passage sélectionné par détection de silences) | — |
| ASR (vérif. contenu) | `TuniSpeech-AI/whisper-tunisian-dialect` (large-v2 fine-tuné) | cc-by-nc (usage outil) |
| Similarité vocale (vérif. timbre) | SpeechBrain ECAPA-TDNN (voxceleb) | Apache-2.0 |
| Runtime | CPU only (16 cœurs), Python 3.14, torch 2.15+cpu — ~2,5 min/extrait | — |

Patches nécessaires sur silma-tts (détaillés dans `models/laroui-voice/README.md`) :
imports NeMo/CATT rendus optionnels (pas de wheel py3.14), `torchaudio.load` → soundfile
(torchcodec incompatible ffmpeg système), limite de référence 8,05 s → 20,5 s,
`ckpt_file`/`vocab_file` honorés par le constructeur.

## Résultats

- **Livrable** : `models/laroui-voice/output/laroui_derja_FINAL.wav` (11,5 s) —
  salutation + ouverture de conte en Derja, voix clonée.
- **Similarité vocale ECAPA (cosine vs extrait Laroui)** : clones **0,53–0,60** ;
  contrôle positif (autre segment réel de Laroui, audio archive) 0,47 ;
  contrôle négatif (autre locuteur) 0,02 → **timbre fidèlement capté**.
- **Contenu** : vérifié par ASR tunisien ; défauts connus du modèle 150M
  (mots avalés si durée sous-estimée → `speed=0.8` ; fuite du texte de référence en
  fin de génération → phrases courtes + coupe par word-timestamps).

## Reproduction

```bash
cd models/laroui-voice
.venv-tts/bin/python gen_param.py output/x.wav "texte en derja" 32 42 0.8
.venv-tts/bin/python verify_one.py output/x.wav     # ASR contenu
.venv-tts/bin/python sim_score.py output/x.wav      # similarité timbre
```

## Éthique & licences

- Abdelaziz Laroui (1940–1985) : usage = **préservation culturelle** (m3llm).
  Ne jamais faire tenir à cette voix des propos trompeurs ; toujours signaler
  l'audio comme généré par IA. Audio source YouTube : gardé hors git.
- Poids du modèle **CC-BY-NC-4.0** : usage non commercial. Pour une redistribution
  commerciale, basculer sur un modèle Apache-2.0 (ex. base `silma-ai/silma-tts`,
  ou fine-tuner sur le corpus LinTO CC-BY) — voir l'étude voices dans l'historique
  de cette doc.

## Suite possible

1. Servir le modèle derrière un endpoint OpenAI-compatible (F5/silma → FastAPI)
   et brancher le TTS d'Open WebUI dessus (remplacement d'ElevenLabs, config-only).
2. STT Derja en face (LinTO ASR / whisper-tunisian) pour un pipeline vocal complet.
3. Écoute humaine + mini-MOS interne avant toute exposition utilisateur.
