#!/bin/sh
# Shows the page on this machine from the saved week: http://127.0.0.1:5171/ (PORT=5173 ./run.sh to change it).
cd "$(dirname "$0")" || exit 1
exec python3 nextmoves.py serve "${PORT:-5171}"
