"""Run on the service ECS, inside the extracted deploy tree (Python 3.9+)."""
import argparse
import base64
import csv
import hashlib
import hmac
import json
import os
import subprocess
import time
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.request import ProxyHandler, Request, build_opener

ROOT = Path(__file__).resolve().parents[1]
COMPOSE = str(ROOT / 'perf/compose')
LOCAL = build_opener(ProxyHandler({}))


def env_values():
    lines = (ROOT / 'env/docker.env').read_text().splitlines()
    return dict(line.split('=', 1) for line in lines if '=' in line and not line.startswith('#'))


def inside(service, *args, input_text=None):
    result = subprocess.run([COMPOSE, 'exec', '-T', service, *args], text=True,
                            input=input_text, stdout=subprocess.PIPE, check=True)
    return result.stdout.strip()


def sql(query):
    return inside('mysql', 'sh', '-ec',
                  'MYSQL_PWD="$MYSQL_PASSWORD" exec mysql --batch --skip-column-names '
                  '--default-character-set=utf8mb4 -u"$MYSQL_USER" "$MYSQL_DATABASE"', input_text=query)


def redis(*args):
    return inside('redis-seckill', 'sh', '-ec', 'REDISCLI_AUTH="$REDIS_PASSWORD" exec redis-cli --raw "$@"',
                  'sh', *args)


def jwt(secret, claim, identity):
    def encode(data):
        return base64.urlsafe_b64encode(data).rstrip(b'=')
    header = encode(b'{"alg":"HS256","typ":"JWT"}')
    payload = encode(json.dumps({claim: identity, 'exp': int(time.time()) + 36000}).encode())
    unsigned = header + b'.' + payload
    signature = hmac.digest(hashlib.sha256(secret.encode()).digest(), unsigned, 'sha256')
    return (unsigned + b'.' + encode(signature)).decode()


def users(output):
    cfg = env_values()
    # Reuse the repository cohort and its idempotent insert, with the larger cohort size.
    seed = (ROOT / 'config/mysql/optional/create_jmeter_users_1200.sql').read_text()
    seed = seed.replace('cte_max_recursion_depth = 2000', 'cte_max_recursion_depth = 5500')
    seed = seed.replace('WHERE `number` < 1200', 'WHERE `number` < 5000')
    sql(seed)
    rows = sql("SELECT id,openid FROM user WHERE openid REGEXP '^jmeter_user_[0-9]{6}$' "
               "AND openid BETWEEN 'jmeter_user_000001' AND 'jmeter_user_005000' ORDER BY openid;").splitlines()
    ids = [row.split('\t') for row in rows]
    if len(ids) != 5000 or len({r[1] for r in ids}) != 5000:
        raise ValueError('Expected exactly 5000 distinct seeded users')
    with output.open('x', newline='') as stream:
        writer = csv.writer(stream)
        writer.writerow(['user_id', 'authentication'])
        for uid, _ in ids:
            writer.writerow([uid, jwt(cfg['SKY_JWT_USER_SECRET_KEY'], 'userId', int(uid))])


def coupon(stock):
    if stock <= 0:
        raise ValueError('Stock must be positive')
    cfg = env_values()
    host = cfg['WEB_BIND_ADDRESS']
    port = int(cfg.get('WEB_PORT', 80))
    admin = int(sql('SELECT id FROM employee WHERE id=1 AND status=1;'))
    token = jwt(cfg['SKY_JWT_ADMIN_SECRET_KEY'], 'empId', admin)

    def post(path, body=None):
        req = Request(f'http://{host}:{port}/api/seckillCoupon' + path, method='POST',
                      headers={'Content-Type': 'application/json', 'token': token},
                      data=json.dumps(body).encode() if body else b'')
        with LOCAL.open(req, timeout=20) as response:
            result = json.load(response)
        if result['code'] != 1:
            raise RuntimeError(result.get('msg', 'Coupon administration failed'))

    name = 'perf-' + uuid.uuid4().hex
    now = datetime.now(timezone(timedelta(hours=8)))
    fmt = '%Y-%m-%d %H:%M:%S'
    post('', {'name': name, 'totalStock': stock, 'thresholdAmount': 10, 'discountAmount': 1,
              'claimStartTime': (now - timedelta(minutes=1)).strftime(fmt),
              'claimEndTime': (now + timedelta(days=1)).strftime(fmt)})
    cid = int(sql(f"SELECT id FROM seckill_coupon WHERE name='{name}';"))
    post(f'/status/1?id={cid}')
    for _ in range(30):
        if redis('HMGET', f'seckill:coupon:{{{cid}}}:activity', 'status', 'stock').splitlines() == ['1', str(stock)]:
            return cid
        time.sleep(0.25)
    raise RuntimeError(f'Coupon {cid} failed Redis warmup')


def verify(cid, accepted):
    if accepted < 0 or cid <= 0:
        raise ValueError('Invalid coupon or accepted count')
    key = f'seckill:coupon:{{{cid}}}'
    deadline = time.monotonic() + 180
    while True:
        row = sql(f"SELECT total_stock,remaining_stock,COUNT(u.id),COUNT(DISTINCT u.user_id) "
                  f"FROM seckill_coupon c LEFT JOIN user_coupon u ON u.coupon_id=c.id "
                  f"WHERE c.id={cid} AND c.name LIKE 'perf-%' GROUP BY c.id;")
        total, mysql_stock, rows, distinct = map(int, row.split())
        stock = int(redis('HGET', key + ':activity', 'stock'))
        users_count = int(redis('SCARD', key + ':users'))
        claims = int(redis('HLEN', key + ':claims'))
        result = dict(coupon=cid, accepted=accepted, mysql=rows, distinct=distinct, redis_users=users_count,
                      redis_claims=claims, redis_stock=stock, mysql_stock=mysql_stock, initial=total)
        if rows == distinct == users_count == claims == accepted and stock == mysql_stock == total - accepted:
            print(json.dumps(result))
            return
        if time.monotonic() >= deadline:
            raise SystemExit('Settlement mismatch: ' + json.dumps(result))
        time.sleep(1)


if __name__ == '__main__':
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='cmd', required=True)
    commands.add_parser('users').add_argument('output', type=Path)
    create = commands.add_parser('coupon')
    create.add_argument('stock', type=int)
    create.add_argument('--count', type=int, default=1)
    check = commands.add_parser('verify')
    check.add_argument('coupon', type=int)
    check.add_argument('accepted', type=int)
    args = parser.parse_args()
    if args.cmd == 'users':
        users(args.output)
    elif args.cmd == 'coupon':
        if args.count < 1:
            parser.error('count must be positive')
        for _ in range(args.count):
            print(coupon(args.stock), flush=True)
    else:
        verify(args.coupon, args.accepted)
