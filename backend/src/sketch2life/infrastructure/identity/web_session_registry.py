"""Fail-open Redis registry for web session claims."""

import hashlib
import logging
import re
from datetime import UTC, datetime

from pydantic import SecretStr
from redis import Redis
from redis.exceptions import RedisError

_LOGGER = logging.getLogger(__name__)
_SESSION_ID = re.compile(r"[A-Za-z0-9_-]{16,64}\Z")
_CLAIM = """
redis.call('HSET', KEYS[1], 'sid', ARGV[1], 'claimed_at', ARGV[2])
redis.call('EXPIRE', KEYS[1], 46800)
return 1
"""
_CHECK = """
local sid = redis.call('HGET', KEYS[1], 'sid')
if sid and sid ~= ARGV[1] then return redis.call('HGET', KEYS[1], 'claimed_at') end
return false
"""


def valid_session_id(value: str | None) -> bool:
    return isinstance(value, str) and _SESSION_ID.fullmatch(value) is not None


def _key(subject: str) -> str:
    return "s2l:websess:" + hashlib.sha256(subject.encode("utf-8")).hexdigest()


def claim(url: SecretStr | None, subject: str, session_id: str) -> bool:
    if not url:
        _LOGGER.warning("Web session registry unavailable")
        return False
    try:
        with Redis.from_url(
            url.get_secret_value(), socket_connect_timeout=1, socket_timeout=1
        ) as client:
            client.eval(_CLAIM, 1, _key(subject), session_id, datetime.now(UTC).isoformat())
        return True
    except RedisError:
        _LOGGER.warning("Web session registry unavailable")
        return False


def check(url: SecretStr | None, subject: str, session_id: str) -> str | None:
    if not url:
        _LOGGER.warning("Web session registry unavailable")
        return None
    try:
        with Redis.from_url(
            url.get_secret_value(), socket_connect_timeout=1, socket_timeout=1
        ) as client:
            result = client.eval(_CHECK, 1, _key(subject), session_id)
        return result.decode("utf-8") if isinstance(result, bytes) else None
    except RedisError:
        _LOGGER.warning("Web session registry unavailable")
        return None
