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

LOCK_FILE="${METEO_LOCK_FILE:-$REPO_DIR/var/collector.lock}"
mkdir -p "$(dirname "$LOCK_FILE")"
exec 9>"$LOCK_FILE"
if ! flock -n 9; then
  exit 0
fi

PYTHON="${PYTHON:-python3}"
if [[ "${METEO_PUSH:-0}" == "1" ]]; then
  PUSH_FLAG="--push"
else
  PUSH_FLAG="--no-push"
fi

exec "$PYTHON" -m collector run "$PUSH_FLAG"
