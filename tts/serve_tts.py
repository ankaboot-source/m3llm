#!/usr/bin/env python3
"""Gateway TTS OpenAI-compatible m3llm — deux moteurs, un endpoint.

Voix exposées :
  laroui      Habibi-TTS Unified (dialecte TUN), voix clonée Abdelaziz Laroui,
              nfe 12 — lecture à la demande (latence ~20 s / 10 s d'audio sur 16 cœurs)
  laroui-hq   idem nfe 32 — qualité max, pour pré-génération batch (contes)
  chat-m1..m5 / chat-f1..f5
              Supertonic-3 (ONNX) — voix légères pour le tchat (~2 s / 10 s d'audio)

Dégradation gracieuse : si l'audio de référence Laroui est absent (fichiers
copyrightés hors git — voir scripts/deploy_tts_ref.sh), le moteur Habibi est
désactivé au démarrage ; les voix chat-* restent servies, les voix laroui*
répondent 503.

Endpoints :
  POST /v1/audio/speech   compatible OpenAI {model, input, voice, response_format, speed}
  GET  /v1/voices         liste des voix
  GET  /health

Cibles : Open WebUI (AUDIO_TTS_ENGINE=openai,
AUDIO_TTS_OPENAI_API_BASE_URL=http://tts:8787/v1) et LibreChat
(speech.tts.openai.url — ne pas oublier speech.tts.allowedAddresses).

Variables d'env :
  TTS_HOST=127.0.0.1  TTS_PORT=8787  TTS_API_KEY= (optionnel, bearer)
  TTS_THREADS=8       MAX_INPUT_CHARS=3000
  LAROUI_REF_AUDIO=candidates2/ref4_short.wav
  LAROUI_REF_TEXT_FILE=candidates2/ref4_asr_tn.txt
  HABIBI_DIALECT=TUN  LAROUI_NFE=12  LAROUI_NFE_HQ=32  LAROUI_LEAD_SILENCE=0.3
  CHAT_LANG=na        CHAT_STEPS=8    SUPERSONIC_MODEL=supertonic-3

Mode batch (pré-génération de contes, sans serveur) :
  python serve_tts.py --batch texte.txt conte.wav --voice laroui-hq
"""

from __future__ import annotations

import argparse
import io
import os
import threading
import time
from pathlib import Path

# --- PATCH portable : torchaudio.load délègue à torchcodec (cherchant libnvrtc/CUDA)
# et casse sur les hôtes sans GPU. À appliquer AVANT tout import habibi/f5.
import numpy as np
import soundfile as sf
import torch
import torchaudio


def _sf_load(filepath, *args, **kwargs):
    data, sr = sf.read(str(filepath), dtype="float32", always_2d=True)
    return torch.from_numpy(data.T.copy()), sr


torchaudio.load = _sf_load

from fastapi import FastAPI, Header, HTTPException, Response  # noqa: E402
from fastapi.responses import JSONResponse  # noqa: E402
from pydantic import BaseModel  # noqa: E402

HERE = Path(__file__).resolve().parent

TTS_THREADS = int(os.environ.get("TTS_THREADS", "8"))
MAX_INPUT_CHARS = int(os.environ.get("MAX_INPUT_CHARS", "3000"))
API_KEY = os.environ.get("TTS_API_KEY", "")
LAROUI_REF_AUDIO = os.environ.get("LAROUI_REF_AUDIO", str(HERE / "candidates2/ref4_short.wav"))
LAROUI_REF_TEXT_FILE = os.environ.get("LAROUI_REF_TEXT_FILE", str(HERE / "candidates2/ref4_asr_tn.txt"))
HABIBI_DIALECT = os.environ.get("HABIBI_DIALECT", "TUN")
LAROUI_NFE = int(os.environ.get("LAROUI_NFE", "12"))
LAROUI_NFE_HQ = int(os.environ.get("LAROUI_NFE_HQ", "32"))
LAROUI_LEAD_SILENCE = float(os.environ.get("LAROUI_LEAD_SILENCE", "0.3"))
CHAT_LANG = os.environ.get("CHAT_LANG", "na")
CHAT_STEPS = int(os.environ.get("CHAT_STEPS", "8"))
SUPERSONIC_MODEL = os.environ.get("SUPERSONIC_MODEL", "supertonic-3")

CHAT_VOICES = {f"chat-{v.lower()}": v for v in ("M1", "M2", "M3", "M4", "M5", "F1", "F2", "F3", "F4", "F5")}
LAROUI_VOICES = ["laroui", "laroui-hq"]

_lock = threading.Lock()  # inférence CPU sérialisée (les deux moteurs saturent les cœurs)


# ---------------------------------------------------------------- moteurs

