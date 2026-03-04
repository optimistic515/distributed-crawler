import os

REDIS_HOST = os.environ.get("REDIS_HOST", "localhost")
REDIS_PORT = int(os.environ.get("REDIS_PORT", 6379))

MONGO_HOST = os.environ.get("MONGO_HOST", "localhost")
MONGO_PORT = int(os.environ.get("MONGO_PORT", 27017))
MONGO_DB = os.environ.get("MONGO_DB", "crawler_db")

WORKER_PROCESSES = int(os.environ.get("WORKER_PROCESSES", 2))
CONCURRENCY = int(os.environ.get("CONCURRENCY", 10))

METRICS_PORT = int(os.environ.get("METRICS_PORT", 8000))

# Stability & resilience settings
MAX_QUEUE_LEN = int(os.environ.get("MAX_QUEUE_LEN", 100000))
MAX_RETRIES = int(os.environ.get("MAX_RETRIES", 5))
BACKOFF_BASE = float(os.environ.get("BACKOFF_BASE", 1.0))
BACKOFF_MAX = float(os.environ.get("BACKOFF_MAX", 30.0))
REQUEST_TIMEOUT = int(os.environ.get("REQUEST_TIMEOUT", 15))
