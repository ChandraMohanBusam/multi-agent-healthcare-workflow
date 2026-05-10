"""
Tools for the Notifier Agent.
Responsibilities: send workflow completion notifications and write audit log.
Notification channel is config-driven (log, smtp).
Scoped exclusively to the notifier agent.
"""

import json
import smtplib
from datetime import datetime, timezone
from email.mime.text import MIMEText
from pathlib import Path

from langchain_core.tools import tool

from shared.logger import get_logger

logger = get_logger("notifier_tools")

_config = None


def _load_config() -> dict:
    global _config
    if _config is None:
        config_path = Path(__file__).parent.parent / "agent_config.json"
        with open(config_path, "r") as f:
            _config = json.load(f)
    return _config


@tool
def send_notification(
    patient_id: str,
    patient_name: str,
    request_type: str,
    priority: str,
    eligibility_status: str,
    workflow_status: str,
    human_review_decision: str,
    correlation_id: str,
) -> dict:
    """
    Send a workflow completion notification.
    Channel is controlled by agent_config.json notifications.channel:
      - "log"  : writes to structured log only (default, no external deps)
      - "smtp" : sends an email via configured SMTP server

    Returns:
        dict with keys: success (bool), channel (str), message (str)
    """
    config = _load_config().get("notifications", {})
    channel = config.get("channel", "log")

    summary = {
        "patient_id": patient_id,
        "patient_name": patient_name,
        "request_type": request_type,
        "priority": priority,
        "eligibility_status": eligibility_status,
        "workflow_status": workflow_status,
        "human_review_decision": human_review_decision,
        "correlation_id": correlation_id,
        "completed_at": datetime.now(timezone.utc).isoformat(),
    }

    logger.info("send_notification_start", correlation_id=correlation_id,
                channel=channel, patient_id=patient_id)

    if channel == "smtp":
        return _send_smtp(summary, config, correlation_id)

    # Default: log channel
    logger.info("workflow_notification_sent", correlation_id=correlation_id,
                **summary)
    return {
        "success": True,
        "channel": "log",
        "message": "Notification written to structured log",
    }


def _send_smtp(summary: dict, config: dict, correlation_id: str) -> dict:
    try:
        body = "\n".join([f"{k}: {v}" for k, v in summary.items()])
        msg = MIMEText(body)
        msg["Subject"] = (
            f"[Healthcare Workflow] {summary['request_type']} | "
            f"Patient {summary['patient_id']} | Priority: {summary['priority']}"
        )
        msg["From"] = config.get("from_address", "no-reply@example.com")
        msg["To"] = config.get("admin_email", "admin@example.com")

        with smtplib.SMTP(config["smtp_host"], config.get("smtp_port", 587)) as server:
            server.starttls()
            server.login(config["smtp_user"], config["smtp_password"])
            server.send_message(msg)

        logger.info("smtp_notification_sent", correlation_id=correlation_id,
                    patient_id=summary["patient_id"])
        return {"success": True, "channel": "smtp", "message": "Email notification sent"}

    except Exception as exc:
        logger.error("smtp_notification_failed", correlation_id=correlation_id,
                     error=str(exc))
        return {"success": False, "channel": "smtp", "message": str(exc)}


@tool
def log_audit(
    patient_id: str,
    correlation_id: str,
    workflow_status: str,
    priority: str,
    eligibility_status: str,
    human_review_decision: str,
    session_id: str,
) -> dict:
    """
    Write a structured audit log entry for the completed workflow.
    This provides a permanent record of every workflow execution.

    Returns:
        dict with keys: logged (bool), timestamp (str)
    """
    timestamp = datetime.now(timezone.utc).isoformat()

    logger.info(
        "workflow_audit_log",
        correlation_id=correlation_id,
        patient_id=patient_id,
        session_id=session_id,
        workflow_status=workflow_status,
        priority=priority,
        eligibility_status=eligibility_status,
        human_review_decision=human_review_decision,
        audit_timestamp=timestamp,
    )

    return {"logged": True, "timestamp": timestamp}


NOTIFIER_TOOLS = [send_notification, log_audit]
