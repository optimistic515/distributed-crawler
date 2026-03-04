import fakeredis
import importlib

from redis_queue import redis_queue as rq
import config.settings as settings


def test_push_pop(monkeypatch):
    fake = fakeredis.FakeRedis()
    monkeypatch.setattr(rq, "_r", fake)
    # ensure empty
    fake.flushall()
    assert rq.push_url("http://example.com/") is True
    url = rq.pop_url_blocking(timeout=1)
    assert url == "http://example.com/"


def test_overflow_dead_letter(monkeypatch):
    fake = fakeredis.FakeRedis()
    monkeypatch.setattr(rq, "_r", fake)
    # set small queue limit
    monkeypatch.setattr(settings, "MAX_QUEUE_LEN", 1)
    fake.flushall()
    assert rq.push_url("u1") is True
    # next push should go to dead_letter
    assert rq.push_url("u2") is False
    assert fake.llen(rq.QUEUE_NAME) == 1
    assert fake.llen(rq.DEAD_LETTER) == 1
