# Short-Term Memory Architecture

## 1. Overview

This document defines the final architecture of the Short-Term Memory (STM) component.

STM stores temporary, session-scoped context required by a future AI Agent integration. It is designed as a reusable standalone component and does not implement Agent orchestration, language-model interaction, or tool execution.

The component follows Clean Architecture, SOLID principles, the Repository Pattern, Dependency Injection, and the Aggregate Root pattern.

Redis is the persistence layer. Each session is stored as one complete `ShortTermMemory` JSON object.

### Scope

The component covers:

- The Short-Term Memory domain model.
- STM lifecycle orchestration.
- A repository abstraction.
- Redis persistence.
- A stable public API through `MemoryManager`.

### Out of scope

- AI Agent implementation.
- Long-Term Memory.
- Mem0.
- LangChain or LangGraph.
- Tool Runtime implementation.
- OpenAI or other LLM integration.
- Conversation summarization logic.
- Prompt construction.
- Raw tool input or output storage.

## 2. Design Goals

The architecture has the following goals:

- Provide a reusable STM component with no dependency on an Agent framework.
- Keep domain rules independent of Redis and infrastructure concerns.
- Expose one stable application boundary through `MemoryManager`.
- Ensure that only `MemoryManager` accesses `MemoryRepository`.
- Prevent future Agent, LLM, and Tool Runtime components from accessing Redis directly.
- Persist the complete STM aggregate as one JSON document.
- Keep each domain model in a separate module.
- Keep the current design small and avoid speculative abstractions.
- Support unit testing through dependency injection of `MemoryRepository`.
- Preserve clear extension points for future Agent integration without implementing those integrations now.
- Centralize STM construction and resource ownership in one component factory.
- Validate environment configuration before opening network connections.
- Provide readiness checks and backend-neutral observability hooks.
- Require persisted documents to use the current STM schema version.
- Apply bounded retries only where operation semantics are safe.

## 3. Folder Structure

```text
project-root/
├── pyproject.toml
├── README.md
├── docs/
│   ├── stm_architecture.md
│   ├── short_term_memory_design.md
│   └── stm_lifecycle_flow.md
│
├── src/
│   └── agent_stm/
│       ├── __init__.py
│       │
│       ├── domain/
│       │   ├── __init__.py
│       │   ├── base.py
│       │   ├── limits.py
│       │   ├── schema.py
│       │   ├── short_term_memory.py
│       │   ├── recent_message.py
│       │   ├── current_task.py
│       │   ├── task_state.py
│       │   ├── tool_state.py
│       │   ├── tool_execution_group.py
│       │   ├── constraint.py
│       │   ├── temporary_fact.py
│       │   ├── open_question.py
│       │   ├── decision_log.py
│       │   ├── conversation_summary.py
│       │   ├── enums.py
│       │   ├── types.py
│       │   └── exceptions.py
│       │
│       ├── application/
│       │   ├── __init__.py
│       │   ├── health.py
│       │   ├── memory_manager.py
│       │   └── interfaces/
│       │       ├── __init__.py
│       │       ├── memory_repository.py
│       │       └── observability.py
│       │
│       ├── configuration/
│       │   ├── environment.py
│       │   └── models.py
│       │
│       ├── bootstrap/
│       │   ├── container.py
│       │   └── factory.py
│       │
│       └── infrastructure/
│           ├── __init__.py
│           ├── observability/
│           │   └── logging_observer.py
│           ├── serialization/
│           │   └── json_memory_serializer.py
│           └── redis/
│               ├── health.py
│               └── redis_memory_repository.py
│
└── tests/
    ├── unit/
    │   ├── domain/
    │   └── application/
    ├── integration/
    │   └── redis/
    └── architecture/
```

### Layer ownership

| Layer | Responsibility |
| --- | --- |
| `domain` | STM state, domain models, enums, type aliases, and validation rules. |
| `application` | STM use-case orchestration through `MemoryManager` and the repository interface. |
| `configuration` | Immutable runtime settings plus the settings-source boundary. |
| `bootstrap` | STM component factory, concrete wiring, and resource lifecycle ownership. |
| `infrastructure` | Redis, serialization, health, and logging adapters. |
| `tests/unit` | Domain and application behavior without Redis. |
| `tests/integration` | Repository behavior against Redis. |
| `tests/architecture` | Dependency-boundary and forbidden-import checks. |

