# Agent STM

Framework-neutral, asynchronous short-term memory for AI-agent sessions.
The domain and application API are independent from Redis; production wiring is
centralized in one composition root.

## Runtime architecture

```text
EnvironmentSettingsProvider
          │
          ▼
  ApplicationSettings
          │
          ▼
 build_application()
     │          │
     ▼          ▼
MemoryManager  HealthService
     │          │
     └── Redis adapter ── Redis
```

`MemoryManager` is the application-facing API. Consumers do not create Redis
clients or call repositories directly.

## Install

```bash
python -m venv .venv
.venv/bin/python -m pip install -e '.[dev]'
cp .env.example .env
```

Fill `.env` with the Redis database endpoint and database-user credentials.
Management API keys are not Redis database passwords.

## Use

```python
import asyncio

from agent_stm import EnvironmentSettingsProvider, build_application


async def run() -> None:
    settings = EnvironmentSettingsProvider().load()
    async with build_application(settings) as application:
        readiness = await application.readiness()
        if not readiness.ready:
            raise RuntimeError("STM persistence is not ready")

        memory = await application.memory_manager.initialize("session-123")
        print(memory.schema_version, memory.revision)


asyncio.run(run())
```

The provider reads the process environment. For local shell execution:

```bash
set -a
source .env
set +a
.venv/bin/python scripts/check_redis_cloud.py
```

## Quality gates

```bash
.venv/bin/ruff check src scripts tests
.venv/bin/mypy src/agent_stm
.venv/bin/python -m unittest discover -s tests -v
```

Redis integration tests run when `STM_REDIS_URL`, or
`REDIS_HOST`/`REDIS_PORT`/`REDIS_PASSWORD`, is available. Every test uses a
unique disposable key namespace.

See [the architecture specification](docs/stm_architecture.md) for dependency
rules, persistence semantics, schema migration, retries, health, observability,
and backend replacement.
