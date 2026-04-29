#!/usr/bin/env bash
set -euo pipefail

BASE_DIR=/home/yanglh/L/tts_lab
PID_FILE="${BASE_DIR}/webui.pid"

if [[ ! -f "${PID_FILE}" ]]; then
  echo "not running: pid file not found"
  exit 0
fi

pid="$(cat "${PID_FILE}")"
if [[ -z "${pid}" ]] || ! kill -0 "${pid}" 2>/dev/null; then
  echo "not running: stale pid=${pid:-empty}"
  rm -f "${PID_FILE}"
  exit 0
fi

kill "${pid}"
for _ in {1..20}; do
  if ! kill -0 "${pid}" 2>/dev/null; then
    rm -f "${PID_FILE}"
    echo "stopped: pid=${pid}"
    exit 0
  fi
  sleep 0.5
done

echo "stopping timed out, sending SIGKILL: pid=${pid}"
kill -9 "${pid}" 2>/dev/null || true
rm -f "${PID_FILE}"
echo "stopped: pid=${pid}"
