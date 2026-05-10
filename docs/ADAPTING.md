# Adapting to Real Infrastructure

This project ships in simulation mode so anyone can clone and run it immediately.
Every section below explains exactly what to change to move to real infrastructure.
All changes are in `agent_config.json` unless otherwise noted.

---

## Switch to Real MySQL

1. Update `agent_config.json`:

```json
"database": {
  "mode": "real",
  "host": "your-mysql-host",
  "port": 3306,
  "database": "healthcare_workflow",
  "user": "your_user",
  "password": "your_password",
  "pool_size": 5,
  "query_timeout": 30
}
```

2. Run the schema setup:

```bash
mysql -u your_user -p healthcare_workflow < scripts/init_db.sql
```

Or with Docker:

```bash
docker-compose up mysql
```

The `init_db.sql` creates the three tables and inserts sample data matching
the simulation mock records.

---

## Enable Redis Session Memory

1. Update `agent_config.json`:

```json
"memory": {
  "redis_enabled": true,
  "redis_host": "localhost",
  "redis_port": 6379,
  "redis_db": 0,
  "session_ttl_seconds": 3600
}
```

2. Start Redis:

```bash
docker-compose up redis
# or
redis-server
```

When Redis is unavailable the system falls back to in-memory session storage
automatically. No workflow interruption occurs.

---

## Disable Human-in-the-Loop

To run triage fully autonomously with no interrupt:

```json
"human_in_the_loop": {
  "enabled": false
}
```

To re-enable and control which agents pause:

```json
"human_in_the_loop": {
  "enabled": true,
  "interrupt_before": ["triage_agent"]
}
```

---

## Enable Email Notifications

1. Update `agent_config.json`:

```json
"notifications": {
  "channel": "smtp",
  "smtp_host": "smtp.your-provider.com",
  "smtp_port": 587,
  "smtp_user": "notifications@yourcompany.com",
  "smtp_password": "your_smtp_password",
  "from_address": "no-reply@yourcompany.com",
  "admin_email": "admin@yourcompany.com"
}
```

Default channel is `"log"` which writes to structured JSON log only.
No external dependencies required for log mode.

---

## Run with Docker (Full Stack)

```bash
# Copy and fill in your API key
cp .env.example .env
# Edit .env: OPENAI_API_KEY=your_key

docker-compose up --build
```

This starts MySQL, Redis, and the application together.
MySQL health check ensures the app waits for the database to be ready.

---

## Switch LLM Model

```json
"llm": {
  "model": "gpt-4o-mini",
  "temperature": 0,
  "max_tokens": 1000
}
```

Any OpenAI model string works. `gpt-4o` is recommended for production.
`gpt-4o-mini` reduces cost for development and testing.
