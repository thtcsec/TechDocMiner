#!/usr/bin/env bash
set -euo pipefail
INZIP="${1:-training_input.zip}"
OUTZIP="${INZIP/input.zip/output.zip}"
python main.py --task extract --in "$INZIP" --out "$OUTZIP"
echo ">> Done: $OUTZIP"
