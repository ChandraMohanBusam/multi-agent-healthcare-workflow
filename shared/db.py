"""
MySQL database connection pool for the healthcare workflow.
Supports two modes controlled by agent_config.json:
  - mode: "real"       -> connects to a real MySQL instance with pooling
  - mode: "simulation" -> returns mock data, no DB connection required

All query functions return the same response shape regardless of mode.
Flip agent_config.json database.mode to switch between them.
"""

import json
from typing import Optional
from pathlib import Path

from shared.logger import get_logger
from shared.mock_data import MOCK_PATIENTS, MOCK_ELIGIBILITY, MOCK_QUEUE

logger = get_logger("db")

_config = None
_pool = None


def _load_config() -> dict:
    global _config
    if _config is None:
        config_path = Path(__file__).parent.parent / "agent_config.json"
        with open(config_path, "r") as f:
            _config = json.load(f)
    return _config


def _get_pool():
    """Initialize MySQL connection pool (real mode only)."""
    global _pool
    if _pool is not None:
        return _pool
    try:
        import mysql.connector.pooling as pooling
        config = _load_config()["database"]
        _pool = pooling.MySQLConnectionPool(
            pool_name="healthcare_pool",
            pool_size=config.get("pool_size", 5),
            host=config["host"],
            port=config.get("port", 3306),
            database=config["database"],
            user=config["user"],
            password=config["password"],
            connection_timeout=config.get("query_timeout", 30),
        )
        logger.info("db_pool_initialized", correlation_id="system",
                    pool_size=config.get("pool_size", 5))
        return _pool
    except Exception as exc:
        logger.error("db_pool_init_failed", correlation_id="system", error=str(exc))
        raise


def is_simulation_mode() -> bool:
    config = _load_config()
    return config.get("database", {}).get("mode", "simulation") == "simulation"


def get_patient(patient_id: str, correlation_id: str) -> Optional[dict]:
    """
    Fetch patient record by patient_id.
    Returns dict or None if not found.
    """
    if is_simulation_mode():
        result = MOCK_PATIENTS.get(patient_id)
        logger.info("db_query_simulation", correlation_id=correlation_id,
                    query="get_patient", patient_id=patient_id,
                    found=result is not None)
        return result

    pool = _get_pool()
    conn = pool.get_connection()
    try:
        cursor = conn.cursor(dictionary=True)
        cursor.execute(
            "SELECT patient_id, name, dob, insurance_id, status "
            "FROM patients WHERE patient_id = %s",
            (patient_id,)
        )
        result = cursor.fetchone()
        logger.info("db_query_real", correlation_id=correlation_id,
                    query="get_patient", patient_id=patient_id,
                    found=result is not None)
        return result
    finally:
        cursor.close()
        conn.close()


def get_eligibility(patient_id: str, correlation_id: str) -> Optional[dict]:
    """
    Fetch eligibility record by patient_id.
    Returns dict or None if not found.
    """
    if is_simulation_mode():
        result = MOCK_ELIGIBILITY.get(patient_id)
        logger.info("db_query_simulation", correlation_id=correlation_id,
                    query="get_eligibility", patient_id=patient_id,
                    found=result is not None)
        return result

    pool = _get_pool()
    conn = pool.get_connection()
    try:
        cursor = conn.cursor(dictionary=True)
        cursor.execute(
            "SELECT patient_id, plan_type, coverage_start, coverage_end, "
            "copay, eligible FROM eligibility WHERE patient_id = %s",
            (patient_id,)
        )
        result = cursor.fetchone()
        logger.info("db_query_real", correlation_id=correlation_id,
                    query="get_eligibility", patient_id=patient_id,
                    found=result is not None)
        return result
    finally:
        cursor.close()
        conn.close()


def get_queue_entry(patient_id: str, correlation_id: str) -> Optional[dict]:
    """
    Fetch the most recent pending queue entry for a patient.
    Returns dict or None if not found.
    """
    if is_simulation_mode():
        result = MOCK_QUEUE.get(patient_id)
        logger.info("db_query_simulation", correlation_id=correlation_id,
                    query="get_queue_entry", patient_id=patient_id,
                    found=result is not None)
        return result

    pool = _get_pool()
    conn = pool.get_connection()
    try:
        cursor = conn.cursor(dictionary=True)
        cursor.execute(
            "SELECT queue_id, patient_id, request_type, priority, status, created_at "
            "FROM workflow_queue WHERE patient_id = %s AND status = 'pending' "
            "ORDER BY created_at DESC LIMIT 1",
            (patient_id,)
        )
        result = cursor.fetchone()
        logger.info("db_query_real", correlation_id=correlation_id,
                    query="get_queue_entry", patient_id=patient_id,
                    found=result is not None)
        return result
    finally:
        cursor.close()
        conn.close()


def update_queue_priority(
    patient_id: str,
    priority: str,
    correlation_id: str
) -> bool:
    """
    Update the priority on the most recent pending queue entry.
    Returns True on success, False on failure.
    """
    if is_simulation_mode():
        if patient_id in MOCK_QUEUE:
            MOCK_QUEUE[patient_id]["priority"] = priority
            logger.info("db_update_simulation", correlation_id=correlation_id,
                        query="update_queue_priority", patient_id=patient_id,
                        priority=priority)
            return True
        return False

    pool = _get_pool()
    conn = pool.get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(
            "UPDATE workflow_queue SET priority = %s "
            "WHERE patient_id = %s AND status = 'pending' "
            "ORDER BY created_at DESC LIMIT 1",
            (priority, patient_id)
        )
        conn.commit()
        updated = cursor.rowcount > 0
        logger.info("db_update_real", correlation_id=correlation_id,
                    query="update_queue_priority", patient_id=patient_id,
                    priority=priority, rows_affected=cursor.rowcount)
        return updated
    finally:
        cursor.close()
        conn.close()
