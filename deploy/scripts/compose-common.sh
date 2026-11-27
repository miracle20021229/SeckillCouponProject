#!/usr/bin/env bash
set -euo pipefail
DEPLOY_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$DEPLOY_DIR"
MODE="${1:-dev}"
COMPOSE=(docker compose --env-file "$DEPLOY_DIR/env/docker.env")
case "$MODE" in
  dev-backend) COMPOSE+=(-p sky-take-out-dev -f "$DEPLOY_DIR/compose.yml" -f "$DEPLOY_DIR/compose.dev.yml" -f "$DEPLOY_DIR/compose.dev-backend.yml");;
  backend) COMPOSE+=(-p sky-take-out-backend -f "$DEPLOY_DIR/compose.backend.yml");;
  single) COMPOSE+=(-p sky-take-out-single -f "$DEPLOY_DIR/compose.yml");;
  ha) COMPOSE+=(-p sky-take-out-ha -f "$DEPLOY_DIR/compose.ha.yml");;
  dev) COMPOSE+=(-p sky-take-out-dev -f "$DEPLOY_DIR/compose.yml" -f "$DEPLOY_DIR/compose.dev.yml");;
  *) echo '模式可选 dev、dev-backend、single、backend 或 ha；dev 为单机 IDE 联调，不支持与 HA 叠加。' >&2; exit 1;;
esac
