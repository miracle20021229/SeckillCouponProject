#!/usr/bin/env bash
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/compose-common.sh" "${1:-dev}"
# 停止容器，保留容器、网络和数据卷。
"${COMPOSE[@]}" stop
