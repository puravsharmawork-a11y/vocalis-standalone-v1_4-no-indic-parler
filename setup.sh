#!/usr/bin/env bash
# Vocalis setup for macOS and Linux
set -e
cd "$(dirname "$0")"
echo "=========================================="
echo "  Vocalis setup (macOS / Linux)"
echo "=========================================="
PY=$(command -v python3.12 || command -v python3.11 || command -v python3.10 || command -v python3 || true)
if [ -z "$PY" ]; then
  echo "Python 3 was not found. Install Python 3.11 or 3.12 from https://www.python.org/downloads/ and run this again."
  exit 1
fi
echo "Using $($PY --version)"
[ -d .venv ] || "$PY" -m venv .venv
# shellcheck disable=SC1091
source .venv/bin/activate
python -m pip install --upgrade pip
echo; echo "Installing the core program..."
pip install -r requirements.txt
echo
read -r -p "Install the natural voices (Kokoro, big download ~1-2 GB)? [Y/n]: " V
if [[ ! "$V" =~ ^[Nn]$ ]]; then
  pip install -r requirements-voices.txt || echo "Natural voices failed to install. The app still works with basic voices (see README, Troubleshooting)."
  pip install https://github.com/explosion/spacy-models/releases/download/en_core_web_sm-3.8.0/en_core_web_sm-3.8.0-py3-none-any.whl || true
  python -m vocalis download-models || true
fi
echo
echo "Indian English + Indian-language voices (svara-TTS) are big (~7 GB) and want an NVIDIA GPU."
read -r -p "Install Indian voices (Indian English accent, Hindi, Tamil...)? [y/N]: " I
if [[ "$I" =~ ^[Yy]$ ]]; then
  pip install -r requirements-indic.txt && python -m vocalis download-models --indian || echo "Indian voices failed to install; the rest still works."
fi
echo
read -r -p "Install translation (so English text can be spoken in Hindi, Bengali, etc.)? [Y/n]: " T
if [[ ! "$T" =~ ^[Nn]$ ]]; then
  pip install -r requirements-translate.txt && python -m vocalis download-translation --langs hi,bn || echo "Translation failed to install; the app still works without it."
fi
echo; echo "Running a quick self-test..."
python -m vocalis selftest || true
chmod +x run.sh
echo; echo "Done. Start the app with:  ./run.sh"
