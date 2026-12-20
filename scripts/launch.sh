#!/usr/bin/env bash
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
working="$PWD"
cd "$root"
source scripts/env.sh
cd "$working"
exec "$root/.venv/bin/python" "$root/main.py" "$@"