## 4. Domain Models

### `ShortTermMemory`

`ShortTermMemory` is the aggregate root and represents the complete STM state for one session.

It contains:

- `session_id`
- `schema_version`
- `revision`
- `user_goal`
- `current_task`
- `conversation_summary`
- `recent_messages`
- `task_state`
- `tool_state`
- `tool_execution_groups`
- `constraints`
- `temporary_facts`
- `open_questions`
- `decision_log`
- `last_updated_at`

### `RecentMessage`

Represents a recent message retained for short-term reasoning context.

It records message identity, role, content, message type, relationship metadata, and creation time. It does not represent a complete conversation-history store.

### `CurrentTask`

Represents the task currently associated with the session.

It provides a stable task identity, title, optional description, and timestamps. Related task state and STM items reference its task identifier.

### `TaskState`

Represents the lifecycle state of the current task.

It tracks:

- Task identifier.
- Status and optional status reason.
- Completed steps.
- Pending steps.
- Current step.

It validates consistency between task status and step state.

### `ToolState`

Represents STM data about one tool call.

It stores:

- Tool-call identity and tool name.
- Execution status.
- Bounded input and output summaries.
- Error summary when applicable.
- Execution timestamps.
- Retry count.
- Related task, step, execution group, and dependency identifiers.
- Whether the result has been consumed.

`ToolState` does not execute tools and does not store raw tool payloads.

### `ToolExecutionGroup`

Represents a group of related or parallel tool calls.

It stores the group identity, member tool-call identifiers, related task or step, group status, and timestamps. It is a state model only; parallel execution is outside the STM component.

### `Constraint`

Represents a temporary rule that applies within the current session, task, or step.

It records identity, text, source, priority, scope, status, provenance, timestamps, optional expiration, and optional supersession metadata.

### `TemporaryFact`

Represents a typed fact relevant to the current session or task.

It records identity, key, typed value, lifecycle status, provenance, task relationship, timestamps, optional expiration, and optional supersession metadata.

### `OpenQuestion`

Represents a question whose answer may affect later processing.

It records identity, question text, answer state, optional answer, message relationships, task or step relationship, priority, timestamps, and optional expiration.

### `DecisionLogItem`

Represents an important decision made within the current session or task.

It records identity, the decision, optional reasoning, provenance, task relationship, and creation time.

### `ConversationSummary`

`ConversationSummary` is a reserved domain model for future conversation summarization.

It remains part of `ShortTermMemory` so a future integrating application can supply a summary without changing the aggregate shape. It stores the summary content and its descriptive metadata.

The current STM component:

- Does not generate summaries.
- Does not call an LLM.
- Does not count summary tokens.
- Does not decide when summarization should occur.

When present, `ConversationSummary` is supplied by the external caller and stored by `MemoryManager`.

### Shared enums and types

`enums.py` contains enums shared by domain models, including message roles, message types, task statuses, tool statuses, execution-group statuses, fact statuses, constraint statuses and scopes, question statuses, and summary strategies.

`types.py` contains shared constrained type aliases such as priority and supported temporary-fact value types.

### Domain exceptions

The public exception hierarchy contains:

- `STMError`: base exception for the component.
- `MemoryNotFoundError`: the requested session memory does not exist.
- `MemoryAlreadyExistsError`: initialization was requested for an existing session.
- `MemoryConflictError`: the observed aggregate revision does not match the expected revision.
- `MemoryPersistenceError`: persistence or serialization failed.

`MemoryNotFoundError` and `MemoryAlreadyExistsError` expose `session_id`.
`MemoryConflictError` exposes `session_id`, `expected_revision`, and
`actual_revision`. `MemoryPersistenceError` exposes the persistence `operation`
and optional `session_id`; infrastructure exceptions are retained through
exception chaining.

## 5. Aggregate Root

`ShortTermMemory` is the only aggregate root in the STM component.

The aggregate boundary has the following rules:

