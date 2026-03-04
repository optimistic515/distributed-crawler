import asyncio
import pytest

import crawler.worker as worker
import crawler.async_crawler as ac
import config.settings as settings


@pytest.mark.asyncio
async def test_retry_backoff_eventual_success(monkeypatch):
    calls = {"count": 0}

    async def fake_crawl(session, url, timeout=15, worker_id='unknown'):
        calls["count"] += 1
        if calls["count"] < 3:
            raise Exception("fail")
        return {"url": url, "status_code": 200, "html": "<html/>", "title": "t", "meta_description": ""}

    monkeypatch.setattr(ac, "crawl_url", fake_crawl)

    saved = {}
    monkeypatch.setattr(worker, "save_page", lambda r: saved.update(r or {}))
    monkeypatch.setattr(worker, "push_dead_letter", lambda url: (_ for _ in ()).throw(AssertionError("should not push to dead letter")))

    monkeypatch.setattr(settings, "MAX_RETRIES", 5)

    sem = asyncio.Semaphore(1)
    await worker.handle_url(object(), "http://ok", sem, worker_id="test-1")
    assert "url" in saved


@pytest.mark.asyncio
async def test_retry_backoff_permanent(monkeypatch):
    async def always_fail(session, url, timeout=15, worker_id='unknown'):
        raise Exception("fail always")

    monkeypatch.setattr(ac, "crawl_url", always_fail)

    pushed = {"dead": False}

    def record_dead(u):
        pushed["dead"] = True

    monkeypatch.setattr(worker, "push_dead_letter", record_dead)
    monkeypatch.setattr(settings, "MAX_RETRIES", 2)

    sem = asyncio.Semaphore(1)
    await worker.handle_url(None, "http://fail", sem, worker_id="test-x")
    assert pushed["dead"] is True
