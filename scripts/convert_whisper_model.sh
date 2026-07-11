#!/bin/bash
# Convert a HuggingFace Whisper model from Transformers/Safetensors format to
# CTranslate2 int8 format for faster-whisper (OpenWebUI's local STT engine).
#
# Idempotent: skips conversion if the output model already exists.
# Runs on the prod server during deploy (called by .github/workflows/deploy.yml).
# Uses a throwaway Docker container (python:3.11-slim) so we don't pollute the host.
#
# To change the model: edit MODEL_ID and OUTPUT_NAME below, then push to main.
# The deploy workflow will re-run this script; delete the old model dir on the
# prod server (~/m3llm-prod/models/<old-name>) to free disk space.
#
# Output: ./models/<OUTPUT_NAME>/ (CT2 model.bin + tokenizer files)
#
# Usage: bash scripts/convert_whisper_model.sh
# Must be run from the repo root.

set -eo pipefail

# ── Model configuration (edit these to switch models) ──────────────────────
MODEL_ID="oddadmix/whisper-large-v3-turbo-arabic-dialectal"
OUTPUT_NAME="whisper-ar-dialectal-ct2"
QUANTIZATION="int8"
# ────────────────────────────────────────────────────────────────────────────

OUTPUT_DIR="$(pwd)/models/$OUTPUT_NAME"
CONTAINER_OUTPUT="/models/$OUTPUT_NAME"

# Skip if already converted (idempotent for re-deploys).
if [ -f "$OUTPUT_DIR/model.bin" ] || ls "$OUTPUT_DIR"/model-*.bin >/dev/null 2>&1; then
  echo "=== Whisper CT2 model already exists at $OUTPUT_DIR — skipping conversion ==="
  ls -lh "$OUTPUT_DIR"/
  exit 0
fi

echo "=== Converting $MODEL_ID → CTranslate2 int8 ==="
echo "Output: $OUTPUT_DIR"

mkdir -p "$(pwd)/models"

# Run the conversion in a throwaway Docker container with Python 3.11
# (ctranslate2 has no wheels for Python 3.14 on the host).
docker run --rm \
  -v "$(pwd)/models:/models" \
  python:3.11-slim \
  bash -c '
    set -eo pipefail
    pip install --no-cache-dir "ctranslate2<5" "transformers[torch]>=4.23" faster-whisper
    echo "=== Downloading and converting model ==="
    ct2-transformers-converter \
      --model '"$MODEL_ID"' \
      --output_dir '"$CONTAINER_OUTPUT"' \
      --quantization '"$QUANTIZATION"' \
      --low_cpu_mem_usage \
      --copy_files tokenizer.json preprocessor_config.json tokenizer_config.json special_tokens_map.json
    echo "=== Conversion complete ==="
    ls -lh '"$CONTAINER_OUTPUT"'/ || true
  '

echo "=== Converted model files ==="
ls -lh "$OUTPUT_DIR"/
echo "=== Total size ==="
du -sh "$OUTPUT_DIR"