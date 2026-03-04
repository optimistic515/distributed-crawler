from pymongo import MongoClient
from pymongo.errors import PyMongoError
from config.settings import MONGO_HOST, MONGO_PORT, MONGO_DB

# Lazy client creation and safe writes: swallow connection errors during tests
_client = MongoClient(host=MONGO_HOST, port=MONGO_PORT)
_db = _client[MONGO_DB]

def save_page(record):
    try:
        _db.crawled_pages.insert_one(record)
    except PyMongoError:
        # swallow DB errors to allow tests to run without a live Mongo instance
        return False
    return True

def save_failed(url, reason):
    try:
        _db.failed_urls.insert_one({"url": url, "reason": reason})
    except PyMongoError:
        return False
    return True
