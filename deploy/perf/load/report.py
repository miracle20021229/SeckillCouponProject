"""Report JTL latency, concurrency and unique-coupon accepted counts. Optionally join server logs."""
import argparse
import bisect
import csv
import json
import math
import statistics
from collections import Counter
from pathlib import Path

def quantile(values, q):
    return sorted(values)[math.ceil(len(values)*q)-1]

def log_rows(path):
    with path.open(errors='replace') as f:
        for line in f:
            yield dict(field.split('=',1) for field in line.split() if '=' in field)

def summarize(args):
    with args.jtl.open() as f:
        rows = list(csv.DictReader(f))
    if not rows:
        raise ValueError('JTL contains no samples')
    starts = [int(r['timeStamp']) for r in rows]
    ends = sorted(s + int(r['elapsed']) for s,r in zip(starts,rows))
    start = min(starts)
    window = [r for r,s in zip(rows,starts) if not args.open_model or start+15000 <= s < start+90000]
    elapsed = [int(r['elapsed']) for r in window]
    if not elapsed:
        raise ValueError('No samples in the measurement window')
    accepted = [r for r in rows if r['success']=='true']
    sold_out = sum(r.get('soldOut')=='true' for r in rows)
    results = dict(total=len(rows), accepted=len(accepted), sold_out=sold_out, errors=len(rows)-len(accepted)-sold_out,
                   window_requests=len(window), window_p50_ms=quantile(elapsed,.5), window_p99_ms=quantile(elapsed,.99),
                   window_error_rate=sum(r['success']!='true' and r.get('soldOut')!='true' for r in window)/len(window),
                   first_to_last_start_ms=max(starts)-start,
                   peak_in_flight_ms_resolution=max(i+1-bisect.bisect_left(ends,t) for i,t in enumerate(sorted(starts))))
    if args.open_model:
        results['actual_rps_after_15s']=len(window)/75
        results['accepted_by_coupon']=dict(Counter(r['coupon'] for r in accepted))
    if args.nginx and args.tomcat:
        slow = sorted(window,key=lambda r:int(r['elapsed']),reverse=True)[:math.ceil(len(window)*.01)]
        ids = {r['requestId'] for r in slow if r.get('requestId')}
        nginx = {r['request_id']:r for r in log_rows(args.nginx) if r.get('request_id') in ids}
        tomcat = {r['request_id']:r for file in args.tomcat for r in log_rows(file) if r.get('request_id') in ids}
        if len(nginx.keys() & tomcat.keys()) != len(slow):
            raise ValueError('Slowest 1% do not all have correlated logs; inspect failed requests or log flush')
        before = [int(tomcat[i]['tomcat_start_ms'])-round(1000*float(tomcat[i]['nginx_proxy_start_s'])) for i in ids]
        results['slow_count']=len(slow)
        results['slow_median_proxy_to_tomcat_ms']=statistics.median(before)
        results['slow_median_upstream_connect_ms']=statistics.median(float(nginx[i]['upstream_connect_s'])*1000 for i in ids)
        results['slow_median_tomcat_elapsed_ms']=statistics.median(int(tomcat[i]['elapsed_ms']) for i in ids)
    return results

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('jtl',type=Path)
    parser.add_argument('--open-model',action='store_true')
    parser.add_argument('--nginx',type=Path)
    parser.add_argument('--tomcat',type=Path,nargs='+')
    args=parser.parse_args()
    if bool(args.nginx)!=bool(args.tomcat):
        parser.error('Supply both log types')
    print(json.dumps(summarize(args),ensure_ascii=False,indent=2))