- One `ShortTermMemory` instance represents one session.
- Child domain models are owned by the aggregate.
- Child models are not persisted independently.
- The repository loads and saves the aggregate as a complete unit.
- Aggregate-wide validation ensures consistency between related models.
- `revision` starts at `0` and is incremented after each successful save.
- `schema_version` is fixed at the initial value `1` and identifies document
  shape independently from optimistic-locking `revision`.
- `task_state.task_id` must be consistent with `current_task.task_id`.
- Stable identifiers are used to merge or update collection items.
- Raw tool payloads and full conversation history are outside the aggregate.

Redis stores one complete serialized aggregate per session. This preserves a simple consistency boundary and avoids partial reconstruction from multiple Redis keys.

## 6. MemoryManager Responsibilities

`MemoryManager` is the public application facade for STM.

It is responsible for:

- Initializing STM for a session.
- Loading STM.
- Saving a complete validated aggregate.
- Applying pre-reasoning updates.
- Applying post-reasoning updates.
- Resetting STM to its default state.
- Deleting STM.
- Updating `last_updated_at` when state changes.
- Coordinating aggregate validation and persistence.
- Translating repository failures into stable STM exceptions.

`MemoryManager` is the only application component allowed to access `MemoryRepository`.

`MemoryManager` is not responsible for:

- Natural-language interpretation.
- Goal, fact, constraint, or answer extraction from message text.
- Agent reasoning.
- Tool execution.
- Raw tool logging.
- Conversation summary generation.
- LLM integration.
- Long-Term Memory.
- Direct Redis operations.

All semantic updates are supplied as validated domain data by the external caller.

## 7. MemoryRepository Responsibilities

`MemoryRepository` is the application-layer persistence interface.

It defines the persistence operations required by `MemoryManager`:

- Asynchronously create a new `ShortTermMemory` aggregate when the session does not exist.
- Load an aggregate by `session_id`.
- Atomically save an existing aggregate only when its stored revision matches `expected_revision`.
- Atomically delete an aggregate only when its stored revision matches `expected_revision`.

The interface works with domain objects and session identifiers. It does not expose Redis keys, Redis clients, serialized JSON, or Redis-specific exceptions.

All repository operations are asynchronous. `create()` requires and stores a
new aggregate with `revision = 0`; a different input revision raises
`MemoryConflictError`. A successful `save()` increments the revision by exactly
one and returns the persisted aggregate. A revision mismatch raises
`MemoryConflictError`. `memory.revision` must equal `expected_revision`.
`expected_revision` is keyword-only for save and delete operations.

Repository `delete()` raises `MemoryNotFoundError` for a missing session and
`MemoryConflictError` for a stale revision. Idempotent public delete semantics
belong to `MemoryManager`, which treats `MemoryNotFoundError` as success.

No component other than `MemoryManager` may invoke this interface.

## 8. RedisMemoryRepository Responsibilities

`RedisMemoryRepository` implements `MemoryRepository`.

It is responsible for:

- Constructing a namespaced Redis key from `session_id`.
- Serializing the complete `ShortTermMemory` aggregate to JSON.
- Storing the JSON value in Redis.
- Deserializing Redis JSON into a validated `ShortTermMemory` aggregate.
- Verifying that the deserialized `session_id` matches the session encoded in the Redis key.
- Applying the configured Redis TTL when persistence occurs.
- Distinguishing create, load, save, and delete behavior.
- Implementing atomic create and compare-and-set save operations.
- Implementing compare-and-set delete operations.
- Incrementing `revision` only after a successful compare-and-set save.
- Translating Redis and serialization failures into repository-level STM exceptions.
- Emitting backend-neutral operation events through an injected observer.
- Retrying transient `load` connection and timeout failures with bounded exponential backoff.

It does not contain STM lifecycle or domain-decision logic.

The persistence shape is:

```text
Redis key
└── Complete ShortTermMemory JSON document
```

`RedisSTMBackendConfig.repository` contains key prefix, TTL, payload byte budget,
and bounded read-retry policy. `RedisSTMBackendConfig.connection` contains endpoint,
credentials, pool limits, TLS, health-check interval, and socket timeouts.
Credentials are excluded from dataclass representations. Staging and production
configuration is rejected unless Redis transport uses TLS.

