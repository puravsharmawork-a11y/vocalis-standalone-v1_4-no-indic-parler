#!/usr/bin/env bash
cd "$(dirname "$0")"
if [ ! -f .venv/bin/activate ]; then echo "Please run ./setup.sh first."; exit 1; fi
source .venv/bin/activate
python -m vocalis
