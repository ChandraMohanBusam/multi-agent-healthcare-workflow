"""
Redis session memory for the multi-agent healthcare workflow.
Stores workflow state snapshots keyed by session_id.
Falls back gracefully to in-memory dict when Redis is unavailable
or when agent_config.json memory.redis_enabled = false.
"""

import json
from typing import Optional
from pathlib import Path

from shared.logger import get_logger

logger = get_logger("session_memory")

_config = None
_redis_client = None
_in_memory_store: dict = {}


def _load_config() -> dict:
    global _config
    if _config is None:
        config_path = Path(__file__).parent.parent / "agent_config.json"
        with open(config_path, "r") as f:
            _config = json.load(f)
    return _config


def _get_redis():
    global _redis_client
    if _redis_client is not None:
        return _redis_client
    try:
        import redis
        config = _load_config().get("memory", {})
        _redis_client = redis.Redis(
            host=config.get("redis_host", "localhost"),
            port=config.get("redis_port", 6379),
            db=config.get("redis_db", 0),
            decode_responses=True,
            socket_connect_timeout=5,
        )
        _redis_client.ping()
        logger.info("redis_connected", correlation_id="system",
                    host=config.get("redis_host", "localhost"))
        return _redis_client
    except Exception as exc:
        logger.warning("redis_unavailable", correlation_id="system",
                       error=str(exc),
                       fallback="in_memory_store")
        _redis_client = None
        return None


def _is_redis_enabled() -> bool:
    config = _load_config()
    return config.get("memory", {}).get("redis_enabled", False)


def save_session(session_id: str, state: dict, correlation_id: str, ttl: int = 3600):
    """
    Save workflow state snapshot to Redis or in-memory fallback.
    ttl: time-to-live in seconds (default 1 hour).
    """
    payload = json.dumps(state, default=str)

    if _is_redis_enabled():
        client = _get_redis()
        if client:
            try:
                client.setex(f"session:{session_id}", ttl, payload)
                logger.info("session_saved_redis", correlation_id=correlation_id,
                            session_id=session_id, ttl=ttl)
                return
            except Exception as exc:
                logger.warning("session_redis_write_failed",
                               correlation_id=correlation_id,
                               error=str(exc), fallback="in_memory_store")

    _in_memory_store[session_id] = payload
    logger.info("session_saved_memory", correlation_id=correlation_id,
                session_id=session_id)


def load_session(session_id: str, correlation_id: str) -> Optional[dict]:
    """
    Load workflow state snapshot from Redis or in-memory fallback.
    Returns None if session not found.
    """
    if _is_redis_enabled():
        client = _get_redis()
        if client:
            try:
                payload = client.get(f"session:{session_id}")
                if payload:
                    logger.info("session_loaded_redis",
                                correlation_id=correlation_id,
                                session_id=session_id)
                    return json.loads(payload)
            except Exception as exc:
                logger.warning("session_redis_read_failed",
                               correlation_id=correlation_id,
                               error=str(exc), fallback="in_memory_store")

    payload = _in_memory_store.get(session_id)
    if payload:
        logger.info("session_loaded_memory", correlation_id=correlation_id,
                    session_id=session_id)
        return json.loads(payload)

    logger.info("session_not_found", correlation_id=correlation_id,
                session_id=session_id)
    return None


def delete_session(session_id: str, correlation_id: str):
    """Remove session from Redis and in-memory store."""
    if _is_redis_enabled():
        client = _get_redis()
        if client:
            try:
                client.delete(f"session:{session_id}")
            except Exception:
                pass
    _in_memory_store.pop(session_id, None)
    logger.info("session_deleted", correlation_id=correlation_id,
                session_id=session_id)
