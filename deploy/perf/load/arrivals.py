"""Run one 90s open-model tier using fresh coupons, once per token/coupon pair."""
import argparse
import csv
import ipaddress
import math
import os
import random
import subprocess
from pathlib import Path

p = argparse.ArgumentParser(description=__doc__)
p.add_argument('host')
p.add_argument('rate', type=int)
p.add_argument('users', type=Path)
p.add_argument('coupons', type=Path, help='One fresh coupon ID per line, each with stock >=5000')
p.add_argument('result_dir', type=Path)
p.add_argument('--port', type=int, default=80)
args = p.parse_args()
networks = ['10.0.0.0/8', '172.16.0.0/12', '192.168.0.0/16']
if not any(ipaddress.ip_address(args.host) in ipaddress.ip_network(net) for net in networks):
    p.error('Enter the service ECS private IPv4 address')
if args.rate < 1 or not 1 <= args.port <= 65535:
    p.error('Invalid rate or port')
root = Path(__file__).resolve().parent
with args.users.open() as f:
    tokens = [row['authentication'] for row in csv.DictReader(f)]
coupons = args.coupons.read_text().split()
if len(tokens) != 5000 or len(set(tokens)) != len(tokens):
    p.error('Expected 5000 unique tokens')
if len(set(coupons)) != len(coupons) or not all(i.isdecimal() and int(i) > 0 for i in coupons):
    p.error('Enter distinct positive coupon IDs')
minimum = math.ceil(args.rate * 90 * 1.10 / len(tokens))
if len(coupons) < minimum:
    p.error(f'Prepare at least {minimum} fresh coupons')
os.umask(0o077)
args.result_dir.mkdir(parents=True, exist_ok=False)
data = args.result_dir.resolve() / 'pairs.csv'
# Shuffle integer indexes to keep memory proportional to the number of pairs.
order = list(range(len(tokens) * len(coupons)))
random.Random(42).shuffle(order)
with data.open('x') as f:
    f.write('authentication,coupon\n')
    for index in order:
        coupon, user = divmod(index, len(tokens))
        f.write(f'{tokens[user]},{coupons[coupon]}\n')
try:
    cmd = [str(root / 'jmeter/bin/jmeter'), '-n', '-t', str(root/'arrival.jmx'), '-Jhost='+args.host,
           f'-Jport={args.port}', f'-Jrate={args.rate}', '-Jdata='+str(data), '-Jsample_variables=coupon',
           '-Jjmeter.save.saveservice.output_format=csv', '-Jjmeter.save.saveservice.timestamp_format=ms',
           '-l', str(args.result_dir/'result.jtl'), '-j', str(args.result_dir/'jmeter.log')]
    env = {**os.environ, 'JAVA_HOME': str(root/'java'), 'HEAP': '-Xms2g -Xmx4g'}
    subprocess.run(cmd, env=env, check=True)
finally:
    data.unlink(missing_ok=True)
