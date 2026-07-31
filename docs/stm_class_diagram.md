# Short-Term Memory Class Diagram

## Purpose

This diagram presents the approved class-level architecture of the Short-Term Memory (STM) component. It shows the `ShortTermMemory` aggregate and its owned domain models, the `MemoryManager` application facade, the repository abstraction, and the Redis persistence adapter.

The diagram focuses on architectural responsibilities, important state, public operations, ownership, and dependency direction. AI Agent, LLM, Tool Runtime, Long-Term Memory, and summarization implementations are outside the component boundary.

## Mermaid Class Diagram

```mermaid
classDiagram
    direction TB

    class MemoryManager {
        <<async facade>>
        -repository: MemoryRepository
        +initialize(session_id: str) ShortTermMemory
        +load(session_id: str) ShortTermMemory
        +save(memory: ShortTermMemory) ShortTermMemory
        +pre_reasoning_update(session_id: str, user_message: RecentMessage) ShortTermMemory
        +post_reasoning_update(session_id: str, assistant_message: RecentMessage) ShortTermMemory
        +reset(session_id: str) ShortTermMemory
        +delete(session_id: str) None
    }

    class MemoryRepository {
        <<async interface>>
        +create(memory: ShortTermMemory) ShortTermMemory
        +load(session_id: str) ShortTermMemory
        +save(memory: ShortTermMemory, expected_revision: int) ShortTermMemory
        +delete(session_id: str, expected_revision: int) None
    }

    class RedisMemoryRepository {
        <<async adapter>>
        -redis: Redis
        -key_prefix: str
        -ttl_seconds: int
        +create(memory: ShortTermMemory) ShortTermMemory
        +load(session_id: str) ShortTermMemory
        +save(memory: ShortTermMemory, expected_revision: int) ShortTermMemory
        +delete(session_id: str, expected_revision: int) None
    }

    class Redis {
        <<database>>
    }

    class RedisRepositorySettings {
        <<immutable adapter policy>>
        +key_prefix: str
        +ttl_seconds: int
        +read_retry_attempts: int
        +retry_base_delay_seconds: float
    }

    class ApplicationContainer {
        <<composition root result>>
        +memory_manager: MemoryManager
        +readiness() ReadinessReport
        +close() None
    }

    class ApplicationSettings {
        <<immutable configuration>>
        +redis: RedisConnectionSettings
        +stm: ShortTermMemorySettings
    }

    class SettingsProvider {
        <<interface>>
        +load() ApplicationSettings
    }

    class RepositoryOperationObserver {
        <<interface>>
        +record(event: RepositoryOperationEvent) None
    }

    class JsonMemorySerializer {
        +serialize(memory: ShortTermMemory) str
        +deserialize(payload: bytes) ShortTermMemory
    }

    class ShortTermMemory {
        <<aggregate root>>
        +session_id: str
        +schema_version: int
        +revision: int
        +user_goal: str
        +last_updated_at: datetime
    }

    class RecentMessage {
        +message_id: str
        +role: MessageRole
        +content: str
        +created_at: datetime
    }

    class CurrentTask {
        +task_id: str
        +title: str
        +updated_at: datetime
    }

    class TaskState {
        +task_id: str
        +status: TaskStatus
        +current_step: str
    }

    class ToolState {
        +tool_call_id: str
        +tool_name: str
        +status: ToolStatus
        +input_summary: str
        +output_summary: str
    }

    class ToolExecutionGroup {
        +execution_group_id: str
        +tool_call_ids: list~str~
        +status: ToolExecutionGroupStatus
    }

    class Constraint {
        +constraint_id: str
        +text: str
        +scope: ConstraintScope
        +status: ConstraintStatus
    }

    class TemporaryFact {
        +fact_id: str
        +key: str
        +value: MemoryValue
        +status: FactStatus
    }

    class OpenQuestion {
        +question_id: str
        +question: str
        +status: QuestionStatus
        +answer: str
    }

    class DecisionLogItem {
        +decision_id: str
        +decision: str
        +reason: str
        +created_at: datetime
    }

    class ConversationSummary {
        <<reserved model>>
        +summary_id: str
        +content: str
        +strategy: SummaryStrategy
        +updated_at: datetime
    }

    MemoryManager --> MemoryRepository : uses via dependency injection
    MemoryManager ..> ShortTermMemory : orchestrates
    MemoryManager ..> RecentMessage : accepts

    MemoryRepository <|.. RedisMemoryRepository : implements
    RedisMemoryRepository ..> JsonMemorySerializer : delegates versioned JSON
    RedisMemoryRepository --> RedisRepositorySettings : receives
    RedisMemoryRepository --> RepositoryOperationObserver : emits events
    RedisMemoryRepository --> Redis : stores complete STM JSON
    SettingsProvider --> ApplicationSettings : produces
    ApplicationContainer --> MemoryManager : exposes
    ApplicationContainer --> Redis : owns lifecycle

    ShortTermMemory "1" *-- "0..*" RecentMessage : recent_messages
    ShortTermMemory "1" *-- "0..1" CurrentTask : current_task
    ShortTermMemory "1" *-- "1" TaskState : task_state
    ShortTermMemory "1" *-- "0..*" ToolState : tool_state
    ShortTermMemory "1" *-- "0..*" ToolExecutionGroup : tool_execution_groups
    ShortTermMemory "1" *-- "0..*" Constraint : constraints
    ShortTermMemory "1" *-- "0..*" TemporaryFact : temporary_facts
    ShortTermMemory "1" *-- "0..*" OpenQuestion : open_questions
    ShortTermMemory "1" *-- "0..*" DecisionLogItem : decision_log
    ShortTermMemory "1" *-- "0..1" ConversationSummary : conversation_summary

    TaskState --> CurrentTask : references same task_id
    ToolExecutionGroup "0..1" --> "0..*" ToolState : references members
```

