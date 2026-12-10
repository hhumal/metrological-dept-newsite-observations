#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ENV_FILE="${METEO_ENV_FILE:-$HOME/.meteo-observations-env}"
if [[ -f "$ENV_FILE" ]]; then
  set -a
  # shellcheck disable=SC1090
  . "$ENV_FILE"
  set +a
fi

REPO_DIR="${METEO_REPO_DIR:-$(dirname "$SCRIPT_DIR")}"
cd "$REPO_DIR"

PYTHON="${PYTHON:-python3}"
"$PYTHON" -m collector bootstrap "${@:---no-push}"
