"""
Structured JSON logger for the multi-agent healthcare workflow.
Every agent uses this logger. All log entries include correlation_id
and agent_name for full traceability across the workflow.
"""

import json
import logging
import sys
from datetime import datetime, timezone


class StructuredLogger:
    """
    Emits structured JSON log entries to stdout.
    Each entry includes: timestamp, level, agent, correlation_id, event, and payload.
    """

    def __init__(self, agent_name: str):
        self.agent_name = agent_name
        self._logger = logging.getLogger(agent_name)
        if not self._logger.handlers:
            handler = logging.StreamHandler(sys.stdout)
            handler.setFormatter(logging.Formatter("%(message)s"))
            self._logger.addHandler(handler)
            self._logger.setLevel(logging.DEBUG)
            self._logger.propagate = False

    def _emit(self, level: str, event: str, correlation_id: str, **kwargs):
        entry = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": level,
            "agent": self.agent_name,
            "correlation_id": correlation_id,
            "event": event,
            **kwargs,
        }
        line = json.dumps(entry)
        if level == "ERROR":
            self._logger.error(line)
        elif level == "WARNING":
            self._logger.warning(line)
        else:
            self._logger.info(line)

    def info(self, event: str, correlation_id: str, **kwargs):
        self._emit("INFO", event, correlation_id, **kwargs)

    def warning(self, event: str, correlation_id: str, **kwargs):
        self._emit("WARNING", event, correlation_id, **kwargs)

    def error(self, event: str, correlation_id: str, **kwargs):
        self._emit("ERROR", event, correlation_id, **kwargs)

    def debug(self, event: str, correlation_id: str, **kwargs):
        self._emit("DEBUG", event, correlation_id, **kwargs)


def get_logger(agent_name: str) -> StructuredLogger:
    return StructuredLogger(agent_name)
