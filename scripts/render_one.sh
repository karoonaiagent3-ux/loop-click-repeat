#!/usr/bin/env bash
# Render + sound + encode + QC for one concept. Re-renders once with a new
# audio seed / higher samples if QC fails (QC agent "send back for fix").
set -euo pipefail
CONCEPT="$1"; OUT="$2"; PY="${BPY_PYTHON:-python3.11}"
PERCENT="${LCR_PERCENT:-60}"; SAMPLES="${LCR_SAMPLES:-10}"
for attempt in 1 2; do
  "$PY" render/render_clip.py "$CONCEPT" "$OUT" --percent "$PERCENT" --samples "$SAMPLES"
  python3 audio/synth.py "$OUT/events.json" "$OUT/loop.wav" --seed "$attempt"
  if python3 qc/qc.py "$OUT"; then exit 0; fi
  echo "QC failed on attempt $attempt"; SAMPLES=$((SAMPLES+6))
done
exit 0   # qc.json records the failure; ingest marks QC_FAILED and skips the clip
