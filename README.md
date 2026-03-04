# Fault-Tolerant Distributed Crawler (aiohttp + asyncio)

Production-grade README — Distributed Parallel & Fault-Tolerant Crawler

[![CI](https://github.com/OWNER/REPO/actions/workflows/ci.yml/badge.svg)](https://github.com/OWNER/REPO/actions/workflows/ci.yml)

This project demonstrates parallel and distributed computing concepts using a web-crawling use-case. It's designed for academic evaluation (Parallel & Distributed Computing) and engineered for realistic behavior: horizontal scaling, fault tolerance, deduplication, metrics, and experimental benchmarking.

Contents
- `producer/` — seed producer that enqueues URLs into Redis
- `redis_queue/redis_queue.py` — queue + dedup + dead-letter helpers
- `crawler/` — async crawler (`async_crawler.py`) and multi-process worker (`worker.py`)
- `database/` — MongoDB storage helpers
- `monitoring/` — Prometheus metrics instrumentation
- `prometheus/` — Prometheus config & alerting rules
- `tests/` — benchmarking, exporter and experiment runner scripts

Architecture overview
---------------------
High-level components:

 - Seed Producer: loads seed URLs and pushes into Redis queue.
 - Redis: task queue (`url_queue`), dedup set (`visited_urls`), and `dead_letter` for overflow/failed items.
 - Workers: Dockerized processes. Each container runs multiple worker processes; each process runs an asyncio loop with a semaphore-limited concurrency pool.
 - MongoDB: stores `crawled_pages`, `failed_urls`, and metadata.
 - Prometheus + Grafana: monitoring, metrics scraping and dashboards; alerting rules are provided.

Component diagram (Mermaid)

```mermaid
flowchart LR
	A[Seed Producer] -->|LPUSH| B[Redis url_queue]
	B -->|BRPOP| C[Worker Container N]
	C --> D[Async fetch & parse]
	D --> E[MongoDB]
	C -->|metrics| F[Prometheus] --> G[Grafana]
	B --> H[dead_letter]
```

How to run locally (Docker)
---------------------------
Prereqs: Docker & Docker Compose installed.

1. Build and start services (includes Redis, MongoDB, Prometheus, Grafana):

```bash
docker-compose up --build --scale worker=3
```

2. Seed the queue (local example):

```bash
python producer/seed_producer.py
# or push a large list with tests/load_generator.py
python tests/load_generator.py --count 1000
```

3. Monitor:
 - Prometheus: http://localhost:9090
 - Grafana: http://localhost:3000 (admin/admin)

Metrics explanation
-------------------
Instrumented metrics (Prometheus):

 - `processing_time_seconds` (Histogram, label: `worker`) — per-request latency buckets
 - `crawler_errors_total` (Counter, labels: `worker`, `error_type`) — errors
 - `crawler_pages_crawled_total` (Counter, label: `worker`) — successful pages
 - `crawler_pages_failed_total` (Counter, label: `worker`) — permanent failures

Metrics are exposed by each worker process on `:8000` and scraped by Prometheus. The histogram yields _bucket_ metrics: `processing_time_seconds_bucket`, `_sum`, `_count`.

Alert rules explanation
-----------------------
Prometheus alert rules are in `prometheus/rules.yml`.

Key alerts:

 - `HighErrorRate`: fires when error rate (errors / pages) > 5% over 5 minutes.
 - `HighP95Latency`: fires when p95 latency > 2s over 5 minutes.
 - `WorkerDown`: detects a worker that stops reporting `crawler_pages_crawled_total` for 3 minutes.

These alerts help evaluate fault tolerance and performance regressions.

Example Prometheus queries
---------------------------
 - Requests per second (per worker):
	 `sum(rate(crawler_pages_crawled_total[1m])) by (worker)`
 - Error rate (percent):
	 `100 * (sum(rate(crawler_errors_total[5m])) / sum(rate(crawler_pages_crawled_total[5m])))`
 - p95 latency (all workers):
	 `histogram_quantile(0.95, sum(rate(processing_time_seconds_bucket[5m])) by (le))`
 - p99 latency per worker:
	 `histogram_quantile(0.99, sum(rate(processing_time_seconds_bucket[5m])) by (le, worker))`

System design decisions
-----------------------
 - Custom aiohttp + asyncio crawler (not Scrapy): to expose concurrency primitives and allow explicit multi-process + async experiments.
 - Redis for task distribution: simple, battle-tested, low-latency queue and set data structures for deduplication and persistence.
 - MongoDB for flexible document storage of crawled pages and metadata.
 - Docker Compose for reproducible, local distributed testing (scaling workers via `--scale worker=N`).
 - Observability-first: Prometheus metrics and Grafana dashboards were added to measure throughput, latency, errors and worker health.
 - Resilience layer: graceful shutdown, retry with exponential backoff + jitter, dead-letter queue, queue overflow protection, and per-worker labeling for precise attribution.

CI / Developer workflow
-----------------------
A GitHub Actions CI workflow is provided at `.github/workflows/ci.yml` to:
 - install dependencies
 - run linters (flake8)
 - run tests (pytest)
 - validate build (compile check)

Running experiments and generating graphs
----------------------------------------
1. Run experiments (example):

```bash
python tests/run_experiments.py --counts 1 3 5 --tasks 500
```

2. Export Prometheus metrics for each run (the runner does this automatically).

3. Generate graphs from results:

```bash
python tests/performance_graphs.py --summary results/summary.csv
```

Performance Benchmark Summary
-----------------------------
Summary of representative run (example data):

 - Workers: 1, 3, 5
 - Tasks: 500 per run
 - Results (example):
	 - 1 worker: duration 120.0s, throughput 4.17 pages/s
	 - 3 workers: duration 45.0s, throughput 11.11 pages/s
	 - 5 workers: duration 30.0s, throughput 16.67 pages/s

Observed behavior:
 - Speedup from 1→3→5 shows near-linear scaling up to 5 workers for this workload.
 - Efficiency decreases slightly at higher worker counts due to scheduling, Redis coordination and network overhead (see Speedup and Efficiency plots in `results/plots`).
 - p95 and p99 latency plots reveal occasional tail latency spikes; investigate slow endpoints or network issues if spikes correlate with specific workers.

Formulas used:
 - Speedup = T1 / Tp (T1 = time with 1 worker, Tp = time with P workers)
 - Efficiency = Speedup / P
 - Amdahl's law (for discussion): Speedup ≤ 1 / (S + (1 − S) / P)

Interpretation guidance
----------------------
 - If Speedup ≈ P: near-linear scaling (excellent).
 - If Efficiency ≈ 1: workers are fully utilized; values < 1 indicate overhead or contention.

Notes and next steps
--------------------
 - For a final submission, replace the seed list with a real 1M+ URL dataset (CommonCrawl, Wikipedia sitemaps, Kaggle lists) and run distributed experiments on a larger host or cloud cluster.
 - Optionally add Bloom-filter deduplication to reduce memory pressure on Redis.
 - Consider production-grade orchestration (Kubernetes) and secure production observability (Alertmanager, Grafana provisioning files).

Contact / Maintainer
--------------------
Repository maintained for a Parallel & Distributed Computing project. For questions or further automation (k8s manifests, runbooks, or thesis-ready report), request the next step.

