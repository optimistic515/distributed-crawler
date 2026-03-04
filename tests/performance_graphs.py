"""
Read exported CSV metric data and generate performance graphs.
Outputs PNG files into results/plots
"""
import os
import csv
import math
import argparse
import matplotlib.pyplot as plt
import numpy as np

RESULTS_DIR = 'results'
PLOTS_DIR = os.path.join(RESULTS_DIR, 'plots')
os.makedirs(PLOTS_DIR, exist_ok=True)

def read_csv(path):
    data = []
    with open(path, 'r', encoding='utf-8') as f:
        r = csv.reader(f)
        next(r, None)
        for row in r:
            try:
                data.append((float(row[0]), float(row[1])))
            except Exception:
                continue
    return data

def compute_throughput(pages_csv, duration):
    data = read_csv(pages_csv)
    if not data:
        return 0.0
    first = data[0][1]
    last = data[-1][1]
    pages = last - first
    return pages / duration if duration > 0 else 0.0

def generate_plots(summary_csv):
    # summary_csv: CSV with columns workers,duration,throughput
    workers = []
    durations = []
    throughputs = []
    with open(summary_csv, 'r', encoding='utf-8') as f:
        r = csv.reader(f)
        next(r, None)
        for row in r:
            w = int(row[0])
            d = float(row[1])
            t = float(row[2])
            workers.append(w)
            durations.append(d)
            throughputs.append(t)

    # Throughput vs Number of Workers
    plt.figure()
    plt.plot(workers, throughputs, marker='o')
    plt.xlabel('Workers')
    plt.ylabel('Throughput (pages/sec)')
    plt.title('Throughput vs Number of Workers')
    plt.grid(True)
    plt.savefig(os.path.join(PLOTS_DIR, 'throughput_vs_workers.png'))

    # Total Execution Time vs Workers
    plt.figure()
    plt.plot(workers, durations, marker='o')
    plt.xlabel('Workers')
    plt.ylabel('Total Execution Time (s)')
    plt.title('Total Execution Time vs Workers')
    plt.grid(True)
    plt.savefig(os.path.join(PLOTS_DIR, 'time_vs_workers.png'))

    # Speedup and Efficiency
    T1 = durations[0]
    speedups = [T1 / d if d > 0 else 0 for d in durations]
    efficiencies = [s / w for s, w in zip(speedups, workers)]

    plt.figure()
    plt.plot(workers, speedups, marker='o', label='Observed')
    plt.plot(workers, workers, '--', label='Ideal')
    plt.xlabel('Workers')
    plt.ylabel('Speedup')
    plt.title('Speedup Curve')
    plt.legend()
    plt.grid(True)
    plt.savefig(os.path.join(PLOTS_DIR, 'speedup_curve.png'))

    plt.figure()
    plt.plot(workers, efficiencies, marker='o')
    plt.xlabel('Workers')
    plt.ylabel('Efficiency')
    plt.title('Efficiency Curve')
    plt.grid(True)
    plt.savefig(os.path.join(PLOTS_DIR, 'efficiency_curve.png'))

    # Latency distribution: attempt to read processing_time_seconds_bucket from first run folder
    # find any processing_time CSV
    proc_csv = None
    for root, dirs, files in os.walk(RESULTS_DIR):
        for f in files:
            if 'processing_time_seconds_bucket.csv' in f:
                proc_csv = os.path.join(root, f)
                break
        if proc_csv:
            break
    if proc_csv:
        data = read_csv(proc_csv)
        values = [v for _, v in data]
        plt.figure()
        plt.hist(values, bins=50)
        plt.xlabel('Processing time (s)')
        plt.ylabel('Frequency')
        plt.title('Latency Distribution')
        plt.savefig(os.path.join(PLOTS_DIR, 'latency_histogram.png'))

    # CPU Usage vs Workers: attempt to read process_cpu_seconds_total and compute delta/time
    cpu_vals = []
    for root, dirs, files in os.walk(RESULTS_DIR):
        for f in files:
            if 'process_cpu_seconds_total.csv' in f:
                p = os.path.join(root, f)
                data = read_csv(p)
                if len(data) >= 2:
                    cpu_time = data[-1][1] - data[0][1]
                    duration = data[-1][0] - data[0][0]
                    cpu_vals.append(cpu_time / duration if duration > 0 else 0)
    if cpu_vals and len(cpu_vals) == len(workers):
        plt.figure()
        plt.plot(workers, cpu_vals, marker='o')
        plt.xlabel('Workers')
        plt.ylabel('CPU seconds per sec (approx)')
        plt.title('CPU Usage vs Workers')
        plt.grid(True)
        plt.savefig(os.path.join(PLOTS_DIR, 'cpu_vs_workers.png'))

    print('Plots saved to', PLOTS_DIR)

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--summary', default=os.path.join(RESULTS_DIR, 'summary.csv'))
    args = parser.parse_args()
    generate_plots(args.summary)
