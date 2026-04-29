#!/usr/bin/env bash
set -euo pipefail

BASE_DIR=/home/yanglh/L/tts_lab
REPO_DIR="${BASE_DIR}/CosyVoice"
ENV_PATH="${BASE_DIR}/.env"
PID_FILE="${BASE_DIR}/webui.pid"
LOG_FILE="${BASE_DIR}/webui.log"

HOST="${HOST:-127.0.0.1}"
PORT="${PORT:-50000}"
GPU="${GPU:-0}"
MODEL_DIR="${MODEL_DIR:-pretrained_models/Fun-CosyVoice3-0.5B}"

if [[ -f "${PID_FILE}" ]]; then
  pid="$(cat "${PID_FILE}")"
  if [[ -n "${pid}" ]] && kill -0 "${pid}" 2>/dev/null; then
    echo "already running: pid=${pid}, url=http://${HOST}:${PORT}"
    exit 0
  fi
fi

source "${HOME}/anaconda3/etc/profile.d/conda.sh"
conda activate "${ENV_PATH}"
cd "${REPO_DIR}"

: > "${LOG_FILE}"
export GRADIO_ANALYTICS_ENABLED=False
export HF_HUB_DISABLE_TELEMETRY=1
export CUDA_VISIBLE_DEVICES="${GPU}"

nohup python webui.py \
  --host "${HOST}" \
  --port "${PORT}" \
  --model_dir "${MODEL_DIR}" \
  > "${LOG_FILE}" 2>&1 < /dev/null &

pid="$!"
echo "${pid}" > "${PID_FILE}"
echo "started: pid=${pid}, gpu=${GPU}, url=http://${HOST}:${PORT}"
