#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

PYTHON_BIN="${PYTHON:-$ROOT/.venv/bin/python}"
if [[ ! -x "$PYTHON_BIN" ]]; then
  PYTHON_BIN="$(command -v python3)"
fi
NODE_BIN="${NODE:-node}"

run_local() {
  echo "== GUI backend tests =="
  "$PYTHON_BIN" -m unittest discover -s gui/tests -v
  echo
  echo "== GUI frontend tests =="
  "$NODE_BIN" --test gui/frontend/logic.test.js
}

run_docker() {
  echo "== Build GUI test images =="
  docker build -f gui/Dockerfile.test -t frontierforge-gui-backend-test .
  docker build -f gui/Dockerfile.frontend-test -t frontierforge-gui-frontend-test .
  echo
  echo "== GUI backend tests (Docker) =="
  docker run --rm frontierforge-gui-backend-test
  echo
  echo "== GUI frontend tests (Docker) =="
  docker run --rm frontierforge-gui-frontend-test
}

if [[ "${1:-}" == "--docker" ]]; then
  run_docker
else
  run_local
fi
