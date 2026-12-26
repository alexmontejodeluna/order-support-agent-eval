#!/usr/bin/env bash
# Serve the pinned local model over an OpenAI-compatible API with llama.cpp.
#
#   ./serve.sh [model-file] [port]
#
# Defaults to the 2B used in the study on port 8080. The model file must sit in ./models/
# (git-ignored); download and verify it against data_spec/models.json first. Set LLAMA_SERVER
# to your llama-server binary if it is not on PATH.
set -euo pipefail

MODEL="${1:-qwen3.5-2b-q4.gguf}"
PORT="${2:-8080}"
BIN="${LLAMA_SERVER:-llama-server}"
HERE="$(cd "$(dirname "$0")" && pwd)"

if [ ! -f "$HERE/models/$MODEL" ]; then
  echo "Missing models/$MODEL. See data_spec/models.json for the URL and SHA-256." >&2
  exit 1
fi

# --jinja: tool calling. --cache-ram 0 --ctx-checkpoints 0: keep RAM low on a CPU box.
exec "$BIN" -m "$HERE/models/$MODEL" --port "$PORT" -c 4096 -t "$(nproc)" -np 1 \
  --no-webui --jinja --cache-ram 0 --ctx-checkpoints 0
