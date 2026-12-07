"""Shared, atomic email admission limits; Redis keys contain only hashed identifiers."""
import hashlib

from fastapi import HTTPException
from redis import Redis
from redis.exceptions import RedisError

from sketch2life.infrastructure.config.settings import get_settings

_ADMIT = """
local cooldown = redis.call('TTL', KEYS[1])
if cooldown > 0 then return cooldown end
if tonumber(redis.call('GET', KEYS[2]) or '0') >= 5 then return math.max(1, redis.call('TTL', KEYS[2])) end
redis.call('SET', KEYS[1], '1', 'EX', 60)
local count = redis.call('INCR', KEYS[2])
if count == 1 then redis.call('EXPIRE', KEYS[2], 3600) end
return 0
"""
_IP = """
local count = tonumber(redis.call('GET', KEYS[1]) or '0')
if count >= 20 then return math.max(1, redis.call('TTL', KEYS[1])) end
if redis.call('INCR', KEYS[1]) == 1 then redis.call('EXPIRE', KEYS[1], 3600) end
return 0
"""

def _key(kind: str, value: str) -> str:
    return 's2l:email:' + kind + ':' + hashlib.sha256(value.strip().casefold().encode()).hexdigest()

def _reject(seconds: int) -> None:
    raise HTTPException(429, detail={'code': 'RATE_LIMITED', 'message': f'Vui lòng chờ {seconds} giây trước khi gửi lại.', 'retry_after_seconds': seconds}, headers={'Retry-After': str(seconds)})

def admit_email(recipient: str, address: str | None = None) -> None:
    url = get_settings().redis_url
    if not url:
        raise HTTPException(503, detail={'code': 'EMAIL_DELIVERY_UNAVAILABLE', 'message': 'Chưa thể gửi email lúc này. Vui lòng thử lại sau.'})
    try:
        with Redis.from_url(url.get_secret_value(), socket_connect_timeout=1, socket_timeout=1) as client:
            if address is not None:
                wait = int(client.eval(_IP, 1, _key('ip', address)))
                if wait: _reject(wait)
            wait = int(client.eval(_ADMIT, 2, _key('cooldown', recipient), _key('hour', recipient)))
            if wait: _reject(wait)
    except RedisError as exc:
        raise HTTPException(503, detail={'code': 'EMAIL_DELIVERY_UNAVAILABLE', 'message': 'Chưa thể gửi email lúc này. Vui lòng thử lại sau.'}) from exc
