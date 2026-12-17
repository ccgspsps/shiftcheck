#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")"
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
(cd frontend && npm ci && npx next build)
pids=()
cleanup() {
  for pid in "${pids[@]}"; do kill "$pid" 2>/dev/null || true; done
}
trap cleanup EXIT
trap 'exit 130' INT TERM
uvicorn fixture:app --port 8101 --no-access-log &
pids+=($!)
ROLE=candidate uvicorn fixture:app --port 8102 --no-access-log &
pids+=($!)
uvicorn control:app --port 8100 &
pids+=($!)
cd frontend
node node_modules/next/dist/bin/next start -H 127.0.0.1 &
pids+=($!)
wait "${pids[3]}"
