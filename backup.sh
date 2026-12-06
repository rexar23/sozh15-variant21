#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
umask 077
mkdir -p backups
tmp=$(mktemp backups/.dump.XXXXXX)
trap 'rm -f -- "$tmp"' EXIT
docker compose exec -T app python dbtool.py dump > "$tmp"
test -s "$tmp"
stamp=$(date -u +%Y%m%dT%H%M%SZ)
suffix=${tmp##*.}
target="backups/rental-${stamp}-${suffix}.sql"
mv -- "$tmp" "$target"
printf '%s\n' "$target"
