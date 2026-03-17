import redis
import os

redis_host = os.getenv("REDIS_HOST", "localhost")

redis_client = redis.Redis(
    host=redis_host,
    port=6379,
    db=0,
    decode_responses=True
)

def set_link(short_code, url):
    try:
        redis_client.setex(f"link:{short_code}", 3600, url)
    except Exception:
        pass

def get_link(short_code):
    try:
        return redis_client.get(f"link:{short_code}")
    except Exception:
        return None

def delete_link(short_code):
    try:
        redis_client.delete(f"link:{short_code}")
    except Exception:
        pass
