# multi-agent-healthcare-workflow

> Five specialized LangGraph agents coordinated by a supervisor to automate healthcare workflow processing. Each agent has its own LLM, tools, and responsibilities. No agent can access another agent's tools.

![LangGraph](https://img.shields.io/badge/LangGraph-1C3C3C?style=flat&logo=langchain&logoColor=white)
![LangChain](https://img.shields.io/badge/LangChain-1C3C3C?style=flat&logo=langchain&logoColor=white)
![Python](https://img.shields.io/badge/Python-3776AB?style=flat&logo=python&logoColor=white)
![OpenAI](https://img.shields.io/badge/OpenAI-412991?style=flat&logo=openai&logoColor=white)
![GPT-4o](https://img.shields.io/badge/GPT--4o-412991?style=flat&logo=openai&logoColor=white)
![MySQL](https://img.shields.io/badge/MySQL-4479A1?style=flat&logo=mysql&logoColor=white)
![Redis](https://img.shields.io/badge/Redis-DC382D?style=flat&logo=redis&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-2496ED?style=flat&logo=docker&logoColor=white)
![pytest](https://img.shields.io/badge/pytest-0A9EDC?style=flat&logo=pytest&logoColor=white)

---

## What This Project Demonstrates

A single LangGraph agent can become overloaded when a task requires many tools, multi-step reasoning, different responsibilities, and verification before the final response is returned. This project shows how to solve that problem using the LangGraph supervisor pattern with compiled subgraphs.

Each agent in this system is a real LangGraph `StateGraph`, not a Python function. Each has its own LLM reasoning loop, its own tools scoped only to its role, and its own internal nodes and edges. The supervisor coordinates them through a shared `AgentState` and conditional edges, never hardcoding the execution order.

**Key design decisions:**

- Five compiled LangGraph subgraphs, each a real agent with its own LLM call
- Supervisor uses conditional edges to route dynamically based on live state
- Human-in-the-loop interrupt at triage is config-driven via `agent_config.json`, not hardcoded
- Each agent only receives the tools relevant to its role (role-based tool scoping)
- Simulation mode lets anyone run the full workflow without MySQL or Redis setup
- Real MySQL mode uses connection pooling, retry, and query timeout for production use

---

## Architecture

```
Supervisor (LangGraph StateGraph)
    |
    ├── Intake Agent        validates request, extracts fields
    ├── Eligibility Agent   checks insurance coverage via MySQL
    ├── Triage Agent        assesses priority, INTERRUPT fires here (config-driven)
    ├── Health Check Node   verifies state consistency before notification
    └── Notifier Agent      sends notification, writes audit log
```

**Routing flow:**

```
START
  -> intake_agent
      -> eligibility_agent   (intake_status == valid)
      -> rollback            (intake_status == invalid)
  -> eligibility_agent
      -> triage_agent        (eligibility_status == eligible)
      -> notifier_agent      (eligibility_status == ineligible)
      -> rollback            (eligibility_status == error)
  -> triage_agent
      -> health_check        (always)
  -> health_check
      -> notifier_agent      (health check passes)
      -> rollback            (health check fails)
  -> notifier_agent
      -> END
  -> rollback
      -> END
```

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for full architecture details.

---

## Project Structure

```
multi-agent-healthcare-workflow/
├── agents/
│   ├── supervisor.py          # Main orchestrator, conditional edges, health check, rollback
│   ├── intake_agent.py        # Validates and extracts request fields
│   ├── eligibility_agent.py   # Checks insurance coverage
│   ├── triage_agent.py        # Assesses priority, human-in-loop interrupt
│   └── notifier_agent.py      # Sends notification, writes audit log
├── tools/
│   ├── intake_tools.py        # validate_request, extract_fields
│   ├── eligibility_tools.py   # check_eligibility, get_patient_record
│   ├── triage_tools.py        # assess_priority, get_queue_status, update_priority_in_queue
│   └── notifier_tools.py      # send_notification, log_audit
├── shared/
│   ├── state.py               # AgentState TypedDict (shared across all agents)
│   ├── logger.py              # Structured JSON logging with correlation ID
│   ├── retry.py               # Retry decorator with exponential backoff
│   ├── validators.py          # Input validators for all agents
│   ├── db.py                  # MySQL connection pool, simulation/real mode
│   └── mock_data.py           # Simulation data covering all workflow branches
├── memory/
│   └── session.py             # Redis session memory with in-memory fallback
├── docs/
│   ├── ARCHITECTURE.md        # Full architecture and design decisions
│   └── ADAPTING.md            # How to switch from simulation to real infrastructure
├── tests/
│   ├── conftest.py            # Shared fixtures
│   ├── test_intake.py
│   ├── test_eligibility.py
│   ├── test_triage.py
│   ├── test_notifier.py
│   └── test_supervisor.py
├── scripts/
│   └── init_db.sql            # MySQL schema and sample data
├── agent_config.json          # All runtime config (mode, HITL, Redis, LLM, SMTP)
├── main.py                    # Entry point, runs all 5 simulation scenarios
├── Dockerfile
├── docker-compose.yml
└── requirements.txt
```

---

## Quick Start (Simulation Mode)

No MySQL or Redis required. Runs end to end out of the box.

```bash
git clone https://github.com/ChandraMohanBusam/multi-agent-healthcare-workflow.git
cd multi-agent-healthcare-workflow

python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

pip install -r requirements.txt

# Add your OpenAI API key
export OPENAI_API_KEY=your_key_here

python main.py
```

The default `agent_config.json` runs in simulation mode with HITL enabled.

---

## Switching to Real Infrastructure

See [docs/ADAPTING.md](docs/ADAPTING.md) for full instructions.

Quick reference:

| What to change | Where |
|---|---|
| Real MySQL | `agent_config.json` database.mode = "real", fill in host/user/password |
| Enable Redis | `agent_config.json` memory.redis_enabled = true |
| Disable HITL | `agent_config.json` human_in_the_loop.enabled = false |
| Email notifications | `agent_config.json` notifications.channel = "smtp", fill in SMTP config |
| Docker (MySQL + Redis) | `docker-compose up` |

---

## Running Tests

```bash
pytest tests/ -v
```

Tests cover all validator logic, tool behavior across all scenarios, supervisor routing functions, health check, and rollback node. All tests run in simulation mode, no external dependencies required.

---

## Configuration Reference

All runtime behavior is controlled by `agent_config.json`. No code changes needed to switch modes.

```json
{
  "database": {
    "mode": "simulation"
  },
  "memory": {
    "redis_enabled": false
  },
  "human_in_the_loop": {
    "enabled": true,
    "interrupt_before": ["triage_agent"]
  },
  "notifications": {
    "channel": "log"
  }
}
```

---

## LinkedIn Post

Read the post that goes with this project: [I stopped building one big agent. Here is what I built instead.](https://linkedin.com/in/chandramohanbusam)

---

[![View Profile](https://img.shields.io/badge/View-Repository-1a2744?style=flat&logo=github)](https://github.com/ChandraMohanBusam)
