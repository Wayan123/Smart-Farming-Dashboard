#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

if [[ -f .env ]]; then
  set -a
  # shellcheck disable=SC1091
  source .env
  set +a
fi

export SMART_FARM_PASSWORD="${SMART_FARM_PASSWORD:-change-me-before-public-use}"
export SMART_FARM_PORT="${SMART_FARM_PORT:-8797}"
python3 backend/server.py --host "${SMART_FARM_HOST:-127.0.0.1}" --port "$SMART_FARM_PORT"