Writes are deliberately not retried by the repository. After a network failure,
a write may already have succeeded on Redis even though its response was lost.
Blindly replaying create, compare-and-set save, or delete would make the outcome
ambiguous. The caller receives `MemoryPersistenceError` and can reload and
reconcile state.

`JsonMemorySerializer` writes the current schema version. On read, it requires
an explicit version equal to `CURRENT_SCHEMA_VERSION` before Pydantic validates
the aggregate. Missing, older, and newer versions are rejected; this new STM
project does not perform automatic schema migration.

## 9. Runtime Configuration and Bootstrap

`BaseSTMBackendConfig` is the minimal backend-neutral contract accepted by
`STMFactory`. Each adapter owns a concrete typed config;
`RedisSTMBackendConfig` belongs to the Redis package.
`EnvironmentRedisSTMBackendConfigLoader` is an explicit standalone Redis adapter
that returns one immutable snapshot. It is not exported from the top-level
`agent_stm` API.

In a complete Agent system, the Agent Platform owns the global configuration
source, including environment variables, Vault, Kubernetes Secrets, or a
centralized configuration service. It constructs the selected backend config,
registers enabled backend creators, and passes the typed snapshot into STM; STM
never imports or depends on the Agent Platform.

`STMFactory` has an instance-local registry from provider name to a config class
and async creator. The factory core imports no Redis code. The Redis plugin's
`register_redis_backend(factory)` function registers `RedisSTMBackendConfig` and
`create_redis_backend`; that creator constructs the Redis client, repository,
and backend health probe and returns a backend-neutral `STMBackendRuntime`.
`STMFactory.create` then wraps those objects in `MemoryManager`, `STMHealthCheck`,
and `STMContainer`. The container supports `async with` and invokes generic async
shutdown hooks idempotently. A future Agent Platform aggregates the exported STM
health result with checks from LLM, Tool Runtime, Workflow, and other components.

The settings are intentionally not a generic `DBConfig`. A generic bag of
driver options would hide Redis-specific invariants and weaken typing. Backend
replacement occurs behind `MemoryRepository`; each future backend gets its own
typed settings and composition-root wiring.

## 10. Dependency Diagram

```text
Standalone environment / Agent Platform composition root
               │
               ▼
    concrete backend config
               │
               ▼
 register backend → STMFactory
               │
               ▼
      creator → STMBackendRuntime
               │
               ▼
           STMContainer
          │                 │
          ▼                 ▼
   MemoryManager      STMHealthCheck
          │                 │
          ▼                 ▼
 MemoryRepository    RedisHealthCheck ──► Redis
          │
          ▼
 ShortTermMemory aggregate
```

Dependency rules:

- The domain layer has no dependency on application or infrastructure.
- `MemoryManager` depends on domain models and `MemoryRepository`.
- `MemoryManager` receives `MemoryRepository` through dependency injection.
- `MemoryManager` does not depend on `RedisMemoryRepository`.
- `RedisMemoryRepository` depends inward on `MemoryRepository` and domain models.
- The bootstrap factory depends only on backend-neutral contracts.
- Configuration models do not construct clients or contain global mutable state.
- Each backend plugin creates its concrete repository and registers an async creator.
- `STMFactory` injects the returned `MemoryRepository` into `MemoryManager`.
- Future Agent, LLM, and Tool Runtime components interact with STM through `MemoryManager`.
- Future Agent, LLM, and Tool Runtime components never access Redis directly.

## 11. Public API Specification of MemoryManager

### General contract

- Every `session_id` must be a valid non-empty identifier.
- Domain-model parameters must already satisfy their model-level validation.
- All persistence-bound `MemoryManager` operations are asynchronous.
- All state-changing methods return the aggregate after successful persistence.
- Omitted scalar or object parameters leave the corresponding field unchanged.
- Explicit `None` clears nullable fields such as `user_goal`, `current_task`, and
  `conversation_summary`.
