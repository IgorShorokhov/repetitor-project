#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"
PORT="${REPETITOR_PORT:-8080}"
HOST="${REPETITOR_HOST:-127.0.0.1}"

echo "Запуск Репетитор.Студия на http://${HOST}:${PORT} ..."
exec python3 manage.py runserver --host "${HOST}" --port "${PORT}"
