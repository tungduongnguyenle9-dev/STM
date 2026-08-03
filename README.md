# Agent STM

Framework-neutral, asynchronous short-term memory for AI-agent sessions.
The domain, application API, and core factory are independent from Redis.
Persistence backends are enabled explicitly through a registry owned by the
host composition root.

## Runtime architecture

```text
EnvironmentRedisSTMBackendConfigLoader
          │
          ▼
RedisSTMBackendConfig
          │
          ▼
register_redis_backend(STMFactory)
          │
          ▼
 await factory.create(config)
     │          │
     ▼          ▼
MemoryManager  STMHealthCheck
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

`APP_ENV` isolates key namespaces and enables environment safety rules. Redis
TLS is mandatory when `APP_ENV` is `staging` or `production`.

## Use

```python
import asyncio

from agent_stm import STMFactory
from agent_stm.infrastructure.redis import (
    EnvironmentRedisSTMBackendConfigLoader,
    register_redis_backend,
)


async def run() -> None:
    config = EnvironmentRedisSTMBackendConfigLoader().load()
    factory = STMFactory()
    register_redis_backend(factory)

    async with await factory.create(config) as stm:
        health = await stm.health_check.check()
        if not health.healthy:
            raise RuntimeError("STM persistence is not ready")

        memory = await stm.memory_manager.initialize("session-123")
        print(memory.schema_version, memory.revision)


asyncio.run(run())
```

`RedisSTMBackendConfig` belongs to the Redis plugin, not to the factory core.
The environment loader is only a standalone adapter. In a complete Agent
system, the Agent Platform can load global environment/secrets, construct the
selected backend config, register enabled backends, and call
`await factory.create(config)`.

A future backend implements `MemoryRepository`, defines its own subclass of
`BaseSTMBackendConfig`, returns `STMBackendRuntime` from its creator, and
registers that pair with `STMFactory`. No change to `STMFactory`,
`MemoryManager`, or domain code is required.

STM owns repository operation events and the observer protocol. A host Agent
Platform may inject an observer backed by its global OpenTelemetry/APM exporter
and configuration.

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

Redis integration tests are deliberately opt-in. They run only when
`RUN_REDIS_INTEGRATION_TESTS=true` and `APP_ENV=test`; use a dedicated test
database. Every test also uses a unique disposable key namespace.

The GitLab pipeline runs linting, strict typing, unit tests, and the repository
contract against an isolated Redis service.

See [the architecture specification](docs/stm_architecture.md) for dependency
rules, persistence semantics, strict schema validation, retries, health, observability,
and backend replacement. See [the class diagrams](docs/stm_class_diagram.md)
for a visual overview of the main runtime relationships.
