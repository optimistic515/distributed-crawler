import json
import redis
import config.settings as settings

_r = redis.Redis(host=settings.REDIS_HOST, port=settings.REDIS_PORT, db=0, decode_responses=True)

QUEUE_NAME = "url_queue"
VISITED_SET = "visited_urls"
DEAD_LETTER = "dead_letter"

def push_url(url):
    """Push URL into queue with overflow protection. Returns True if queued, False if moved to dead-letter."""
    try:
        qlen = _r.llen(QUEUE_NAME)
    except Exception:
        qlen = 0
    payload = json.dumps({"url": url})
    # use dynamic settings.MAX_QUEUE_LEN so tests can monkeypatch settings
    if qlen >= getattr(settings, "MAX_QUEUE_LEN", 0):
        # push to dead letter queue to avoid unbounded growth
        _r.lpush(DEAD_LETTER, payload)
        return False
    _r.lpush(QUEUE_NAME, payload)
    return True

def push_dead_letter(url):
    payload = json.dumps({"url": url})
    _r.lpush(DEAD_LETTER, payload)
    return True

def pop_url_blocking(timeout=0):
    # brpop returns (queue_name, data)
    item = _r.brpop(QUEUE_NAME, timeout=timeout)
    if not item:
        return None
    try:
        data = json.loads(item[1])
        return data.get("url")
    except Exception:
        return None

def mark_visited(url):
    # returns 1 if added, 0 if already present
    return _r.sadd(VISITED_SET, url)

def is_visited(url):
    return _r.sismember(VISITED_SET, url)
