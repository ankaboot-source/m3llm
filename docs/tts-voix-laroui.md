# Voix Derja clonée — Abdelaziz Laroui (silma-tts-derja / Habibi-TTS)

> Statut : prototype validé à l'écoute (nov. 2026), deux modèles comparés.
> Workspace local non commité : `models/laroui-voice/` (gitignored — poids, audio
> source YouTube, scripts, README détaillé avec l'historique complet des itérations).

## Objectif

Remplacer à terme le TTS cloud ElevenLabs d'Open WebUI par une voix **tunisienne,
open source et auto-hébergée**, conformément aux principes de souveraineté numérique
et de préservation culturelle de m3llm. Première réalisation : clonage zero-shot de la
voix du conteur **Abdelaziz Laroui** (حكّايات, patrimoine oral tunisien) à partir d'un
extrait de la vidéo YouTube `SB4-NU6PX-Y` (حكاية الحسرية).

## Stack

| Brique | Choix | Licence |
|---|---|---|
| TTS n°1 | [`Ghazouaniwala/silma-tts-derja`](https://huggingface.co/Ghazouaniwala/silma-tts-derja) — fine-tune F5-TTS/SILMA **150M** sur corpus LinTO tunisien (~93 h), via la lib [`SILMA-AI/silma-tts`](https://github.com/SILMA-AI/silma-tts) | poids **CC-BY-NC-4.0**, code MIT |
| TTS n°2 | [`SWivid/Habibi-TTS`](https://huggingface.co/SWivid/Habibi-TTS) Unified — fine-tune F5-TTS **~336M** (X-LANCE/SJTU, les auteurs de F5), conditionnement explicite `--dialect TUN` | poids **CC-BY-NC-SA-4.0**, code MIT |
| Clonage | zero-shot F5 : référence = **7,5 s de narration continue** de Laroui (35,65–43,15 s de `SB4-NU6PX-Y`, `highpass=f=80` seul — pas de lowpass) + `ref_text` = transcription **ASR tunisien** exacte du même extrait | — |
| ASR (vérif. contenu + ref_text) | `TuniSpeech-AI/whisper-tunisian-dialect` (large-v2 fine-tuné) | cc-by-nc (usage outil) |
| Similarité vocale (vérif. timbre) | SpeechBrain ECAPA-TDNN (voxceleb) | Apache-2.0 |
| Runtime | CPU only, Python 3.14, torch 2.15+cpu | — |

Patches nécessaires (détaillés dans `models/laroui-voice/README.md`) : imports
NeMo/CATT rendus optionnels (pas de wheel py3.14), `torchaudio.load` → soundfile
(torchcodec cherche `libnvrtc.so.13`, absent sans GPU) — **dans les deux libs**,
`ckpt_file`/`vocab_file` honorés par le constructeur silma, `habibi-tts` installé en
`--no-deps` (son pin `torch<2.9` est intenable sur py3.14).

## Recette clé : référence courte (< 8 s)

L'itération v12 (référence 20 s) **bégayait** : SILMA/F5 sont conçus pour des
références **< 8 s** (la limite par défaut 8,05 s de silma n'est pas arbitraire) —
une référence de 20 s est hors distribution → alignement texte/audio approximatif →
répétitions de remplissage. Avec un segment de **7,5 s de parole continue**
(sélectionné par `silencedetect`) + un `ref_text` ASR tunisien exact :

- contenu quasi intégral (ASR de contrôle reconnaît tout),
- débit vivant ~12 car./s (vs ~8 avec les références longues, perçu « fatigué »),
- défaut résiduel silma : les 2-3 premiers mots d'un batch peuvent sauter
  (Habibi ne présente pas ce défaut).

Autres règles : ≤ 2 phrases par appel, `nfe_step=32`, pas de lowpass sur la référence
(l'étouffement fait paraître la voix fatiguée).

## Résultats (même référence 7,5 s, mêmes textes)

| Métrique | silma-tts-derja v13 | **Habibi-TTS v14 (`--dialect TUN`)** |
|---|---|---|
| Livrable | `output/v13_final_s10.wav` (11,9 s) | `output/habibi/v14_final.wav` (12,0 s) |
| ECAPA (cosine vs réf. 20 s) | 0,701 | **0,850** |
| — contrôles | archive Laroui réelle : 0,785 ; autre locuteur : 0,02–0,10 | idem |
| Contenu (ASR tunisien) | premier batch partiellement avalé (« صباح الخير ») | **intégral** |
| Écoute utilisateur | validé | « un peu meilleur » |

Le conditionnement dialectal explicite de Habibi + son modèle 2× plus gros gomment
les deux défauts restants de silma (accent qui tire « char9i » par endroits, mots
initiaux avalés).

## Coût CPU (benchmark même machine, Ryzen 7 8845HS 8c/16t, torch 8 threads, nfe 32)

| Métrique | silma-tts-derja (150M) | Habibi-TTS Unified (336M) | Rapport |
|---|---|---|---|
| Appel one-shot complet, 5,3 s d'audio (avec chargement) | 55 s | 93 s | 1,7× |
| Chargement modèle (fixe — amorti en mode service) | ~31 s | ~50 s | 1,6× |
| Inférence seule, par seconde d'audio (wall, 8 threads) | 4,6 s | 8,1 s | 1,8× |
| **Coût CPU normalisé, par seconde d'audio** | **36 s-CPU** | **64 s-CPU** | **1,8×** |
| RAM pic processus | 1,9 Go | 3,4 Go | 1,8× |

Estimation mode service (modèle résident en RAM), pour **12 s d'audio**, selon le
nombre de cœurs du serveur (perf par cœur équivalente au Ryzen local ; compter
×1,3–1,5 sur un VPS typique) :

| Cœurs | silma | Habibi |
|---|---|---|
| 4 | ~110 s | ~195 s |
| 8 | ~55 s | ~96 s |
| 16 | ~27 s | ~48 s |

**Lecture** : Habibi coûte ~1,8× plus (CPU et RAM) — même ordre de grandeur, pas un
changement de catégorie. Critère de choix = cœurs disponibles sur le serveur :
≥ 8 cœurs et 4 Go libres → Habibi (qualité objectivement supérieure) ; ≤ 4 cœurs →
silma. Leviers de réduction pour les deux : `nfe_step 16` (~÷2, qualité à revalider),
quantization int8 dynamique (~1,5–2× sur CPU), service FastAPI résident (supprime le
chargement par appel). Le serveur prod exécute déjà whisper-small-ar-ct2 (STT) sur
CPU — l'usage visé (contes pré-générés, messages vocaux à la demande) tolère des
latences de l'ordre de la minute, pas du temps réel conversationnel.

## Reproduction

```bash
cd models/laroui-voice
# silma (référence via variables d'env ; out, texte, nfe, seed, speed)
REF_FILE=candidates2/ref4_short.wav REF_TEXT_FILE=candidates2/ref4_asr_tn.txt \
  .venv-tts/bin/python gen_ref4.py output/x.wav "texte en derja" 32 7 1.0
# Habibi (dialecte explicite)
.venv-tts/bin/habibi-tts_infer-cli -m Unified -d TUN \
  -r candidates2/ref4_short.wav -s "$(cat candidates2/ref4_asr_tn.txt)" \
  -t "texte en derja" -o output/habibi -w x.wav --nfe_step 32 --remove_silence
# contrôles
.venv-tts/bin/python verify_one.py output/x.wav      # ASR contenu (tunisien)
.venv-tts/bin/python sim_score2.py candidates2/ref3_hassriya.wav output/x.wav  # ECAPA
```

## Éthique & licences

- Abdelaziz Laroui (1940–1985) : usage = **préservation culturelle** (m3llm).
  Ne jamais faire tenir à cette voix des propos trompeurs ; toujours signaler
  l'audio comme généré par IA. Audio source YouTube : gardé hors git.
- Poids **non commerciaux** dans les deux cas (CC-BY-NC-4.0 silma-derja,
  CC-BY-NC-SA-4.0 Habibi Unified) : convenu pour l'usage culturel m3llm. Pour une
  redistribution commerciale, basculer sur un modèle Apache-2.0 (ex. base
  `silma-ai/silma-tts`, fine-tunes Habibi ALG/EGY/IRQ/MAR/MSA — pas de tunisien
  Apache à ce jour) ou fine-tuner sur le corpus LinTO (CC-BY).

## Suite possible

1. Servir le modèle retenu derrière un endpoint OpenAI-compatible (FastAPI,
   modèle chargé une fois en RAM) et brancher le TTS d'Open WebUI dessus
   (remplacement d'ElevenLabs, config-only).
2. STT Derja en face (LinTO ASR / whisper-tunisian) pour un pipeline vocal complet.
3. Écoute humaine + mini-MOS interne avant toute exposition utilisateur.
