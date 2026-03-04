"""
Query Prometheus HTTP API for specified metrics over a time range and save CSVs.

Usage:
  python tests/prometheus_exporter.py --start <start_iso> --end <end_iso> --outdir results/run_1
"""
import os
import csv
import time
import argparse
import requests
import redis
from datetime import datetime

DEFAULT_PROM = os.environ.get('PROMETHEUS_URL', 'http://localhost:9090')
DEFAULT_REDIS = os.environ.get('REDIS_HOST', 'localhost')
DEFAULT_REDIS_PORT = int(os.environ.get('REDIS_PORT', 6379))

METRICS = [
    'crawler_pages_crawled_total',
    'crawler_pages_failed_total',
    # processing_time histogram name may vary; attempt common names
    'processing_time_seconds_bucket',
    'process_cpu_seconds_total',
]

def query_range(prom_url, metric, start_ts, end_ts, step='1s'):
    q = f'{prom_url}/api/v1/query_range'
    params = {
        'query': metric,
        'start': start_ts,
        'end': end_ts,
        'step': step,
    }
    r = requests.get(q, params=params, timeout=30)
    r.raise_for_status()
    return r.json()

def save_csv(out_dir, name, data):
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, f'{name}.csv')
    # data expected to be list of (timestamp, value)
    with open(path, 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f)
        w.writerow(['timestamp', 'value'])
        for ts, v in data:
            w.writerow([ts, v])
    return path

def get_redis_queue_length(host, port):
    r = redis.Redis(host=host, port=port, db=0)
    try:
        return r.llen('url_queue')
    except Exception:
        return None

def fetch_and_save(prom_url, redis_host, redis_port, start_iso, end_iso, out_dir):
    # convert ISO to RFC3339 timestamps
    start = start_iso
    end = end_iso
    for m in METRICS:
        try:
            resp = query_range(prom_url, m, start, end, step='1s')
        except Exception as e:
            print('skip metric', m, 'error', e)
            continue
        # flatten results: sum series or pick first
        rows = []
        try:
            for series in resp.get('data', {}).get('result', []):
                for ts, val in series.get('values', []):
                    rows.append((float(ts), float(val)))
        except Exception:
            rows = []
        if rows:
            rows.sort()
            save_csv(out_dir, m, rows)
    # save queue length at end
    qlen = get_redis_queue_length(redis_host, redis_port)
    save_csv(out_dir, 'queue_length_snapshot', [(time.time(), qlen if qlen is not None else -1)])

def iso_now():
    return datetime.utcnow().isoformat() + 'Z'

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--prom', default=DEFAULT_PROM)
    parser.add_argument('--redis-host', default=DEFAULT_REDIS)
    parser.add_argument('--redis-port', default=DEFAULT_REDIS_PORT, type=int)
    parser.add_argument('--start', default=None)
    parser.add_argument('--end', default=None)
    parser.add_argument('--outdir', default='results')
    args = parser.parse_args()

    end = args.end or iso_now()
    start = args.start or (datetime.utcnow().isoformat() + 'Z')
    fetch_and_save(args.prom, args.redis_host, args.redis_port, start, end, args.outdir)
