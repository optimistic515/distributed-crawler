import asyncio
import time
from aiohttp import ClientSession, ClientTimeout
from bs4 import BeautifulSoup
from monitoring.metrics import PROCESSING_TIME, ERRORS


async def fetch_html(session: ClientSession, url: str, timeout=15, worker_id: str = 'unknown'):
    start = time.perf_counter()
    try:
        async with session.get(url, timeout=ClientTimeout(total=timeout)) as resp:
            text = await resp.text(errors='ignore')
            return resp.status, text, resp.headers.get('content-type', '')
    except Exception:
        try:
            ERRORS.labels(worker=str(worker_id), error_type='fetch_exception').inc()
        except Exception:
            pass
        raise
    finally:
        elapsed = time.perf_counter() - start
        try:
            PROCESSING_TIME.labels(worker=str(worker_id)).observe(elapsed)
        except Exception:
            pass

def parse(html: str):
    soup = BeautifulSoup(html, "lxml")
    title = soup.title.string.strip() if soup.title and soup.title.string else ""
    desc = ""
    tag = soup.find("meta", attrs={"name": "description"})
    if tag and tag.get("content"):
        desc = tag.get("content").strip()
    return {"title": title, "description": desc}

async def crawl_url(session: ClientSession, url: str, timeout=15, worker_id: str = 'unknown'):
    status, html, content_type = await fetch_html(session, url, timeout=timeout, worker_id=worker_id)
    parsed = parse(html)
    return {
        "url": url,
        "status_code": status,
        "html": html,
        "title": parsed.get("title"),
        "meta_description": parsed.get("description"),
    }
