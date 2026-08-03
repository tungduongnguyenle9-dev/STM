# Short-Term Memory Architecture Diagrams

## Purpose

These diagrams mirror the production STM code at initial schema version 1. They are
split by responsibility so that domain ownership, persistence, runtime wiring,
and an end-to-end request flow remain readable.

AI Agent orchestration, LLM calls, Tool Runtime execution, Long-Term Memory,
and summary generation remain outside the STM component boundary.

## 1. Domain Aggregate

```mermaid
classDiagram
    direction TB

    class DomainModel {
        <<abstract validation base>>
        +extra: forbid
        +validate_assignment: true
        +strip_whitespace: true
    }

    class ShortTermMemory {
        <<aggregate root>>
        +Identifier session_id
        +int schema_version = 1
        +int revision
        +str_or_none user_goal
        +UtcDatetime last_updated_at
    }
    class RecentMessage {
        +Identifier message_id
        +MessageRole role
        +MessageType message_type
        +str content
        +UtcDatetime created_at
    }
    class CurrentTask {
        +Identifier task_id
        +str title
        +UtcDatetime created_at
        +UtcDatetime updated_at
    }
    class TaskState {
        +Identifier_or_none task_id
        +TaskStatus status
        +list~StepText~ completed_steps
        +list~StepText~ pending_steps
        +StepText_or_none current_step
    }
    class ToolState {
        +Identifier tool_call_id
        +Identifier tool_name
        +ToolStatus status
        +UtcDatetime called_at
        +UtcDatetime_or_none completed_at
    }
    class ToolExecutionGroup {
        +Identifier execution_group_id
        +list~Identifier~ tool_call_ids
        +ToolExecutionGroupStatus status
        +UtcDatetime started_at
        +UtcDatetime_or_none completed_at
    }
    class Constraint {
        +Identifier constraint_id
        +str text
        +ConstraintScope scope
        +ConstraintStatus status
    }
    class TemporaryFact {
        +Identifier fact_id
        +str key
        +MemoryValue value
        +FactValueType value_type
        +FactStatus status
    }
    class OpenQuestion {
        +Identifier question_id
        +str question
        +QuestionStatus status
        +str_or_none answer
    }
    class DecisionLogItem {
        +Identifier decision_id
        +str decision
        +str_or_none reason
        +UtcDatetime created_at
    }
    class ConversationSummary {
        +Identifier summary_id
        +str content
        +SummaryStrategy strategy
        +UtcDatetime created_at
    }

    DomainModel <|-- ShortTermMemory
    DomainModel <|-- RecentMessage
    DomainModel <|-- CurrentTask
    DomainModel <|-- TaskState
    DomainModel <|-- ToolState
    DomainModel <|-- ToolExecutionGroup
    DomainModel <|-- Constraint
    DomainModel <|-- TemporaryFact
    DomainModel <|-- OpenQuestion
    DomainModel <|-- DecisionLogItem
    DomainModel <|-- ConversationSummary

    ShortTermMemory "1" *-- "0..10" RecentMessage : recent_messages
    ShortTermMemory "1" *-- "0..1" CurrentTask : current_task
    ShortTermMemory "1" *-- "1" TaskState : task_state
    ShortTermMemory "1" *-- "0..5" ToolState : tool_state
    ShortTermMemory "1" *-- "0..5" ToolExecutionGroup : tool_execution_groups
    ShortTermMemory "1" *-- "0..20" Constraint : constraints
    ShortTermMemory "1" *-- "0..20" TemporaryFact : temporary_facts
    ShortTermMemory "1" *-- "0..10" OpenQuestion : open_questions
    ShortTermMemory "1" *-- "0..10" DecisionLogItem : decision_log
    ShortTermMemory "1" *-- "0..1" ConversationSummary : conversation_summary
    TaskState --> CurrentTask : same task_id
    ToolExecutionGroup "0..1" --> "0..10" ToolState : tool_call_ids

    class MessageRole { <<enumeration>> }
    class MessageType { <<enumeration>> }
    class TaskStatus { <<enumeration>> }
    class ToolStatus { <<enumeration>> }
    class ToolExecutionGroupStatus { <<enumeration>> }
    class FactValueType { <<enumeration>> }
    class FactStatus { <<enumeration>> }
    class ConstraintStatus { <<enumeration>> }
    class ConstraintScope { <<enumeration>> }
    class QuestionStatus { <<enumeration>> }
    class SummaryStrategy { <<enumeration>> }

    RecentMessage ..> MessageRole
    RecentMessage ..> MessageType
    TaskState ..> TaskStatus
    ToolState ..> ToolStatus
    ToolExecutionGroup ..> ToolExecutionGroupStatus
    TemporaryFact ..> FactValueType
    TemporaryFact ..> FactStatus
    Constraint ..> ConstraintStatus
    Constraint ..> ConstraintScope
    OpenQuestion ..> QuestionStatus
    ConversationSummary ..> SummaryStrategy
```

`Identifier`, `UtcDatetime`, `MemoryValue`, and `StepText` are constrained type
aliases rather than classes. Collection limits in the diagram match the domain
constants used by both `ShortTermMemory` and `MemoryManager`.