class HabibiEngine:
    """Habibi-TTS Unified (F5-TTS ~336M) — voix clonée Laroui, dialecte TUN."""

    def __init__(self) -> None:
        from importlib.resources import files

        from cached_path import cached_path
        from f5_tts.infer.utils_infer import load_model, load_vocoder, preprocess_ref_audio_text
        from habibi_tts.infer.utils_infer import infer_process
        from habibi_tts.model.utils import dialect_id_map
        from hydra.utils import get_class
        from omegaconf import OmegaConf

        torch.set_num_threads(TTS_THREADS)
        self._infer_process = infer_process
        self.device = "cpu"

        model_cfg = OmegaConf.load(str(files("f5_tts").joinpath("configs/F5TTS_v1_Base.yaml")))
        model_cls = get_class(f"f5_tts.model.{model_cfg.model.backbone}")
        ckpt = str(cached_path("hf://SWivid/Habibi-TTS/Unified/model_200000.safetensors"))
        vocab = str(cached_path("hf://SWivid/Habibi-TTS/Unified/vocab.txt"))
        self.mel_spec_type = model_cfg.model.mel_spec.mel_spec_type
        self.model = load_model(
            model_cls, model_cfg.model.arch, ckpt,
            mel_spec_type=self.mel_spec_type, vocab_file=vocab, device=self.device,
        )
        self.vocoder = load_vocoder(
            vocoder_name=self.mel_spec_type, is_local=False, local_path="", device=self.device,
        )
        ref_text = Path(LAROUI_REF_TEXT_FILE).read_text(encoding="utf-8").strip()
        self.ref_audio, self.ref_text = preprocess_ref_audio_text(LAROUI_REF_AUDIO, ref_text)
        self.dialect_id = dialect_id_map[HABIBI_DIALECT]
        print(f"[habibi] prêt (dialecte={HABIBI_DIALECT}, ref={LAROUI_REF_AUDIO})", flush=True)

    def synthesize(self, text: str, nfe: int, speed: float) -> tuple[np.ndarray, int]:
        wav, sr, _ = self._infer_process(
            self.ref_audio, self.ref_text, text, self.model, self.vocoder,
            mel_spec_type=self.mel_spec_type,
            target_rms=0.1, cross_fade_duration=0.15,
            nfe_step=nfe, cfg_strength=2.0, sway_sampling_coef=-1.0,
            speed=max(0.5, min(speed, 2.0)), fix_duration=None,
            device=self.device, dialect_id=self.dialect_id,
        )
        if LAROUI_LEAD_SILENCE > 0:  # léger décalage en tête (lecture, anti-clip lecteur)
            lead = np.zeros(int(sr * LAROUI_LEAD_SILENCE), dtype=np.asarray(wav).dtype)
            wav = np.concatenate([lead, np.asarray(wav)])
        return np.asarray(wav, dtype=np.float32), int(sr)


class SupertonicEngine:
    """Supertonic-3 (ONNX 99M) — voix légères du tchat."""

    def __init__(self) -> None:
        from supertonic import TTS

        self.tts = TTS(model=SUPERSONIC_MODEL, intra_op_num_threads=TTS_THREADS)
        self._styles = {}
        # sonde le taux d'échantillonnage réel (44.1 kHz attendu sur supertonic-3)
        self.sample_rate = 44100
        print(f"[supertonic] prêt (model={SUPERSONIC_MODEL}, lang={CHAT_LANG})", flush=True)

    def synthesize(self, text: str, voice: str, speed: float) -> tuple[np.ndarray, int]:
        style_name = CHAT_VOICES[voice]
        if style_name not in self._styles:
            self._styles[style_name] = self.tts.get_voice_style(style_name)
        out = self.tts.synthesize(
            text, self._styles[style_name], total_steps=CHAT_STEPS,
            speed=max(0.7, min(speed * 1.05, 2.0)), lang=CHAT_LANG,
        )
        # out = (wav 2D (1, N) float32, durée en s) — 44.1 kHz pour supertonic-3
        wav = np.asarray(out[0], dtype=np.float32).reshape(-1)
        return wav, self.sample_rate


# ---------------------------------------------------------------- encodage

def encode_audio(wav: np.ndarray, sr: int, fmt: str) -> tuple[bytes, str]:
    buf = io.BytesIO()
    if fmt == "wav":
        sf.write(buf, wav, sr, format="WAV", subtype="PCM_16")
        return buf.getvalue(), "audio/wav"
    if fmt == "mp3":
        sf.write(buf, wav, sr, format="MP3")
        return buf.getvalue(), "audio/mpeg"
    if fmt == "flac":
        sf.write(buf, wav, sr, format="FLAC")
        return buf.getvalue(), "audio/flac"
    raise ValueError(fmt)


