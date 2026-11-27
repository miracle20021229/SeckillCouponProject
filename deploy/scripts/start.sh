#!/usr/bin/env bash
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/compose-common.sh" "${1:-dev}"
if [[ ! -f env/docker.env ]]; then
  echo '请先运行 python3 deploy/scripts/init-env.py 生成私有环境文件。' >&2
  exit 1
fi
if grep -q CHANGE_ME env/docker.env; then echo 'docker.env 仍有未填写的占位符' >&2; exit 1; fi
"${COMPOSE[@]}" config --quiet
if [[ "$MODE" = dev || "$MODE" = dev-backend ]]; then
  up_args=(-d)
  if [[ "$MODE" = dev-backend ]]; then up_args+=(--wait); fi
  "${COMPOSE[@]}" up "${up_args[@]}" mysql redis-cache redis-seckill rmqnamesrv rmqbroker nginx
else
  test -f app/sky-server-1.0-SNAPSHOT.jar || { echo '缺少 JAR：先执行 bash deploy/scripts/build-app.sh，或在完整交付包中启动。' >&2; exit 1; }
  if [[ "$MODE" = backend ]]; then
    bash "$DEPLOY_DIR/scripts/start.sh" dev-backend
  fi
  "${COMPOSE[@]}" up -d --build
fi
"${COMPOSE[@]}" ps
echo "启动命令已提交，尚不代表业务健康。运行 bash scripts/verify.sh $MODE 验证。"
