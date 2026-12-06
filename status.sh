#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
docker compose ps --all
binding=$(docker compose port proxy 8080)
curl --fail --silent --show-error --max-time 10 "http://${binding}/health"
printf '\n'