def synthesize_any(text: str, voice: str, speed: float, fmt: str,
                   habibi: HabibiEngine | None, supertonic: SupertonicEngine) -> tuple[bytes, str]:
    t0 = time.monotonic()
    with _lock:
        if voice == "laroui":
            wav, sr = habibi.synthesize(text, LAROUI_NFE, speed)
        elif voice == "laroui-hq":
            wav, sr = habibi.synthesize(text, LAROUI_NFE_HQ, speed)
        elif voice in CHAT_VOICES:
            wav, sr = supertonic.synthesize(text, voice, speed)
        else:
            raise KeyError(voice)
        data, media = encode_audio(wav, sr, fmt)
    print(f"[tts] voice={voice} fmt={fmt} audio={len(data)}B en {time.monotonic() - t0:.1f}s", flush=True)
    return data, media


# ---------------------------------------------------------------- API

class SpeechRequest(BaseModel):
    model: str = "m3llm-tts"
    input: str
    voice: str = "chat-m1"
    response_format: str = "mp3"
    speed: float = 1.0


def create_app(habibi: HabibiEngine | None, supertonic: SupertonicEngine) -> FastAPI:
    app = FastAPI(title="m3llm TTS gateway", version="1.1")
    available = (LAROUI_VOICES if habibi else []) + sorted(CHAT_VOICES)

    def check_auth(authorization: str | None) -> None:
        if API_KEY and authorization != f"Bearer {API_KEY}":
            raise HTTPException(status_code=401, detail="clé API invalide")

    @app.get("/health")
    def health():
        return {"status": "ok", "habibi": habibi is not None, "voices": available}

    @app.get("/v1/voices")
    def voices():
        return JSONResponse({"voices": available})

    @app.post("/v1/audio/speech")
    def speech(req: SpeechRequest, authorization: str | None = Header(default=None)):
        check_auth(authorization)
        text = req.input.strip()
        if not text:
            raise HTTPException(status_code=400, detail="input vide")
        if len(text) > MAX_INPUT_CHARS:
            raise HTTPException(
                status_code=400,
                detail=f"texte trop long ({len(text)} > {MAX_INPUT_CHARS}) — utiliser le mode --batch",
            )
        if req.voice in LAROUI_VOICES and habibi is None:
            raise HTTPException(
                status_code=503,
                detail=(f"voix {req.voice} indisponible : moteur Habibi désactivé "
                        "(audio de référence absent — voir scripts/deploy_tts_ref.sh)"),
            )
        if req.voice not in available:
            raise HTTPException(status_code=400, detail=f"voix inconnue, choices: {available}")
        fmt = req.response_format.lower()
        if fmt not in ("mp3", "wav", "flac"):
            raise HTTPException(status_code=400, detail="response_format: mp3|wav|flac")
        data, media = synthesize_any(text, req.voice, req.speed, fmt, habibi, supertonic)
        return Response(content=data, media_type=media)

    return app


# ---------------------------------------------------------------- démarrage

def load_engines() -> tuple[HabibiEngine | None, SupertonicEngine]:
    t0 = time.monotonic()
    try:
        habibi: HabibiEngine | None = HabibiEngine()
    except Exception as exc:  # référence absente / téléchargement HF en échec
        habibi = None
        print(f"[gateway] Habibi DÉSACTIVÉ (voix laroui* → 503) : {type(exc).__name__}: {exc}", flush=True)
    supertonic = SupertonicEngine()
    print(f"[gateway] moteurs chargés en {time.monotonic() - t0:.0f}s", flush=True)
    return habibi, supertonic


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--batch", metavar="TXT", help="mode pré-génération : fichier texte → wav")
    parser.add_argument("out", nargs="?", help="fichier de sortie du mode batch")
    parser.add_argument("--voice", default="laroui-hq", help="voix du mode batch (défaut laroui-hq)")
    args = parser.parse_args()

    if args.batch:
        import sys

        if not args.out:
            sys.exit("--batch nécessite un fichier de sortie")
        text = Path(args.batch).read_text(encoding="utf-8").strip()
        habibi, supertonic = load_engines()
        if args.voice.startswith("laroui"):
            if habibi is None:
                sys.exit(f"voix {args.voice} indisponible : moteur Habibi désactivé")
            nfe = LAROUI_NFE_HQ if args.voice == "laroui-hq" else LAROUI_NFE
            wav, sr = habibi.synthesize(text, nfe, 1.0)
        else:
            wav, sr = supertonic.synthesize(text, args.voice, 1.0)
        sf.write(args.out, wav, sr)
        print(f"[batch] {args.out} écrit ({len(wav) / sr:.1f}s audio, voix {args.voice})", flush=True)
        return

    import uvicorn

    habibi, supertonic = load_engines()
    uvicorn.run(
        create_app(habibi, supertonic),
        host=os.environ.get("TTS_HOST", "127.0.0.1"),
        port=int(os.environ.get("TTS_PORT", "8787")),
        log_level="info",
    )


if __name__ == "__main__":
    main()
