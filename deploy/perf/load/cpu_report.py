"""Summarize container CPU and TCP counters during the JTL request window (NTP required)."""
import argparse
import csv
from bisect import bisect_left, bisect_right
from collections import defaultdict
from pathlib import Path


def covering_samples(samples, start, end):
    stamps = sorted(samples)
    first = bisect_right(stamps, start) - 1
    last = bisect_left(stamps, end)
    if first < 0 or last >= len(stamps):
        raise ValueError('Sampler did not cover the entire request window; verify time sync and sample duration')
    return stamps[first:last + 1]


def report_cpu(by_time, start, end):
    stamps = covering_samples(by_time, start, end)
    services = sorted(by_time[stamps[0]])
    peak = dict.fromkeys([*services, 'total'], 0.0)
    usage_usec = dict.fromkeys(services, 0.0)
    for left, right in zip(stamps, stamps[1:]):
        if by_time[left].keys() != by_time[right].keys():
            raise ValueError(f'Incomplete CPU samples between {left} and {right}')
        interval_ns = right - left
        overlap_ns = min(end, right) - max(start, left)
        interval_cores = 0.0
        for service in services:
            delta_usec = by_time[right][service] - by_time[left][service]
            if delta_usec < 0:
                raise ValueError(f'CPU counter reset for {service} between {left} and {right}')
            cores = delta_usec * 1000 / interval_ns
            interval_cores += cores
            peak[service] = max(peak[service], cores)
            # Prorate boundary intervals using their average CPU rate.
            usage_usec[service] += delta_usec * overlap_ns / interval_ns
        peak['total'] = max(peak['total'], interval_cores)

    total_usec = sum(usage_usec.values())
    print('CPU peak (cores)', {service: round(value, 3) for service, value in peak.items()})
    print('CPU usage in request window (vCPU·s, % of sampled container CPU)')
    for service, value in usage_usec.items():
        percent = value * 100 / total_usec if total_usec else 0.0
        print(f'  {service}: {value / 1_000_000:.6f} ({percent:.2f}%)')
    print(f'  total: {total_usec / 1_000_000:.6f}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('observe', type=Path)
    parser.add_argument('jtl', type=Path)
    args = parser.parse_args()

    with args.jtl.open(newline='') as file:
        rows = list(csv.DictReader(file))
    if not rows:
        parser.error('JTL contains no requests')
    start = min(int(row['timeStamp']) for row in rows) * 1_000_000
    end = max(int(row['timeStamp']) + int(row['elapsed']) for row in rows) * 1_000_000

    by_time = defaultdict(dict)
    with (args.observe / 'cpu.csv').open(newline='') as file:
        for row in csv.DictReader(file):
            by_time[int(row['epoch_ns'])][row['service']] = int(row['usage_usec'])

    tcp = defaultdict(dict)
    with (args.observe / 'tcp.csv').open(newline='') as file:
        for row in csv.DictReader(file):
            tcp[int(row['epoch_ns'])][row['service']] = row

    try:
        ticks = covering_samples(tcp, start, end)
        report_cpu(by_time, start, end)
    except ValueError as error:
        parser.error(str(error))

    for service, row in tcp[ticks[-1]].items():
        print(service, {
            key: int(row[key]) - int(tcp[ticks[0]][service][key])
            for key in ('ListenOverflows', 'ListenDrops', 'RetransSegs', 'ActiveOpens')
        })


if __name__ == '__main__':
    main()
