#!/usr/bin/env bash
set -euo pipefail
DEPLOY_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
REPO_DIR="$(cd "$DEPLOY_DIR/.." && pwd)"
command -v uv >/dev/null || { echo '请先安装 uv。' >&2; exit 1; }
python3 "$DEPLOY_DIR/scripts/init-env.py"
if [[ ! -f "$DEPLOY_DIR/app/sky-server-1.0-SNAPSHOT.jar" ]]; then
  bash "$DEPLOY_DIR/scripts/build-app.sh"
fi
bash "$DEPLOY_DIR/scripts/start.sh" single
source "$DEPLOY_DIR/scripts/compose-common.sh" single
app_binding=$("${COMPOSE[@]}" port app 8080)
export JAVA_BASE_URL="http://127.0.0.1:${app_binding##*:}"
for (( attempt = 1; attempt <= 60; attempt++ )); do
  if curl --noproxy '*' --fail --silent --max-time 5 --output /dev/null \
      "$JAVA_BASE_URL/user/shop/status"; then
    break
  fi
  if (( attempt == 60 )); then
    echo "Java 未就绪，请检查 single 的 app 日志。" >&2
    exit 1
  fi
  sleep 2
done
# Read the resolved Java container setting without printing the Compose environment.
SKY_JWT_USER_SECRET_KEY=$("${COMPOSE[@]}" config --format json | python3 -c \
  'import json, sys; print(json.load(sys.stdin)["services"]["app"]["environment"]["SKY_JWT_USER_SECRET_KEY"])')
export SKY_JWT_USER_SECRET_KEY
cd "$REPO_DIR/sky-agent"
docker compose up -d --wait db qdrant
uv sync --frozen
uv run --frozen python -m scripts.rag_ingest
exec uv run --frozen uvicorn app.main:app --host 127.0.0.1 --port "${AGENT_PORT:-8000}"
