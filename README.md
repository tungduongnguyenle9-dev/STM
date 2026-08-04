# Agent Platform

Asynchronous AI-agent platform with bounded short-term memory, replaceable LLM
providers, application-managed tools, and a production OpenAI Responses adapter.

## Components

```text
AgentRunner
├── LLMService ── LLMProvider ── OpenAI Responses API
├── ToolRuntime ── ToolRegistry ── real ToolHandlers
└── MemoryManager ── MemoryRepository ── Redis
```

- `agent_stm` owns bounded reasoning context and Redis persistence.
- `agent_llm` owns provider-neutral model contracts and provider lifecycle.
- `agent_tools` owns tool registration, validation, timeouts, and execution.
- `agent_orchestration` owns the LLM/tool reasoning loop and STM projections.
- `agent_platform` is the only global composition root.

OpenAI is the first production LLM adapter, not a core dependency. A future
provider implements `LLMProvider`, owns a typed `BaseLLMBackendConfig`, returns
`LLMBackendRuntime`, and registers its creator with `LLMFactory`.

## Install

```bash
python -m venv .venv
.venv/bin/python -m pip install -e '.[dev]'
cp .env.example .env
```

Fill `.env` with Redis database credentials and `OPENAI_API_KEY`. API keys are
loaded only by infrastructure configuration and are excluded from dataclass
representations.

## Run the local web interface

The browser UI is a delivery adapter around the same production composition
root. It keeps OpenAI credentials server-side, restores the bounded conversation
from Redis STM, shows tool activity, and requires no frontend build step.

```bash
.venv/bin/python scripts/run_web.py
```

Open `http://127.0.0.1:8000`. The runner loads `.env` automatically and binds to
loopback by default. `WEB_HOST` and `WEB_PORT` can override the local address.

The local HTTP surface is intentionally small:

- `POST /api/chat` runs one complete LLM/tool/STM turn.
- `GET /api/sessions/{session_id}` restores retained messages.
- `DELETE /api/sessions/{session_id}` removes a conversation.
- `GET /api/health` reports credential-safe STM readiness.

## Run a real agent turn

```bash
set -a
source .env
set +a
.venv/bin/python main.py \
  "What time is it now in Ho Chi Minh City?" \
  --session-id demo-session
```

The platform includes three real, read-only local tools:

- `get_current_time` returns the current time for a validated IANA timezone.
- `calculate` safely evaluates bounded arithmetic without dynamic code execution.
- `convert_units` converts compatible length, mass, and temperature units.

OpenAI receives their strict JSON schemas, emits one or more function calls, and
receives the local results before producing the final response. Independent tool
calls emitted in the same model response are executed concurrently as one tool
execution group.

OpenAI model selection is configuration:

```text
OPENAI_MODEL=gpt-5.5
OPENAI_REASONING_EFFORT=medium
OPENAI_STORE_RESPONSES=false
```

When response storage is disabled, the OpenAI adapter retains the required
response items only inside the active reasoning turn. Raw provider responses and
raw tool outputs are not persisted in STM.

## Use STM independently

`agent_stm` remains independently reusable. Consumers build an `STMFactory`,
explicitly register a backend, and interact through `MemoryManager`; no caller
creates Redis clients or accesses repositories directly.

## Quality gates

```bash
.venv/bin/ruff check src scripts tests main.py
.venv/bin/mypy \
  src/agent_stm src/agent_llm src/agent_tools \
  src/agent_orchestration src/agent_platform src/agent_web
.venv/bin/python -m unittest discover -s tests -v
```

Redis integration tests require `RUN_REDIS_INTEGRATION_TESTS=true` and
`APP_ENV=test`. Real OpenAI integration tests require
`RUN_OPENAI_INTEGRATION_TESTS=true` and `OPENAI_API_KEY`; both suites are opt-in.

See the [complete project report](docs/project_report.html),
[STM detailed design](docs/short_term_memory_design.md), and
[STM class diagrams](docs/stm_class_diagram.html).
