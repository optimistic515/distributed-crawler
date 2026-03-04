from prometheus_client import Counter, Histogram, start_http_server
from config.settings import METRICS_PORT

# Metrics with per-worker label `worker` for precise attribution
PAGES_CRAWLED = Counter('crawler_pages_crawled_total', 'Total pages successfully crawled', ['worker'])
FAILED_PAGES = Counter('crawler_pages_failed_total', 'Total pages failed', ['worker'])
# Error counter with error type label
ERRORS = Counter('crawler_errors_total', 'Crawler errors by type', ['worker', 'error_type'])
# Histogram for processing time per worker
PROCESSING_TIME = Histogram(
    'processing_time_seconds',
    'Processing time per page (seconds)',
    ['worker'],
    buckets=(0.01, 0.05, 0.1, 0.25, 0.5, 1, 2, 5, 10),
)


def start_metrics_server(port=METRICS_PORT):
    start_http_server(port)