## 2. Application, Persistence, and Observability

```mermaid
classDiagram
    direction LR

    class UnsetType {
        <<private sentinel>>
    }
    class MemoryManager {
        <<async facade>>
        -MemoryRepository repository
        +initialize(session_id) ShortTermMemory
        +load(session_id) ShortTermMemory
        +save(memory) ShortTermMemory
        +pre_reasoning_update(...) ShortTermMemory
        +post_reasoning_update(...) ShortTermMemory
        +reset(session_id) ShortTermMemory
        +delete(session_id) None
    }
    class MemoryRepository {
        <<async interface>>
        +create(memory) ShortTermMemory
        +load(session_id) ShortTermMemory
        +save(memory, expected_revision) ShortTermMemory
        +delete(session_id, expected_revision) None
    }
    class RedisMemoryRepository {
        <<async adapter>>
        -Redis redis
        -str key_prefix
        -int ttl_seconds
        -int max_payload_bytes
        -int read_retry_attempts
        -float retry_base_delay_seconds
        -float retry_max_delay_seconds
        -JsonMemorySerializer serializer
        -RepositoryOperationObserver observer
        +create(memory) ShortTermMemory
        +load(session_id) ShortTermMemory
        +save(memory, expected_revision) ShortTermMemory
        +delete(session_id, expected_revision) None
    }
    class JsonMemorySerializer {
        +serialize(memory) str
        +deserialize(str_or_bytes payload) ShortTermMemory
    }
    class RepositoryOperationEvent {
        +str backend
        +str operation
        +OperationOutcome outcome
        +float duration_seconds
        +int attempt
        +OperationPhase phase
    }
    class RepositoryOperationObserver {
        <<interface>>
        +record(event) None
    }
    class NoOpRepositoryOperationObserver {
        +record(event) None
    }
    class LoggingRepositoryOperationObserver {
        -Logger logger
        +record(event) None
    }
    class Redis { <<external database>> }

    MemoryManager --> MemoryRepository : uses
    MemoryManager ..> UnsetType : omitted vs explicit None
    MemoryManager ..> ShortTermMemory : validates updates
    MemoryRepository <|.. RedisMemoryRepository : implements
    RedisMemoryRepository --> Redis : atomic create and Lua CAS
    RedisMemoryRepository --> JsonMemorySerializer : delegates JSON
    RedisMemoryRepository --> RepositoryOperationObserver : emits
    RepositoryOperationObserver <|.. NoOpRepositoryOperationObserver
    RepositoryOperationObserver <|.. LoggingRepositoryOperationObserver
    RepositoryOperationObserver ..> RepositoryOperationEvent : records

    class STMError { <<base exception>> }
    class MemoryNotFoundError
    class MemoryAlreadyExistsError
    class MemoryConflictError
    class MemoryPersistenceError
    class MemoryPayloadTooLargeError
    STMError <|-- MemoryNotFoundError
    STMError <|-- MemoryAlreadyExistsError
    STMError <|-- MemoryConflictError
    STMError <|-- MemoryPersistenceError
    STMError <|-- MemoryPayloadTooLargeError
    RedisMemoryRepository ..> STMError : raises stable errors
```

Omitting an optional scalar/object update leaves it unchanged. Passing `None`
explicitly clears a nullable field. Collection inputs use `None` for no update
and are merged by unique stable identity.

## 3. Configuration, Bootstrap, and Health

