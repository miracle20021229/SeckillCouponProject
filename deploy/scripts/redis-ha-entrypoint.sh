#!/bin/sh
set -eu
umask 077
: "${REDIS_PASSWORD:?missing REDIS_PASSWORD}"
case "$REDIS_PASSWORD" in *[!A-Za-z0-9_-]*|'') echo 'Redis HA password must contain only letters, digits, _ and -' >&2; exit 1;; esac
if [ ! -f /data/node.conf ]; then cp /config/node.conf /data/node.conf; fi
if [ "${REDIS_MODE:-server}" = sentinel ]; then
    sed '/^sentinel auth-pass /d' /data/node.conf > /data/node.conf.tmp
    printf '\nsentinel auth-pass seckill-master %s\n' "$REDIS_PASSWORD" >> /data/node.conf.tmp
else
    sed '/^requirepass /d; /^masterauth /d' /data/node.conf > /data/node.conf.tmp
    printf '\nrequirepass %s\nmasterauth %s\n' "$REDIS_PASSWORD" "$REDIS_PASSWORD" >> /data/node.conf.tmp
fi
mv /data/node.conf.tmp /data/node.conf
if [ "${REDIS_MODE:-server}" = sentinel ]; then
    exec /usr/local/bin/docker-entrypoint.sh redis-server /data/node.conf --sentinel
else
    exec /usr/local/bin/docker-entrypoint.sh redis-server /data/node.conf
fi