## Design Notes

### Aggregate Root

`ShortTermMemory` is the only aggregate root. It defines the consistency and persistence boundary for one session. Domain models inside the aggregate are not loaded or saved independently.

Redis persists the complete `ShortTermMemory` aggregate as one JSON document per session.

`revision` starts at `0`. Each successful compare-and-set save increments it by
exactly one. A stale expected revision must fail with `MemoryConflictError`
instead of overwriting a newer aggregate.

### Composition

The filled-diamond relationships represent composition. `RecentMessage`, `CurrentTask`, `TaskState`, `ToolState`, `ToolExecutionGroup`, `Constraint`, `TemporaryFact`, `OpenQuestion`, `DecisionLogItem`, and `ConversationSummary` belong to the lifecycle of their owning `ShortTermMemory`.

`ToolExecutionGroup` references its member `ToolState` objects by `tool_call_id`; it does not own their lifecycle separately. `TaskState` and `CurrentTask` are kept consistent through their shared `task_id`.

`ConversationSummary` remains a reserved child model. The STM component can store a caller-supplied summary but does not generate one.

### Repository Pattern

`MemoryRepository` is the persistence interface required by the application layer. `RedisMemoryRepository` implements that interface and owns Redis-specific key construction, JSON serialization, deserialization, and TTL handling.

Repository operations are asynchronous. `create` is atomic, `save` uses
optimistic locking through keyword-only `expected_revision`, and repository
`delete` is also a compare-and-set operation.
The aggregate passed to `save` must have `memory.revision ==
expected_revision`.

`MemoryManager` is the only application component permitted to use `MemoryRepository`. Future AI Agent, LLM, and Tool Runtime integrations must interact with STM through `MemoryManager` and must never access Redis directly.

`MemoryManager.delete` provides the idempotent public operation by treating a
repository `MemoryNotFoundError` as success.

`RedisRepositorySettings` validates key namespace, TTL, and bounded read retry
policy. Connection settings are separate. `ApplicationContainer` owns the
shared Redis pool and its shutdown; no Singleton or global client is required.

`schema_version` tracks the persisted JSON shape. `revision` remains exclusively
for optimistic locking. Legacy unversioned documents are migrated before domain
validation.

### Dependency Direction

Dependencies point inward:

- Domain models do not depend on application or infrastructure classes.
- `MemoryManager` depends on domain models and the `MemoryRepository` interface.
- `RedisMemoryRepository` depends on the repository interface and domain aggregate.
- `MemoryManager` receives the repository through dependency injection and does not depend on the Redis implementation.
- Redis remains an infrastructure detail outside the domain and application layers.