```mermaid
classDiagram
    direction TB

    class EnvironmentRedisSTMBackendConfigLoader {
        -Mapping environment
        +load() RedisSTMBackendConfig
    }
    class BaseSTMBackendConfig {
        <<abstract>>
        +provider str
    }
    class RedisSTMBackendConfig {
        +RedisConnectionSettings connection
        +RedisRepositorySettings repository
        +DeploymentEnvironment environment
        +provider str
    }
    class RedisConnectionSettings {
        +str host
        +int port
        +str_or_none username
        -str_or_none password
        +bool ssl
        +float connect_timeout_seconds
        +float socket_timeout_seconds
        +int max_connections
        +uses_tls() bool
        +client_options() dict
    }
    class RedisRepositorySettings {
        +str key_prefix
        +int ttl_seconds
        +int max_payload_bytes
        +int read_retry_attempts
        +float retry_base_delay_seconds
        +float retry_max_delay_seconds
    }
    class STMFactory {
        -dict registry
        +register(provider, config_class, creator_func) None
        +create(config, observer) STMContainer
    }
    class RedisBackendModule {
        <<module functions>>
        +register_redis_backend(factory) None
        +create_redis_backend(config, observer) STMBackendRuntime
    }
    class STMBackendRuntime {
        +MemoryRepository repository
        +HealthCheck health_check
        +tuple shutdown_hooks
    }
    class STMContainer {
        +MemoryManager memory_manager
        -HealthCheck health_check
        -list~AsyncShutdownHook~ shutdown_hooks
        +health_check() HealthCheck
        +close() None
    }
    class AsyncShutdownHook {
        <<callable>>
        +call() None
    }
    class STMHealthCheck {
        -HealthCheck dependency_check
        +check() HealthCheckResult
    }
    class HealthCheck {
        <<protocol>>
        +check() HealthCheckResult
    }
    class RedisHealthCheck {
        -Redis redis
        -str key_prefix
        +check() HealthCheckResult
    }
    class HealthCheckResult {
        +str name
        +bool healthy
        +float latency_seconds
        +str_or_none detail
    }
    class Redis { <<external resource>> }

    BaseSTMBackendConfig <|-- RedisSTMBackendConfig
    EnvironmentRedisSTMBackendConfigLoader --> RedisSTMBackendConfig : creates standalone config
    RedisSTMBackendConfig *-- RedisConnectionSettings
    RedisSTMBackendConfig *-- RedisRepositorySettings
    RedisBackendModule ..> STMFactory : registers Redis
    RedisBackendModule ..> RedisSTMBackendConfig : consumes
    RedisBackendModule ..> RedisMemoryRepository : creates
    RedisBackendModule ..> RedisHealthCheck : creates
    RedisBackendModule --> STMBackendRuntime : returns
    STMFactory ..> BaseSTMBackendConfig : consumes
    STMFactory --> STMBackendRuntime : awaits creator
    STMFactory ..> STMContainer : builds
    STMFactory ..> STMHealthCheck : wraps health
    STMContainer --> MemoryManager : exposes
    STMContainer --> HealthCheck : exposes component check
    STMContainer o-- AsyncShutdownHook : owns lifecycle
    STMBackendRuntime o-- AsyncShutdownHook
    HealthCheck <|.. STMHealthCheck
    HealthCheck <|.. RedisHealthCheck
    STMHealthCheck --> HealthCheck : wraps backend check
    RedisHealthCheck --> Redis : PING and capability probe
    STMHealthCheck --> HealthCheckResult : returns name stm
```

`STMFactory` is a runtime registry owned by the host composition root. It never
imports Redis. `RedisBackendModule` represents functions in
`infrastructure/redis/backend.py`; the module registers and creates only the
Redis adapter. Staging and production Redis config rejects a connection without
TLS.

## 4. Example Request Flow

```mermaid
sequenceDiagram
    autonumber
    actor User
    participant Agent as Agent orchestration / LLM
    participant Container as STMContainer
    participant Manager as MemoryManager
    participant Repo as RedisMemoryRepository
    participant Redis
    participant Tool as Flight search tool

    Note over Agent,Redis: Application startup
    Agent->>Container: health_check.check()
    Container->>Redis: STM check wraps Redis capability probe
    Redis-->>Container: HealthCheckResult(name = stm, healthy = true)

    User->>Agent: Find SGN to DAD flight under budget
    Agent->>Manager: initialize("ses-flight-001")
    Manager->>Repo: create(STM revision 0)
    Repo->>Redis: SET NX with TTL
    Redis-->>Repo: created
    Repo-->>Manager: STM revision 0

    Agent->>Manager: pre_reasoning_update(message, goal, task, facts, constraints)
    Manager->>Repo: load(session_id)
    Repo->>Redis: GET
    Redis-->>Repo: JSON revision 0
    Repo-->>Manager: STM revision 0
    Manager->>Manager: bounded merge and aggregate validation
    Manager->>Repo: save(expected_revision = 0)
    Repo->>Redis: Lua CAS and TTL refresh
    Redis-->>Repo: CAS success, revision 1
    Repo-->>Manager: STM revision 1
    Manager-->>Agent: input persisted

    Agent->>Tool: search flights
    Tool-->>Agent: matching flights

    Agent->>Manager: post_reasoning_update(message, tool state, decision)
    Manager->>Repo: load then save(expected_revision = 1)
    Repo->>Redis: Lua CAS, revision 1 to 2
    Redis-->>Repo: CAS success, revision 2
    Repo-->>Manager: STM revision 2
    Manager-->>Agent: output persisted
    Agent-->>User: matching options
```

The Agent, LLM, and tool execution remain outside STM. The diagram shows how
the external orchestration records input before reasoning and records output
after reasoning. `schema_version` remains `1`; only the per-session `revision`
advances from `0` to `1` to `2` after successful persistence operations.

## Reading Order

1. Start with `Configuration, Bootstrap, and Health` to see object creation.
2. Follow `Application, Persistence, and Observability` for runtime operations.
3. Inspect `Domain Aggregate` for data ownership and invariants.
4. Finish with `Example Request Flow` to connect the runtime components.

## Boundary Rules

- Domain models depend only on domain code and Pydantic.
- `MemoryManager` depends on `MemoryRepository`, never on Redis.
- Redis, logging, serialization, and readiness probes are infrastructure details.
- `STMContainer` owns STM resource lifecycle; no Singleton/global client is used.
- STM owns its settings schema and repository event semantics. A future Agent
  Platform owns global environment/secret loading, the global composition root,
  telemetry exporters, and exporter configuration.
- Agent, LLM, and Tool Runtime integrations call STM through `MemoryManager`.
