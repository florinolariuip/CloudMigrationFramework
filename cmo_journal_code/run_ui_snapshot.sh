#!/bin/bash
# Starts the CMO backend (seeded with the 17 Dec 2026 pricing snapshot used in the paper)
# and the static frontend, so UI screenshots show the same numbers as the manuscript.
cd "$(dirname "$0")"
PY=""
for c in python3.13 python3.12 python3.11 python3.10 python3; do
  command -v $c >/dev/null 2>&1 && PY=$c && break
done
echo "Using $($PY --version)"
[ -d .venv_ui2 ] || $PY -m venv .venv_ui2
source .venv_ui2/bin/activate
pip install -q --upgrade pip
# prebuilt wheels only for the compiled packages (no C compiler needed)
pip install -q --only-binary=:all: numpy scipy || { echo "numpy/scipy install failed"; exit 1; }
pip install -q -r requirements_ui.txt || { echo "requirements_ui install failed"; exit 1; }
pip install -q --only-binary=:all: pymoo 2>/dev/null || echo "(pymoo skipped - only needed for NSGA-II/MOEA/D baselines)"
python ui_snapshot_backend.py > /tmp/cmo_be.log 2>&1 &
BE=$!
(cd frontend && python -m http.server 8080 --bind 127.0.0.1 > /tmp/cmo_fe.log 2>&1) &
FE=$!
trap "kill $BE $FE 2>/dev/null" EXIT
sleep 10
if curl -s -m 5 -o /dev/null http://127.0.0.1:5055/; then echo "Backend OK"; else echo "Backend NOT answering - see /tmp/cmo_be.log"; tail -20 /tmp/cmo_be.log; fi
echo "Frontend: http://127.0.0.1:8080/index.html"
echo "Lasa acest terminal deschis; Ctrl+C opreste ambele servere."
wait
