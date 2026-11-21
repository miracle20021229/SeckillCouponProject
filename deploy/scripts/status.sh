#!/usr/bin/env bash
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/compose-common.sh" "${1:-dev}"
"${COMPOSE[@]}" ps
"${COMPOSE[@]}" logs --tail=50
