"""Summarize repeated rounds from JSON reports produced by report.py."""
import argparse
import json
import statistics
from pathlib import Path
p=argparse.ArgumentParser(description=__doc__)
p.add_argument('reports',nargs='+',type=Path)
args=p.parse_args()
data=[json.loads(file.read_text()) for file in args.reports]
for key in ['window_p50_ms','window_p99_ms','peak_in_flight_ms_resolution','first_to_last_start_ms',
            'window_error_rate','actual_rps_after_15s','slow_median_proxy_to_tomcat_ms','slow_median_tomcat_elapsed_ms']:
    if all(key in row for row in data):
        values=[row[key] for row in data]
        print(f'{key}: n={len(values)} median={statistics.median(values):g} range=[{min(values):g}, {max(values):g}]')