- Optional collection parameters set to `None` mean that the collection is not changed.
- Supplied collection items are merged or updated by stable item identifier.
- Bounded collections retain the most recently existing or updated items when an upsert exceeds their schema capacity.
- `initialize()` is the only method that creates a new session aggregate.
- `save()` persists a complete aggregate for an already initialized session.
- Except for `delete()`, operations on an unknown session raise `MemoryNotFoundError`.
- `delete()` is idempotent.
- Concurrent writers are coordinated through optimistic locking.
- A stale revision raises `MemoryConflictError`; STM does not silently overwrite newer state.

### `initialize`

**Signature:** `async def initialize(session_id: str) -> ShortTermMemory`

| Item | Specification |
| --- | --- |
| Parameters | `session_id`: identity of the session to initialize. |
| Return type | `ShortTermMemory` |
| Responsibility | Create a default aggregate, validate it, persist it, and return it. |
| Error behavior | Raise `MemoryAlreadyExistsError` when STM already exists for the session. |

### `load`

**Signature:** `async def load(session_id: str) -> ShortTermMemory`

| Item | Specification |
| --- | --- |
| Parameters | `session_id`: identity of the session to load. |
| Return type | `ShortTermMemory` |
| Responsibility | Load, deserialize, validate, and return the session aggregate through `MemoryRepository`. |
| Error behavior | Raise `MemoryNotFoundError` when the session does not exist. |

### `save`

**Signature:** `async def save(memory: ShortTermMemory) -> ShortTermMemory`

| Item | Specification |
| --- | --- |
| Parameters | `memory`: complete validated aggregate to persist. |
| Return type | `ShortTermMemory` |
| Responsibility | Validate the aggregate, update `last_updated_at`, persist the complete aggregate, and return it. |
| Error behavior | Raise `MemoryNotFoundError` when `memory.session_id` has not been initialized. Raise `MemoryConflictError` when `memory.revision` is stale. |

Normal conversation lifecycle integration uses `pre_reasoning_update()` and `post_reasoning_update()`. `save()` supports callers that intentionally replace the complete state with another valid aggregate.

### `pre_reasoning_update`

**Signature:** `async def pre_reasoning_update(session_id: str, user_message: RecentMessage, *, user_goal=UNSET, current_task=UNSET, task_state=UNSET, constraint_updates: Sequence[Constraint] | None = None, temporary_fact_updates: Sequence[TemporaryFact] | None = None, open_question_updates: Sequence[OpenQuestion] | None = None) -> ShortTermMemory`

| Item | Specification |
| --- | --- |
| Parameters | `session_id`: target session. `user_message`: validated user message to append. Optional keyword parameters contain structured state updates known before reasoning. |
| Return type | `ShortTermMemory` |
| Responsibility | Load the aggregate, append the user message, apply supplied structured updates, validate, persist, and return the updated aggregate. |
| Error behavior | Raise `MemoryNotFoundError` when the session does not exist. Propagate domain validation failure without persisting partial state. |

This method does not infer goal, task, constraints, facts, or question answers from message text.

### `post_reasoning_update`

**Signature:** `async def post_reasoning_update(session_id: str, assistant_message: RecentMessage, *, current_task=UNSET, task_state=UNSET, tool_state_updates: Sequence[ToolState] | None = None, tool_execution_group_updates: Sequence[ToolExecutionGroup] | None = None, constraint_updates: Sequence[Constraint] | None = None, temporary_fact_updates: Sequence[TemporaryFact] | None = None, open_question_updates: Sequence[OpenQuestion] | None = None, decision_log_updates: Sequence[DecisionLogItem] | None = None, conversation_summary=UNSET) -> ShortTermMemory`

| Item | Specification |
| --- | --- |
| Parameters | `session_id`: target session. `assistant_message`: validated assistant message to append. Optional keyword parameters contain structured state updates produced outside STM. |
| Return type | `ShortTermMemory` |
| Responsibility | Load the aggregate, append the assistant message, apply supplied structured updates, validate, persist, and return the updated aggregate. |
| Error behavior | Raise `MemoryNotFoundError` when the session does not exist. Propagate domain validation failure without persisting partial state. |

`conversation_summary` is stored only when supplied by the caller. `MemoryManager` does not generate it.
Passing `conversation_summary=None` explicitly clears an existing summary.

### `reset`

**Signature:** `async def reset(session_id: str) -> ShortTermMemory`

