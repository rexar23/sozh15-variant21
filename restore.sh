#!/usr/bin/env bash
set -euo pipefail
if [[ $# -ne 1 || ! -s "$1" ]]; then
    printf 'Usage: bash restore.sh backups/file.sql\n' >&2
    exit 2
fi
exec 3< "$1"
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
docker compose stop app
trap 'docker compose up -d --wait --wait-timeout 90 >&2' EXIT
docker compose run --rm --no-deps -T app python dbtool.py restore <&3
