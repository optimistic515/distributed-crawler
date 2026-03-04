import time
import asyncio
import statistics
from aiohttp import ClientSession

URLS = [
    'https://httpbin.org/delay/1',
    'https://httpbin.org/delay/2',
    'https://httpbin.org/html',
    'https://example.com/',
]

async def fetch(session, url):
    start = time.perf_counter()
    async with session.get(url, timeout=10) as r:
        await r.text()
    return time.perf_counter() - start

async def sequential(urls):
    times = []
    async with ClientSession() as session:
        for u in urls:
            t = await fetch(session, u)
            times.append(t)
    return times

async def parallel(urls, concurrency=10):
    times = []
    sem = asyncio.Semaphore(concurrency)
    async with ClientSession() as session:
        async def worker(u):
            async with sem:
                t = await fetch(session, u)
                times.append(t)

        tasks = [worker(u) for u in urls]
        await asyncio.gather(*tasks)
    return times

def run_sequential(n=10):
    urls = URLS * n
    t0 = time.perf_counter()
    times = asyncio.run(sequential(urls))
    t1 = time.perf_counter()
    print('Sequential: total', len(times), 'elapsed', t1 - t0, 'avg', statistics.mean(times))

def run_parallel(n=10, concurrency=20):
    urls = URLS * n
    t0 = time.perf_counter()
    times = asyncio.run(parallel(urls, concurrency=concurrency))
    t1 = time.perf_counter()
    print('Parallel: total', len(times), 'elapsed', t1 - t0, 'avg', statistics.mean(times))

if __name__ == '__main__':
    print('Running small benchmark...')
    run_sequential(5)
    run_parallel(5, concurrency=20)