| Item | Specification |
| --- | --- |
| Parameters | `session_id`: identity of the session to reset. |
| Return type | `ShortTermMemory` |
| Responsibility | Replace the current state with a new default aggregate using the same `session_id`, persist it, and return it. |
| Error behavior | Raise `MemoryNotFoundError` when the session does not exist. |

Reset affects only STM for the specified session. It preserves the loaded
revision as the expected revision for compare-and-set save; the persisted reset
aggregate receives the next revision rather than resetting revision to zero.

### `delete`

**Signature:** `async def delete(session_id: str) -> None`

| Item | Specification |
| --- | --- |
| Parameters | `session_id`: identity of the session to delete. |
| Return type | `None` |
| Responsibility | Load the current revision and conditionally delete the session aggregate through `MemoryRepository`. |
| Error behavior | Idempotent; deleting an unknown session is considered successful. |

## 12. Operations and Reliability

- `STMHealthCheck` exports one credential-safe result named `stm`. Internally,
  `RedisHealthCheck` uses Redis `PING` plus a short-lived GET/SET/EVAL capability
  probe. Cross-component readiness aggregation belongs to the Agent Platform.
- Redis connection timeouts and pool limits are explicit settings.
- Repository events contain backend, operation, outcome, duration, attempt, and
  error type; they never contain session content or credentials.
- STM owns `RepositoryOperationEvent` semantics and the backend-neutral
  `RepositoryOperationObserver` port. The default adapter emits through standard
  logging without installing handlers or exporters.
- A host Agent Platform owns global telemetry configuration, credentials,
  sampling, correlation, and Prometheus/OpenTelemetry/APM exporters. It injects
  an observer implementation into `factory.create(...)` without changing repository logic.
- Repository contract tests run against both the in-memory adapter and real
  Redis to preserve consistent backend semantics.
- Integration tests use a unique key prefix and clean it with `SCAN`.

## 13. Future Extension Points

The architecture preserves the following bounded extension points:

- A future AI Agent can integrate through the existing `MemoryManager` API and
  compose STM through an explicitly configured `STMFactory`.
- A future summarization integration can populate the reserved `ConversationSummary` model without moving summary generation into STM.
- Additional domain behavior can be added to existing domain models when concrete STM rules require it.
- A new storage backend implements `MemoryRepository`, defines its own
  `BaseSTMBackendConfig` subclass and async creator returning `STMBackendRuntime`,
  registers them with `STMFactory`, and passes the shared repository contract
  suite. Factory, domain, and `MemoryManager` code remain unchanged.
- Additional application operations can be added through `MemoryManager` while preserving repository encapsulation.

These extension points do not add current runtime components or dependencies.

## 14. Design Rationale

### Clean Architecture

Business data and validation remain in the domain layer. Application orchestration depends on a repository interface. Redis remains an outer infrastructure detail.

### Single Responsibility Principle

- Each domain model has its own module and validation responsibility.
- `ShortTermMemory` owns aggregate-wide consistency.
- `MemoryManager` owns application orchestration.
- `MemoryRepository` defines persistence needs.
- `RedisMemoryRepository` owns Redis-specific persistence.

### Repository Pattern

The application layer works with domain objects through `MemoryRepository`. Redis keys, JSON serialization, TTL, and client errors are isolated inside `RedisMemoryRepository`.

### Dependency Injection

`MemoryRepository` is injected into `MemoryManager`. Runtime wiring is explicit
in the STM component factory instead of hidden in a Singleton or module-global
client. The Redis pool is shared by the container while ownership and shutdown
remain testable.

### Aggregate Root

Persisting one complete `ShortTermMemory` object preserves a clear transactional and validation boundary. Child models cannot be independently persisted into inconsistent states.

### Maintainability

One file per domain model keeps responsibilities visible, reduces module size, supports focused reviews, and lowers merge-conflict risk.

### Simplicity

The design uses direct method calls and domain models. Added boundaries each
serve an active production concern: configuration sourcing, resource lifecycle,
schema compatibility, readiness, observability, or backend contract testing.

### Reusability

The public component boundary contains no Agent framework, LLM provider, Tool Runtime, or Long-Term Memory dependency. A future Agent consumes STM through `MemoryManager` without changing the dependency direction.
