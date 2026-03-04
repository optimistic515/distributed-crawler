import redis
import time
import argparse
from config.settings import REDIS_HOST, REDIS_PORT

def generate(redis_host=REDIS_HOST, redis_port=REDIS_PORT, count=1000):
    r = redis.Redis(host=redis_host, port=redis_port, db=0)
    for i in range(count):
        url = f'https://httpbin.org/delay/{(i%5)+1}'
        r.lpush('url_queue', '{"url": "%s"}' % url)
        if i % 100 == 0:
            print('pushed', i)
            time.sleep(0.01)
    print('done')

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--count', type=int, default=1000)
    args = parser.parse_args()
    generate(count=args.count)
