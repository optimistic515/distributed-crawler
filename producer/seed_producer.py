import json
import os
import time
from redis_queue.redis_queue import push_url

SEEDS_FILE = os.path.join(os.path.dirname(__file__), "seeds.txt")

def load_seeds(path):
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            url = line.strip()
            if url:
                yield url

def main():
    count = 0
    for url in load_seeds(SEEDS_FILE):
        push_url(url)
        count += 1
        if count % 100 == 0:
            print(f"Seeded {count} URLs")
            time.sleep(0.01)
    print(f"Finished seeding {count} URLs")

if __name__ == "__main__":
    main()
