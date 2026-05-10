# Architecture: Multi-Agent Healthcare Workflow

## Overview

This system uses the LangGraph supervisor pattern to coordinate five specialized agents
that together automate a healthcare workflow request from intake to notification.

Each agent is a compiled LangGraph `StateGraph` with its own LLM, tools, and internal
reasoning loop. The supervisor is a separate `StateGraph` that invokes each subgraph
as a named node and routes between them using conditional edges based on shared state.

---

## Why Multi-Agent

A single agent handling intake validation, eligibility checking, triage priority
assessment, and notifications in one prompt becomes overloaded. Tool routing breaks
down, responsibilities blur, and one failed tool call can corrupt the whole workflow.

Splitting into specialized agents with clear roles and a supervisor coordinating them
gives each stage a clean responsibility and makes the workflow modular, testable,
and maintainable.

---

## Agent Responsibilities

| Agent | Responsibility | Tools |
|---|---|---|
| Supervisor | Routes between agents via conditional edges, health check, rollback | None |
| Intake Agent | Validates request, extracts clean fields from raw payload | validate_request, extract_fields |
| Eligibility Agent | Checks insurance coverage, retrieves plan details | check_eligibility, get_patient_record |
| Triage Agent | Assesses priority, flags human review, updates queue | assess_priority, get_queue_status, update_priority_in_queue |
| Notifier Agent | Sends notification, writes audit log | send_notification, log_audit |

---

## Shared State

All agents communicate through a single `AgentState` TypedDict defined in `shared/state.py`.

Each agent reads the fields it needs and writes its results back. The supervisor reads
`next` and `workflow_status` to make routing decisions. No agent can modify another
agent's fields directly.

Key state transitions:

```
workflow_status: started -> intake_complete -> eligibility_complete
              -> triage_complete OR awaiting_human_review
              -> completed OR failed OR rolled_back
```

---

## Conditional Edge Routing

The supervisor uses conditional edge functions, not hardcoded sequences, to decide
which agent runs next. Each function reads live state and returns the next node name.

```python
route_after_intake(state)       -> "eligibility_agent" or "rollback"
route_after_eligibility(state)  -> "triage_agent" or "notifier_agent" or "rollback"
route_after_triage(state)       -> "health_check" (always, then health_check routes)
route_after_health_check(state) -> "notifier_agent" or "rollback"
```

---

## Human-in-the-Loop

The triage agent compiles with `interrupt_before=["triage"]` when
`agent_config.json human_in_the_loop.enabled = true`.

This pauses the graph before triage executes and requires an external call to
`resume_triage(thread_id, decision)` to continue. The thread_id maps to the
MemorySaver checkpoint so state is fully preserved across the pause.

Set `enabled: false` to run triage fully autonomously with no interruption.

---

## Production Patterns

- **Structured JSON logging**: every agent emits JSON log entries with `correlation_id`,
  `agent`, `event`, and `timestamp`. Full traceability across all agent handoffs.
- **Retry with backoff**: `shared/retry.py` provides a decorator for all external calls.
- **Input validators**: every agent validates state before invoking the LLM. Fail-fast.
- **MySQL connection pool**: `pool_size`, `query_timeout`, retry on connection failure.
- **Redis session memory**: workflow state snapshot saved after every agent completes.
  Falls back to in-memory dict when Redis is unavailable.
- **Health check node**: verifies state consistency before notification. Routes to
  rollback automatically on failure.
- **Rollback node**: logs failure, saves final state snapshot, marks workflow rolled_back.
- **Role-based tool scoping**: each agent only receives its own tools. The intake agent
  cannot call notification tools. Enforced by construction, not policy.

---

## Configuration

All runtime behavior is controlled by `agent_config.json`. No code changes needed.

- `database.mode`: `"simulation"` or `"real"`
- `memory.redis_enabled`: `true` or `false`
- `human_in_the_loop.enabled`: `true` or `false`
- `notifications.channel`: `"log"` or `"smtp"`
- `llm.model`: any OpenAI model string
