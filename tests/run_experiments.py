"""
Run distributed crawler experiments across different worker counts, collect timings and Prometheus data, and produce graphs.

Requirements: docker-compose in PATH and running from repo root.

Usage: python tests/run_experiments.py --counts 1 3 5 --tasks 500
"""
import os
import time
import csv
import subprocess
import argparse
from datetime import datetime, timezone
import requests
import redis

ROOT = os.path.dirname(os.path.dirname(__file__))
RESULTS = os.path.join(ROOT, 'results')
os.makedirs(RESULTS, exist_ok=True)

PROM_URL = os.environ.get('PROMETHEUS_URL', 'http://localhost:9090')
REDIS_HOST = os.environ.get('REDIS_HOST', 'localhost')
REDIS_PORT = int(os.environ.get('REDIS_PORT', 6379))

def docker_compose_scale(workers):
    cmd = ['docker-compose', 'up', '--build', '--scale', f'worker={workers}', '-d']
    subprocess.check_call(cmd)

def wait_seconds(s):
    time.sleep(s)

def push_tasks(count):
    cmd = ['python', 'tests/load_generator.py', '--count', str(count)]
    subprocess.check_call(cmd)

def redis_queue_len():
    r = redis.Redis(host=REDIS_HOST, port=REDIS_PORT, db=0)
    try:
        return r.llen('url_queue')
    except Exception:
        return None

def timestamp_iso(ts=None):
    return datetime.utcnow().replace(tzinfo=timezone.utc).isoformat()

def export_prom(start_iso, end_iso, outdir):
    cmd = ['python', 'tests/prometheus_exporter.py', '--prom', PROM_URL, '--start', start_iso, '--end', end_iso, '--outdir', outdir]
    subprocess.check_call(cmd)

def run_one_experiment(workers, tasks, outdir):
    print('Scaling to', workers, 'workers')
    docker_compose_scale(workers)
    print('Waiting for services to start...')
    wait_seconds(8)
    # flush redis queue and visited set to reset experiment
    r = redis.Redis(host=REDIS_HOST, port=REDIS_PORT, db=0)
    try:
        r.delete('visited_urls')
        r.delete('url_queue')
    except Exception:
        pass
    print('Pushing tasks:', tasks)
    start_iso = timestamp_iso()
    t0 = time.time()
    push_tasks(tasks)
    # wait until queue drained
    while True:
        q = redis_queue_len()
        if q == 0:
            # small grace
            time.sleep(2)
            if redis_queue_len() == 0:
                break
        time.sleep(1)
    t1 = time.time()
    end_iso = timestamp_iso()
    duration = t1 - t0
    print(f'Run finished: workers={workers}, duration={duration:.2f}s')
    # export prometheus data for this run
    os.makedirs(outdir, exist_ok=True)
    export_prom(start_iso, end_iso, outdir)
    return duration

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--counts', nargs='+', type=int, default=[1,3,5])
    parser.add_argument('--tasks', type=int, default=500)
    parser.add_argument('--summary', default=os.path.join(RESULTS, 'summary.csv'))
    args = parser.parse_args()

    with open(args.summary, 'w', newline='', encoding='utf-8') as sf:
        w = csv.writer(sf)
        w.writerow(['workers', 'duration_sec', 'throughput_pages_per_sec'])
        for c in args.counts:
            outdir = os.path.join(RESULTS, f'run_{c}')
            start = time.time()
            duration = run_one_experiment(c, args.tasks, outdir)
            # attempt to compute throughput from exporter CSV
            pages_csv = os.path.join(outdir, 'crawler_pages_crawled_total.csv')
            throughput = 0.0
            if os.path.exists(pages_csv):
                # compute pages delta / duration
                with open(pages_csv, 'r', encoding='utf-8') as f:
                    lines = f.read().strip().splitlines()
                    if len(lines) >= 2:
                        first = float(lines[1].split(',')[1])
                        last = float(lines[-1].split(',')[1])
                        pages = last - first
                        throughput = pages / duration if duration > 0 else 0.0
            w.writerow([c, f'{duration:.3f}', f'{throughput:.6f}'])
    print('Experiments complete. Summary saved to', args.summary)

if __name__ == '__main__':
    main()
