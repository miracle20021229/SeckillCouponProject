"""Sample cumulative MySQL rows and RocketMQ consumer lag throughout an open-model run."""
import argparse
import csv
import re
import time
from pathlib import Path
from service import inside, sql

p=argparse.ArgumentParser(description=__doc__)
p.add_argument('coupons',type=Path)
p.add_argument('result',type=Path)
p.add_argument('--seconds',type=int,default=150)
args=p.parse_args()
ids=[int(i) for i in args.coupons.read_text().split()]
if not ids or min(ids)<=0:
    p.error('Missing valid coupon IDs')
where=','.join(map(str,ids))
until=time.monotonic()+args.seconds
with args.result.open('x',buffering=1) as out:
    writer=csv.writer(out)
    writer.writerow(['epoch_s','mysql_rows','mysql_rows_per_s','mq_diff'])
    prev=None
    while time.monotonic()<until:
        rows=int(sql(f'SELECT COUNT(*) FROM user_coupon WHERE coupon_id IN ({where});'))
        now=time.time()
        progress=inside('rmqbroker','sh','mqadmin','consumerProgress','-n','rmqnamesrv:9876','-g','sky-seckill-coupon-claim-consumer')
        match=re.search(r'Consume Diff Total\s*:\s*(\d+)',progress,re.I)
        lag=int(match[1]) if match else ''
        writer.writerow([now,rows,round((rows-prev[1])/(now-prev[0]),2) if prev else '',lag])
        if not match:
            raise ValueError('Cannot parse consumerProgress. Check its raw output before interpreting lag.')
        prev=now,rows
        time.sleep(3)
