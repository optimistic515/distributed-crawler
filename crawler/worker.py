import asyncio
import json
import os
import time
import socket
import signal
import random
from multiprocessing import Process
from concurrent.futures import ThreadPoolExecutor

import sys
import os as _os
# ensure project root is on sys.path when script is executed as a file
sys.path.insert(0, _os.path.abspath(_os.path.join(_os.path.dirname(__file__), '..')))

from aiohttp import ClientSession

from redis_queue.redis_queue import pop_url_blocking, mark_visited, push_dead_letter
import crawler.async_crawler as ac
from database.mongo_client import save_page, save_failed
from monitoring.metrics import start_metrics_server, PAGES_CRAWLED, FAILED_PAGES, ERRORS
from config.settings import (
    WORKER_PROCESSES,
    CONCURRENCY,
    METRICS_PORT,
    MAX_RETRIES,
    BACKOFF_BASE,
    BACKOFF_MAX,
    REQUEST_TIMEOUT,
)


async def handle_url(session, url, semaphore, worker_id: str):
    async with semaphore:
        attempts = 0
        while attempts <= MAX_RETRIES:
            try:
                # pass worker_id and REQUEST_TIMEOUT to crawler
                record = await ac.crawl_url(session, url, timeout=REQUEST_TIMEOUT, worker_id=str(worker_id))
                record['timestamp'] = int(time.time())
                save_page(record)
                try:
                    PAGES_CRAWLED.labels(worker=str(worker_id)).inc()
                except Exception:
                    PAGES_CRAWLED.inc()
                return
            except Exception as e:
                attempts += 1
                try:
                    ERRORS.labels(worker=str(worker_id), error_type='process_exception').inc()
                except Exception:
                    pass
                if attempts > MAX_RETRIES:
                    # move to dead-letter and record failure
                    try:
                        push_dead_letter(url)
                    except Exception:
                        pass
                    save_failed(url, "max_retries")
                    try:
                        FAILED_PAGES.labels(worker=str(worker_id)).inc()
                    except Exception:
                        FAILED_PAGES.inc()
                    return
                # exponential backoff with jitter
                backoff = min(BACKOFF_MAX, BACKOFF_BASE * (2 ** (attempts - 1)))
                jitter = backoff * 0.1 * (random.random())
                sleep_time = backoff + jitter
                await asyncio.sleep(sleep_time)


async def run_loop(worker_id: str):
    semaphore = asyncio.Semaphore(CONCURRENCY)
    loop = asyncio.get_event_loop()
    stop_event = asyncio.Event()

    def _set_stop():
        try:
            stop_event.set()
        except Exception:
            pass

    # register signal handlers to allow graceful shutdown
    try:
        loop.add_signal_handler(signal.SIGTERM, _set_stop)
        loop.add_signal_handler(signal.SIGINT, _set_stop)
    except Exception:
        # add_signal_handler may not be available on Windows
        signal.signal(signal.SIGTERM, lambda *_: _set_stop())
        signal.signal(signal.SIGINT, lambda *_: _set_stop())

    async with ClientSession() as session:
        while not stop_event.is_set():
            # pop URL via blocking redis call executed in threadpool to avoid blocking event loop
            url = await loop.run_in_executor(None, pop_url_blocking, 1)
            if not url:
                await asyncio.sleep(0.1)
                continue
            # mark visited atomically (sadd returns 1 if new)
            added = await loop.run_in_executor(None, mark_visited, url)
            if not added:
                continue
            await handle_url(session, url, semaphore, worker_id=worker_id)

        # shutdown: allow in-flight operations to finish briefly
        await asyncio.sleep(0.5)


def start_process(worker_id: str):
    asyncio.run(run_loop(worker_id))


def main():
    # start metrics server once per container (parent process)
    try:
        start_metrics_server(port=METRICS_PORT)
    except Exception:
        pass

    procs = []
    n = int(os.environ.get('WORKER_PROCESSES', WORKER_PROCESSES))
    base_id = os.environ.get('WORKER_NAME') or socket.gethostname()
    # start child processes
    for i in range(n):
        worker_id = f"{base_id}-{i}"
        p = Process(target=start_process, args=(worker_id,))
        p.start()
        procs.append(p)

    # handle termination signals in parent to shutdown children gracefully
    def _terminate_children(signum, frame):
        for child in procs:
            try:
                child.terminate()
            except Exception:
                pass
        # give children time to exit
        for child in procs:
            try:
                child.join(timeout=5)
            except Exception:
                pass
        raise SystemExit()

    try:
        signal.signal(signal.SIGTERM, _terminate_children)
        signal.signal(signal.SIGINT, _terminate_children)
    except Exception:
        pass

    # wait for children (normal join)
    for p in procs:
        p.join()


if __name__ == '__main__':
    main()
