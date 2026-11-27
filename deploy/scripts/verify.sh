#!/usr/bin/env bash
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/compose-common.sh" "${1:-dev}"
"${COMPOSE[@]}" ps
if [[ "$MODE" = backend ]]; then
  curl --fail --show-error --silent http://127.0.0.1:18080/user/shop/status
  echo
  exit 0
fi
"${COMPOSE[@]}" exec -T nginx nginx -t
"${COMPOSE[@]}" exec -T nginx wget -q -O /dev/null http://127.0.0.1/
if [[ "$MODE" = single || "$MODE" = ha || "$MODE" = dev-backend ]]; then
  "${COMPOSE[@]}" exec -T nginx wget -qO- http://127.0.0.1/user/shop/status
  echo
fi
"${COMPOSE[@]}" exec -T mysql sh -c 'MYSQL_PWD="$MYSQL_PASSWORD" mysql -u"$MYSQL_USER" "$MYSQL_DATABASE" -e "SELECT 1; SHOW TABLES;"'
"${COMPOSE[@]}" exec -T redis-cache sh -c 'REDISCLI_AUTH="$REDIS_PASSWORD" redis-cli ping'
if [[ "$MODE" = ha ]]; then
  for n in sentinel-1 sentinel-2 sentinel-3; do
    "${COMPOSE[@]}" exec -T "$n" redis-cli -p 26379 SENTINEL CKQUORUM seckill-master
    "${COMPOSE[@]}" exec -T "$n" redis-cli -p 26379 SENTINEL get-master-addr-by-name seckill-master
  done
  for n in redis-master redis-replica-1 redis-replica-2; do
    "${COMPOSE[@]}" exec -T "$n" sh -c 'REDISCLI_AUTH="$REDIS_PASSWORD" redis-cli INFO replication'
  done
  "${COMPOSE[@]}" exec -T namesrv-a sh mqadmin clusterList -n namesrv-a:9876
else
  "${COMPOSE[@]}" exec -T redis-seckill sh -c 'REDISCLI_AUTH="$REDIS_PASSWORD" redis-cli ping'
  # dev 公布宿主机地址，不能从容器内用 127.0.0.1 检验其他容器的 Broker。
  "${COMPOSE[@]}" exec -T rmqnamesrv sh mqadmin clusterList -n rmqnamesrv:9876
fi
echo '以上仅基础连通性检查；仍需测试登录、下单、秒杀、MQ 消费、持久化恢复和 HA 故障切换。'
