#!/usr/bin/env bash
set -euo pipefail

WORKSPACE="${1:-$PWD/voiceweaver_workspace}"
COSYVOICE_COMMIT="ace7c47f41bbd303aa6bf1ea80e6f9fbd595cd40"
REPO_URL="https://github.com/FunAudioLLM/CosyVoice.git"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"

mkdir -p "${WORKSPACE}"
cd "${WORKSPACE}"

if [[ ! -d CosyVoice/.git ]]; then
  git clone --recursive "${REPO_URL}" CosyVoice
fi

cd CosyVoice
git fetch origin
git checkout "${COSYVOICE_COMMIT}"
git submodule update --init --recursive

git apply "${PROJECT_DIR}/patches/cosyvoice-centos7-cosyvoice3.patch"

echo "CosyVoice patched in ${WORKSPACE}/CosyVoice"
echo "Download model weights separately; they are intentionally not stored in git."
