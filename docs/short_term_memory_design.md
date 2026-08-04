# Thiết kế Short-term Memory cho LLM Agent

## 1. Tổng quan

Tài liệu này định nghĩa phạm vi, schema và lifecycle rules cho **Short-term Memory** của LLM Agent.

Short-term Memory giúp agent lưu lại các thông tin tạm thời trong một session hoặc một workflow đang diễn ra, ví dụ:

* Mục tiêu hiện tại của user.
* Task agent đang xử lý.
* Các bước đã làm và chưa làm.
* Constraint tạm thời.
* Tool calls gần đây.
* Temporary facts.
* Open questions.
* Decision log.
* Conversation summary.

Mục tiêu chính là giúp agent sử dụng đúng context cần thiết mà không phải nhét toàn bộ conversation history vào prompt.

---

## 2. Định nghĩa Short-term Memory

**Short-term Memory** là vùng nhớ tạm thời của agent trong một session hoặc workflow cụ thể.

Nó dùng để lưu các thông tin có giá trị trong ngắn hạn, phục vụ cho task hiện tại.

Ví dụ:

```text
User đang yêu cầu thiết kế schema cho short-term memory.
Agent đã sửa ToolState.
Agent đang xử lý lỗi ở ConversationSummary.
Lead yêu cầu không hard-code summary max_length.
```

Short-term Memory không phải nơi lưu sở thích lâu dài, thông tin cá nhân lâu dài, hoặc personalization xuyên session.

---

## 3. Phân biệt Short-term Memory và Long-term Memory

| Loại memory       | Mục đích                                           | Thời gian tồn tại      | Ví dụ                                               |
| ----------------- | -------------------------------------------------- | ---------------------- | --------------------------------------------------- |
| Short-term Memory | Lưu context tạm thời cho session/workflow hiện tại | Ngắn hạn               | current task, pending steps, temporary facts        |
| Long-term Memory  | Lưu thông tin bền vững về user hoặc hệ thống       | Dài hạn, xuyên session | user preference, profile, long-term personalization |

Trong scope của story này, **long-term memory là out of scope**.

---

## 4. Phạm vi

Short-term Memory cần lưu:

* `session_id`
* `revision`
* `user_goal`
* `current_task`
* `conversation_summary`
* `recent_messages`
* `task_state`
* `tool_state`
* `tool_execution_groups`
* `constraints`
* `temporary_facts`
* `open_questions`
* `decision_log`
* `last_updated_at`

Short-term Memory cần có rule cho:

* Khi nào memory được tạo.
* Khi nào memory được update.
* Khi nào memory được summarized.
* Khi nào memory expired.
* Khi nào memory reset.
* Cách xử lý conflict.
* Cách xử lý tool calls chạy song song.
* Cách xử lý câu hỏi chưa được trả lời.
* Cách xử lý fact/constraint bị thay thế.

---

## 5. Ngoài phạm vi

Các phần sau không thuộc scope của story này:

* Long-term user memory.
* Cross-session personalization.
* Recommendation dựa trên lịch sử dài hạn.
* Vector database implementation.
* Persistence layer khác ngoài Redis.
* Full memory retrieval engine.
* Full prompt assembly engine.
* Raw tool logging storage implementation.

Story này tập trung vào **design document, schema và kiến trúc persistence bằng Redis**. Implementation sẽ được thực hiện ở giai đoạn tiếp theo.

---

## 6. Pydantic-style Schema

> Note: Schema này dùng Python 3.12+ và Pydantic v2, khớp với `pyproject.toml`.

```python
from datetime import datetime
from enum import Enum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


Priority = Literal["critical", "high", "medium", "low"]

MemoryScalar = str | int | float | bool
MemoryValue = MemoryScalar | list[MemoryScalar] | dict[str, MemoryScalar]


class MessageRole(str, Enum):
    USER = "user"
    ASSISTANT = "assistant"
    SYSTEM = "system"
    TOOL = "tool"


class MessageType(str, Enum):
    TEXT = "text"
    TOOL_CALL = "tool_call"
    TOOL_RESULT = "tool_result"


class TaskStatus(str, Enum):
    IDLE = "idle"
    IN_PROGRESS = "in_progress"
    WAITING = "waiting"
    BLOCKED = "blocked"
    PAUSED = "paused"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class ToolStatus(str, Enum):
    SUCCESS = "success"
    FAILED = "failed"
    PENDING = "pending"




class ToolExecutionGroupStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    PARTIAL_SUCCESS = "partial_success"
    SUCCESS = "success"
    FAILED = "failed"


class FactValueType(str, Enum):
    TEXT = "text"
    NUMBER = "number"
    BOOLEAN = "boolean"
    LIST = "list"
    DICT = "dict"


class FactStatus(str, Enum):
    ACTIVE = "active"
    SUPERSEDED = "superseded"
    EXPIRED = "expired"
    CANCELLED = "cancelled"


class ConstraintStatus(str, Enum):
    ACTIVE = "active"
    SUPERSEDED = "superseded"
    EXPIRED = "expired"
    CANCELLED = "cancelled"


class ConstraintScope(str, Enum):
    SESSION = "session"
    TASK = "task"
    STEP = "step"


class QuestionStatus(str, Enum):
    OPEN = "open"
    ANSWERED = "answered"
    PARTIALLY_ANSWERED = "partially_answered"
    CANCELLED = "cancelled"
    EXPIRED = "expired"


class SummaryStrategy(str, Enum):
    RUNNING_SUMMARY = "running_summary"
    CHECKPOINT_SUMMARY = "checkpoint_summary"
    TASK_HANDOFF_SUMMARY = "task_handoff_summary"


class RecentMessage(BaseModel):
    message_id: str
    role: MessageRole
    content: str = Field(max_length=4000)
    message_type: MessageType = MessageType.TEXT
    parent_message_id: str | None = None
    tool_call_id: str | None = None
    created_at: datetime


class CurrentTask(BaseModel):
    task_id: str
    title: str = Field(max_length=1000)
    description: str | None = Field(default=None, max_length=2000)
    created_at: datetime
    updated_at: datetime


class TaskState(BaseModel):
    task_id: str | None = None
    status: TaskStatus = TaskStatus.IDLE
    status_reason: str | None = Field(default=None, max_length=1000)

    completed_steps: list[str] = Field(default_factory=list, max_length=20)
    pending_steps: list[str] = Field(default_factory=list, max_length=20)
    current_step: str | None = None

    @model_validator(mode="after")
    def validate_task_state(self) -> "TaskState":
        if self.current_step is not None and self.current_step not in self.pending_steps:
            raise ValueError("current_step must be included in pending_steps")

        if self.status == TaskStatus.IDLE and self.current_step is not None:
            raise ValueError("idle task must not have current_step")

        if self.status == TaskStatus.COMPLETED and self.pending_steps:
            raise ValueError("completed task must not have pending_steps")

        if self.status in {
            TaskStatus.WAITING,
            TaskStatus.BLOCKED,
            TaskStatus.PAUSED,
        }:
            if not self.status_reason:
                raise ValueError(
                    "waiting, blocked, and paused states must include status_reason"
                )

        return self




class ToolState(BaseModel):
    tool_call_id: str
    tool_name: str
    status: ToolStatus

    input_summary: str | None = Field(
        default=None,
        max_length=1000,
        description=(
            "Short reasoning-level description of why the tool was called "
            "and what input/query was used. This is not the raw tool input."
        ),
    )

    output_summary: str | None = Field(
        default=None,
        max_length=2000,
        description=(
            "Distilled result useful for agent reasoning. "
            "This is never the raw tool output payload."
        ),
    )

    error_message: str | None = Field(default=None, max_length=1000)

    called_at: datetime
    completed_at: datetime | None = None
    retry_count: int = Field(default=0, ge=0)

    related_task_id: str | None = None
    related_step: str | None = None

    execution_group_id: str | None = None
    depends_on: list[str] = Field(default_factory=list, max_length=10)

    result_consumed: bool = False


class ToolExecutionGroup(BaseModel):
    execution_group_id: str
    related_task_id: str | None = None
    related_step: str | None = None

    tool_call_ids: list[str] = Field(default_factory=list, max_length=10)

    status: ToolExecutionGroupStatus = ToolExecutionGroupStatus.PENDING

    started_at: datetime
    completed_at: datetime | None = None


class TemporaryFact(BaseModel):
    fact_id: str

    key: str = Field(max_length=200)
    value: MemoryValue
    value_type: FactValueType

    status: FactStatus = FactStatus.ACTIVE

    source: Literal["user", "tool", "open_question", "agent_inferred"]

    source_message_id: str | None = None
    source_tool_call_id: str | None = None
    source_question_id: str | None = None

    related_task_id: str | None = None

    created_at: datetime
    updated_at: datetime | None = None
    expires_at: datetime | None = None

    supersedes_fact_id: str | None = None

    @field_validator("value_type")
    @classmethod
    def validate_value_type(cls, value_type: FactValueType, info):
        value = info.data.get("value")

        if value_type == FactValueType.TEXT and not isinstance(value, str):
            raise ValueError("value_type text requires value to be str")

        if value_type == FactValueType.NUMBER:
            if not isinstance(value, (int, float)) or isinstance(value, bool):
                raise ValueError("value_type number requires value to be int or float")

        if value_type == FactValueType.BOOLEAN and not isinstance(value, bool):
            raise ValueError("value_type boolean requires value to be bool")

        if value_type == FactValueType.LIST and not isinstance(value, list):
            raise ValueError("value_type list requires value to be list")

        if value_type == FactValueType.DICT and not isinstance(value, dict):
            raise ValueError("value_type dict requires value to be dict")

        return value_type


class Constraint(BaseModel):
    constraint_id: str

    text: str = Field(max_length=1000)

    source: Literal["user", "tool"]

    priority: Priority = "high"

    scope: ConstraintScope = ConstraintScope.SESSION
    status: ConstraintStatus = ConstraintStatus.ACTIVE

    source_message_id: str | None = None
    source_tool_call_id: str | None = None
    source_question_id: str | None = None

    related_task_id: str | None = None
    related_step: str | None = None

    created_at: datetime
    updated_at: datetime | None = None
    expires_at: datetime | None = None

    supersedes_constraint_id: str | None = None


class OpenQuestion(BaseModel):
    question_id: str
    question: str = Field(max_length=1000)

    status: QuestionStatus = QuestionStatus.OPEN

    answer: str | None = Field(default=None, max_length=2000)

    asked_at: datetime
    answered_at: datetime | None = None

    asked_in_message_id: str | None = None
    answered_by_message_id: str | None = None

    related_task_id: str | None = None
    related_step: str | None = None

    priority: Priority = "medium"

    expires_at: datetime | None = None

    @model_validator(mode="after")
    def validate_question_state(self) -> "OpenQuestion":
        if self.status == QuestionStatus.ANSWERED and not self.answer:
            raise ValueError("answered question must include answer")

        if self.status == QuestionStatus.OPEN and self.answer:
            raise ValueError("open question must not include answer")

        if self.status in {
            QuestionStatus.ANSWERED,
            QuestionStatus.PARTIALLY_ANSWERED,
        }:
            if self.answered_at is None:
                raise ValueError(
                    "answered or partially answered question must include answered_at"
                )

        return self


class DecisionLogItem(BaseModel):
    decision_id: str
    decision: str = Field(max_length=1000)
    reason: str | None = Field(default=None, max_length=1000)

    source_message_id: str | None = None
    source_tool_call_id: str | None = None
    source_question_id: str | None = None

    related_task_id: str | None = None

    created_at: datetime


class ConversationSummary(BaseModel):
    summary_id: str

    content: str

    summary_version: int = Field(default=1, ge=1)

    strategy: SummaryStrategy = SummaryStrategy.RUNNING_SUMMARY

    covered_from_message_id: str | None = None
    covered_to_message_id: str | None = None

    estimated_token_count: int | None = Field(default=None, ge=0)

    is_truncated: bool = False

    summary_ref: str | None = Field(
        default=None,
        max_length=1000,
        description=(
            "Reference to a more detailed or historical summary stored outside "
            "short-term memory. This is not the raw conversation history."
        ),
    )

    created_at: datetime
    updated_at: datetime | None = None


class ShortTermMemory(BaseModel):
    session_id: str
    schema_version: int = Field(default=1, ge=1, le=1)
    revision: int = Field(default=0, ge=0)

    user_goal: str | None = Field(default=None, max_length=1000)

    current_task: CurrentTask | None = None

    conversation_summary: ConversationSummary | None = None

    recent_messages: list[RecentMessage] = Field(
        default_factory=list,
        max_length=10,
        description="Keep only the latest relevant messages.",
    )

    task_state: TaskState = Field(default_factory=TaskState)

    tool_state: list[ToolState] = Field(
        default_factory=list,
        max_length=5,
        description="Keep only the latest relevant tool calls.",
    )

    tool_execution_groups: list[ToolExecutionGroup] = Field(
        default_factory=list,
        max_length=5,
        description="Track groups of parallel or related tool calls.",
    )

    constraints: list[Constraint] = Field(
        default_factory=list,
        max_length=20,
    )

    temporary_facts: list[TemporaryFact] = Field(
        default_factory=list,
        max_length=20,
    )

    open_questions: list[OpenQuestion] = Field(
        default_factory=list,
        max_length=10,
    )

    decision_log: list[DecisionLogItem] = Field(
        default_factory=list,
        max_length=10,
    )

    last_updated_at: datetime

    model_config = ConfigDict(
        use_enum_values=True,
        str_strip_whitespace=True,
        json_schema_extra={
            "serialization_format": "JSON",
            "encoding": "UTF-8",
            "timezone": "UTC",
        },
    )

    @model_validator(mode="after")
    def validate_current_task_consistency(self) -> "ShortTermMemory":
        if self.current_task is None:
            if self.task_state.task_id is not None:
                raise ValueError(
                    "task_state.task_id must be None when current_task is None"
                )
            return self

        if self.task_state.task_id != self.current_task.task_id:
            raise ValueError("task_state.task_id must match current_task.task_id")

        return self

    @model_validator(mode="after")
    def validate_active_temporary_facts(self) -> "ShortTermMemory":
        active_fact_keys: set[tuple[str, str | None]] = set()

        for fact in self.temporary_facts:
            if fact.status != FactStatus.ACTIVE:
                continue

            identity = (fact.key, fact.related_task_id)

            if identity in active_fact_keys:
                raise ValueError(
                    "temporary_facts must not contain multiple active facts "
                    "with the same key and related_task_id"
                )

            active_fact_keys.add(identity)

        return self
```

---

## 7. Bảng tóm tắt các trường trong ShortTermMemory

| Field                   | Type                          | Ý nghĩa                                                                                               |
| ----------------------- | ----------------------------- | ----------------------------------------------------------------------------------------------------- |
| `session_id`            | `str`                         | ID của session hiện tại. Dùng để phân biệt memory giữa các session.                                   |
| `schema_version`        | `int`                         | Phiên bản cấu trúc JSON persisted; hiện cố định ở schema đầu tiên `1`, độc lập với revision.           |
| `revision`              | `int`                         | Phiên bản aggregate dùng cho optimistic locking; bắt đầu từ `0`.                                     |
| `user_goal`             | `str \| None`                 | Mục tiêu tổng quát của user trong session/workflow hiện tại.                                          |
| `current_task`          | `CurrentTask \| None`         | Task hiện tại agent đang xử lý. Dùng object thay vì string để có `task_id` ổn định.                   |
| `conversation_summary`  | `ConversationSummary \| None` | Summary có metadata của conversation và do caller cung cấp. STM không tự tạo summary.              |
| `recent_messages`       | `list[RecentMessage]`         | Các message gần đây còn liên quan đến reasoning. Không lưu full conversation history.                 |
| `task_state`            | `TaskState`                   | Trạng thái của task hiện tại: status, current step, completed steps, pending steps.                   |
| `tool_state`            | `list[ToolState]`             | Danh sách tool calls gần đây, gồm input/output summary, trạng thái, retry, result consumption.        |
| `tool_execution_groups` | `list[ToolExecutionGroup]`    | Nhóm các tool calls chạy song song hoặc cùng phục vụ một step.                                        |
| `constraints`           | `list[Constraint]`            | Các rule/constraint đang ảnh hưởng đến hành vi agent. Có source, priority, scope, status.             |
| `temporary_facts`       | `list[TemporaryFact]`         | Các fact tạm thời phục vụ task hiện tại. Có status, source, value_type, superseding.                  |
| `open_questions`        | `list[OpenQuestion]`          | Các câu hỏi agent đã hỏi user nhưng có thể chưa được trả lời hết. Có status riêng cho từng câu.       |
| `decision_log`          | `list[DecisionLogItem]`       | Các quyết định quan trọng đã được chốt trong session/workflow.                                        |
| `last_updated_at`       | `datetime`                    | Thời điểm memory được update lần cuối.                                                                |

> Note: AC2 yêu cầu các field này phải được định nghĩa trong schema. Việc một field có thể `None` hoặc empty list ở runtime được thể hiện trực tiếp trong `Type`, ví dụ `CurrentTask | None` hoặc `list[ToolState]`.

---

## 8. Bảng tóm tắt các model phụ

| Model                 | Mục đích                                                                                              |
| --------------------- | ----------------------------------------------------------------------------------------------------- |
| `RecentMessage`       | Lưu message gần đây với metadata như `message_id`, `role`, `message_type`, `parent_message_id`.       |
| `CurrentTask`         | Biểu diễn task hiện tại bằng object có `task_id`, `title`, `description`, `created_at`, `updated_at`. |
| `TaskState`           | Track trạng thái task: đang làm, chờ, bị block, hoàn thành, các bước đã/chưa làm.                     |
| `ToolState`           | Track từng tool call riêng lẻ.                                                                        |
| `ToolExecutionGroup`  | Track một nhóm tool calls chạy song song hoặc cùng batch.                                             |
| `TemporaryFact`       | Lưu fact tạm thời, có thể active, expired, cancelled hoặc superseded.                                 |
| `Constraint`          | Lưu constraint có source, priority, scope, status và khả năng supersede constraint cũ.                |
| `OpenQuestion`        | Lưu câu hỏi agent đã hỏi user, gồm trạng thái open/answered/partially_answered.                       |
| `DecisionLogItem`     | Lưu quyết định đã chốt và lý do.                                                                      |
| `ConversationSummary` | Lưu summary kèm metadata để debug và kiểm soát version/range/token estimate.                          |

---

## 9. Bảng tóm tắt các enum

| Enum                       | Giá trị chính                                                                   | Ý nghĩa                                |
| -------------------------- | ------------------------------------------------------------------------------- | -------------------------------------- |
| `MessageRole`              | `user`, `assistant`, `system`, `tool`                                           | Vai trò của message.                   |
| `MessageType`              | `text`, `tool_call`, `tool_result`                                              | Loại message.                          |
| `TaskStatus`               | `idle`, `in_progress`, `waiting`, `blocked`, `paused`, `completed`, `cancelled` | Trạng thái task.                       |
| `ToolStatus`               | `success`, `failed`, `pending`                                                  | Trạng thái tool call.                  |
| `ToolExecutionGroupStatus` | `pending`, `running`, `partial_success`, `success`, `failed`                    | Trạng thái nhóm tool calls.            |
| `FactValueType`            | `text`, `number`, `boolean`, `list`, `dict`                                     | Kiểu dữ liệu của temporary fact value. |
| `FactStatus`               | `active`, `superseded`, `expired`, `cancelled`                                  | Trạng thái temporary fact.             |
| `ConstraintStatus`         | `active`, `superseded`, `expired`, `cancelled`                                  | Trạng thái constraint.                 |
| `ConstraintScope`          | `session`, `task`, `step`                                                       | Phạm vi áp dụng constraint.            |
| `QuestionStatus`           | `open`, `answered`, `partially_answered`, `cancelled`, `expired`                | Trạng thái open question.              |
| `SummaryStrategy`          | `running_summary`, `checkpoint_summary`, `task_handoff_summary`                 | Chiến lược tạo summary.                |

---

## 10. Giải thích các field chính

### 10.1. `session_id`

ID của session hiện tại.

Dùng để phân biệt memory của session này với session khác.

---

### 10.2. `user_goal`

Mục tiêu tổng quát của user trong session hoặc workflow.

Ví dụ:

```text
Design short-term memory schema for LLM Agent.
```

---

### 10.3. `current_task`

Task hiện tại agent đang xử lý.

Không lưu `current_task` dưới dạng string đơn giản vì dễ bị lệch với `task_state`.

Thay vào đó dùng object:

```python
class CurrentTask(BaseModel):
    task_id: str
    title: str
    description: str | None
    created_at: datetime
    updated_at: datetime
```

`task_id` giúp `task_state`, `tool_state`, `open_questions`, `temporary_facts`, `constraints`, và `decision_log` reference đúng task.

---

### 10.4. `conversation_summary`

Summary của conversation hiện tại.

Không dùng:

```python
conversation_summary: str | None = Field(default=None, max_length=4000)
```

vì hard-code `max_length=4000` trong schema không hợp lý.

Lý do:

* `4000` ký tự là con số arbitrary.
* Character length không phản ánh đúng token length.
* Tiếng Việt, tiếng Anh, JSON, code có token ratio khác nhau.
* Sau này đổi model hoặc context window thì phải sửa schema.
* Không debug được summary tóm tắt từ message nào đến message nào.
* Không biết summary có bị truncate không.
* Không biết summary được tạo theo strategy nào.

Thay vào đó dùng:

```python
conversation_summary: ConversationSummary | None = None
```

Summary do caller cung cấp. STM chỉ validate và lưu `ConversationSummary`; việc tạo hoặc giới hạn summary thuộc integration layer trong tương lai.

`summary_ref` chỉ trỏ tới bản summary chi tiết hơn hoặc historical summary được lưu bên ngoài short-term memory. Nó không trỏ tới full raw conversation history.

---

### 10.5. `recent_messages`

Danh sách message gần đây nhất còn cần thiết cho reasoning.

Không lưu toàn bộ conversation history.

Giới hạn số lượng message bằng:

```python
max_length=10
```

---

### 10.6. `task_state`

Trạng thái của task hiện tại.

Bao gồm:

* `status`
* `status_reason`
* `completed_steps`
* `pending_steps`
* `current_step`

`task_state.task_id` phải match với `current_task.task_id`.

---

### 10.7. `tool_state`

Danh sách tool calls gần đây.

Mỗi tool call có:

* `tool_call_id`
* `tool_name`
* `status`
* `input_summary`
* `output_summary`
* `called_at`
* `completed_at`
* `retry_count`
* `result_consumed`

`input_summary` và `output_summary` chỉ chứa thông tin đã được chắt lọc phục vụ reasoning. Raw tool input/output không thuộc Short-Term Memory và không được persist bởi STM component.

---

### 10.9. `tool_execution_groups`

Dùng để xử lý nhiều tool calls chạy song song hoặc cùng thuộc một batch.

Ví dụ agent gọi cùng lúc:

```text
tool_001: search_file
tool_002: query_database
```

Cả hai cùng thuộc:

```text
execution_group_id = "group_001"
```

`ToolExecutionGroup` giúp biết:

* Tool nào được gọi cùng batch.
* Group này đang pending/running/success/partial_success/failed.
* Group phục vụ task/step nào.
* Tool result nào đã được consumed.

---

### 10.10. `constraints`

Danh sách constraint đang ảnh hưởng đến hành vi của agent.

Không dùng:

```python
constraints: list[str]
```

vì không biết source, priority, scope, status, expiration, hoặc conflict.

Dùng object `Constraint`.

Constraint có:

* `constraint_id`
* `text`
* `source`
* `priority`
* `scope`
* `status`
* `related_task_id`
* `related_step`
* `expires_at`
* `supersedes_constraint_id`

---

### 10.11. `temporary_facts`

Danh sách facts tạm thời.

Không dùng `value: Any`.

Dùng `MemoryValue` và `value_type` để dễ validate, serialize, deserialize.

Temporary fact có:

* `fact_id`
* `key`
* `value`
* `value_type`
* `status`
* `source`
* `related_task_id`
* `expires_at`
* `supersedes_fact_id`

Không dùng `source="assistant"`.

Thay vào đó dùng:

```python
source: Literal["user", "tool", "open_question", "agent_inferred"]
```

Ý nghĩa:

| Source           | Ý nghĩa                                             |
| ---------------- | --------------------------------------------------- |
| `user`           | Fact đến trực tiếp từ user message                  |
| `tool`           | Fact đến từ tool result                             |
| `open_question`  | Fact được tạo từ câu trả lời cho open question      |
| `agent_inferred` | Fact do agent suy luận/tổng hợp từ context hiện tại |

Rule quan trọng:

```text
Nếu fact được extract từ user message thì source là user, không phải agent_inferred.
agent_inferred chỉ dùng khi fact thật sự do agent suy luận.
```

---

### 10.12. `open_questions`

Không dùng:

```python
open_questions: list[str]
```

vì không xử lý được trường hợp agent hỏi nhiều câu nhưng user chỉ trả lời một phần.

Dùng:

```python
open_questions: list[OpenQuestion]
```

Mỗi câu hỏi có:

* `question_id`
* `question`
* `status`
* `answer`
* `asked_at`
* `answered_at`
* `asked_in_message_id`
* `answered_by_message_id`
* `related_task_id`
* `priority`

Nếu agent hỏi 3 câu nhưng user chỉ trả lời 1 câu, chỉ câu được match sẽ chuyển sang `answered`.

Các câu còn lại giữ `status = open`.

---

### 10.13. `decision_log`

Danh sách quyết định quan trọng đã được chốt trong session.

Ví dụ:

```text
Store only bounded input/output summaries in ToolState.
```

Decision log giúp agent không đổi ý lung tung trong cùng workflow.

---

## 11. Lifecycle Rules

### 11.1. Memory Creation Rule

Short-term memory được tạo khi:

* Session mới bắt đầu.
* User bắt đầu một workflow mới.
* Agent nhận task mới cần nhiều bước xử lý.
* Memory cũ đã reset hoặc expired.

---

### 11.2. Memory Update Rule

Memory được update khi:

* User cung cấp mục tiêu mới.
* User sửa constraint.
* Agent hoàn thành một step.
* Tool call được gọi hoặc trả kết quả.
* Agent đặt câu hỏi mới.
* User trả lời open question.
* Agent tạo decision mới.
* Agent tạo hoặc update temporary fact.

---

### 11.3. Recent Messages Rule

`recent_messages` chỉ giữ các message gần nhất và còn liên quan.

Không lưu full conversation history trong short-term memory.

Khi caller đã tạo summary cho phần message cũ, caller truyền summary đó vào `MemoryManager` để lưu trong `conversation_summary`.

---

### 11.4. Conversation Summary Rule

`conversation_summary` không hard-code max length trong schema.

STM không tự tạo summary, không đếm token và không quyết định summarization threshold trong scope hiện tại. Caller chịu trách nhiệm tạo `ConversationSummary` và cung cấp nó cho `MemoryManager`.

Conversation summary cần lưu metadata để debug:

* summary version
* strategy
* covered message range
* estimated token count
* truncated status
* summary reference

`summary_ref` dùng để trỏ tới bản summary chi tiết hơn hoặc historical summary bên ngoài short-term memory. Nó không đại diện cho raw conversation history.

---

### 11.5. Tool Summary Rule

Tool input/output không lưu raw payload lớn trực tiếp trong memory.

STM chỉ lưu `input_summary` và `output_summary` đã được caller chắt lọc. Việc lưu raw payload hoặc reference đến raw payload nằm ngoài scope của STM component.

---

### 11.6. Parallel Tool Calls Rule

Nếu nhiều tool chạy song song hoặc cùng phục vụ một step, chúng phải dùng chung `execution_group_id`.

Ví dụ:

```json
{
  "execution_group_id": "group_001",
  "tool_call_ids": ["tool_001", "tool_002"],
  "status": "partial_success"
}
```

Mỗi tool call cần có:

```text
execution_group_id
depends_on
result_consumed
```

`result_consumed` giúp tránh dùng trùng hoặc bỏ sót tool result.

---

### 11.7. Open Questions Rule

Khi agent hỏi nhiều câu nhưng user chỉ trả lời một phần:

* Câu được trả lời chuyển sang `answered`.
* Câu trả lời một phần chuyển sang `partially_answered`.
* Câu chưa được trả lời giữ `open`.
* Không xóa ngay câu đã answered.

Answered questions được giữ tạm trong `open_questions` để trace.

Khi summarize:

* Nếu câu trả lời tạo context tạm thời, chuyển thành `temporary_facts`.
* Nếu câu trả lời tạo quyết định, chuyển thành `decision_log`.
* Sau đó có thể remove answered questions khỏi `open_questions`.

---

### 11.8. Temporary Facts Rule

Temporary facts không được có nhiều active facts cùng `key` và `related_task_id`.

Nếu fact mới update hoặc contradict fact cũ:

* Fact cũ chuyển sang `superseded`.
* Fact mới có `status = active`.
* Fact mới reference fact cũ bằng `supersedes_fact_id`.

Ví dụ:

```json
[
  {
    "fact_id": "fact_001",
    "key": "memory_store",
    "value": "redis",
    "status": "superseded"
  },
  {
    "fact_id": "fact_002",
    "key": "memory_store",
    "value": "in_memory",
    "status": "active",
    "supersedes_fact_id": "fact_001"
  }
]
```

---

### 11.9. Constraints Rule

Constraints phải được lưu dưới dạng object, không phải string.

Chỉ active constraints mới được dùng để điều chỉnh hành vi agent.

Constraint có thể có scope:

* session
* task
* step

Nếu constraint mới conflict với constraint cũ:

* MemoryManager resolve bằng priority, scope, và recency.
* Constraint cũ chuyển sang `superseded`.
* Constraint mới reference constraint cũ bằng `supersedes_constraint_id`.

Priority không do LLM tự gán tùy tiện.

Priority được gán bởi MemoryManager dựa trên predefined rules.

Recommended mapping:

| Source / Rule                       | Priority        |
| ----------------------------------- | --------------- |
| Acceptance Criteria                 | critical        |
| Safety/privacy/system boundary      | critical        |
| Explicit user requirement           | high            |
| Tool-derived operational constraint | medium          |
| Formatting preference               | low hoặc medium |

---

### 11.10. Expiration Rule

Các item có `expires_at` cần được cleanup bởi MemoryManager.

Áp dụng cho:

* temporary facts
* constraints
* open questions

Schema chỉ lưu `expires_at`.

Logic cleanup thuộc về MemoryManager, không nhất thiết nằm trong schema model.

---

### 11.11. Reset Rule

Memory được reset khi:

* User bắt đầu workflow mới không liên quan.
* Task đã completed và không cần giữ context.
* User yêu cầu reset.
* Session expired.

Reset không đồng nghĩa với xóa long-term memory, vì long-term memory out of scope.

---

## 12. MemoryManager Responsibilities

Schema chỉ định nghĩa memory trông như thế nào.

MemoryManager chịu trách nhiệm:

* Tạo memory.
* Update memory.
* Gán priority cho constraints.
* Resolve conflicting constraints.
* Update temporary facts.
* Mark old facts as superseded.
* Track open questions.
* Convert answered questions into temporary facts or decision logs.
* Track tool execution groups.
* Cleanup expired items.
* Lưu conversation summary do caller cung cấp.
* Reset memory.

Nói cách khác:

```text
Schema = data structure.
MemoryManager = lifecycle logic.
```

---

## 13. Example Memory State

```json
{
  "session_id": "session_001",
  "schema_version": 1,
  "revision": 3,
  "user_goal": "Design short-term memory schema for LLM Agent",
  "current_task": {
    "task_id": "task_001",
    "title": "Revise short-term memory design document",
    "description": "Fix schema issues found during lead review.",
    "created_at": "2026-07-09T08:00:00+00:00",
    "updated_at": "2026-07-09T09:30:00+00:00"
  },
  "conversation_summary": {
    "summary_id": "summary_001",
    "content": "The user is revising the short-term memory design. ToolState stores bounded input/output summaries. Parallel tool calls are tracked using ToolExecutionGroup. Open questions are now stateful. CurrentTask is now an object with task_id. TemporaryFact and Constraint support status, traceability, and superseding. ConversationSummary is supplied by the caller.",
    "summary_version": 3,
    "strategy": "running_summary",
    "covered_from_message_id": "msg_001",
    "covered_to_message_id": "msg_050",
    "estimated_token_count": 180,
    "is_truncated": false,
    "summary_ref": null,
    "created_at": "2026-07-09T08:30:00+00:00",
    "updated_at": "2026-07-09T09:30:00+00:00"
  },
  "recent_messages": [
    {
      "message_id": "msg_051",
      "role": "user",
      "content": "ok chốt bản final đi",
      "message_type": "text",
      "parent_message_id": "msg_050",
      "tool_call_id": null,
      "created_at": "2026-07-09T09:31:00+00:00"
    }
  ],
  "task_state": {
    "task_id": "task_001",
    "status": "in_progress",
    "status_reason": null,
    "completed_steps": [
      "Define bounded ToolState summaries",
      "Add ToolExecutionGroup",
      "Fix OpenQuestion lifecycle",
      "Fix CurrentTask schema",
      "Fix TemporaryFact conflict handling",
      "Fix Constraint conflict handling",
      "Define caller-owned ConversationSummary"
    ],
    "pending_steps": [
      "Write final markdown document"
    ],
    "current_step": "Write final markdown document"
  },
  "tool_state": [
    {
      "tool_call_id": "tool_001",
      "tool_name": "file_find",
      "status": "success",
      "input_summary": "Search review notes for TemporaryFact and constraints issues.",
      "output_summary": "Review notes mentioned generic TemporaryFact value, missing constraint source tracking, and missing expiration cleanup.",
      "error_message": null,
      "called_at": "2026-07-09T09:00:00+00:00",
      "completed_at": "2026-07-09T09:00:02+00:00",
      "retry_count": 0,
      "related_task_id": "task_001",
      "related_step": "Check review notes",
      "execution_group_id": null,
      "depends_on": [],
      "result_consumed": true
    }
  ],
  "tool_execution_groups": [],
  "constraints": [
    {
      "constraint_id": "constraint_001",
      "text": "Long-term memory is out of scope.",
      "source": "user",
      "priority": "critical",
      "scope": "session",
      "status": "active",
      "source_message_id": null,
      "source_tool_call_id": null,
      "source_question_id": null,
      "related_task_id": "task_001",
      "related_step": null,
      "created_at": "2026-07-09T08:00:00+00:00",
      "updated_at": null,
      "expires_at": null,
      "supersedes_constraint_id": null
    }
  ],
  "temporary_facts": [
    {
      "fact_id": "fact_001",
      "key": "tool_state_design",
      "value": "use_tool_payload",
      "value_type": "text",
      "status": "active",
      "source": "user",
      "source_message_id": "msg_020",
      "source_tool_call_id": null,
      "source_question_id": null,
      "related_task_id": "task_001",
      "created_at": "2026-07-09T08:20:00+00:00",
      "updated_at": null,
      "expires_at": null,
      "supersedes_fact_id": null
    }
  ],
  "open_questions": [
    {
      "question_id": "q_001",
      "question": "Should answered open questions be removed immediately or kept until summarization?",
      "status": "answered",
      "answer": "Keep answered questions temporarily, then let the caller provide explicit temporary_fact or decision_log updates.",
      "asked_at": "2026-07-09T08:45:00+00:00",
      "answered_at": "2026-07-09T08:46:00+00:00",
      "asked_in_message_id": "msg_030",
      "answered_by_message_id": "msg_031",
      "related_task_id": "task_001",
      "related_step": "Fix OpenQuestion lifecycle",
      "priority": "high",
      "expires_at": null
    }
  ],
  "decision_log": [
    {
      "decision_id": "decision_001",
      "decision": "Store only bounded input/output summaries in ToolState.",
      "reason": "Raw tool payload storage is outside the Short-Term Memory scope.",
      "source_message_id": "msg_018",
      "source_tool_call_id": null,
      "source_question_id": null,
      "related_task_id": "task_001",
      "created_at": "2026-07-09T08:15:00+00:00"
    }
  ],
  "last_updated_at": "2026-07-09T09:31:00+00:00"
}
```

---


## 14. Ví dụ theo từng field

Các ví dụ dưới đây chỉ minh họa cách từng field có thể được lưu trong short-term memory. Đây không phải ví dụ trước/sau.

### 14.1. `session_id`

```json
{
  "session_id": "session_001"
}
```

`session_id` giúp phân biệt memory của session hiện tại với các session khác.

---

### 14.2. `user_goal`

```json
{
  "user_goal": "Define short-term memory scope and schema for an LLM Agent."
}
```

`user_goal` lưu mục tiêu tổng quát của user trong session/workflow hiện tại.

---

### 14.3. `current_task`

```json
{
  "current_task": {
    "task_id": "task_001",
    "title": "Define short-term memory schema",
    "description": "Design the scope, schema, and lifecycle rules for short-term memory.",
    "created_at": "2026-07-13T03:00:00Z",
    "updated_at": "2026-07-13T03:30:00Z"
  }
}
```

`current_task` là object để task có ID ổn định và các phần khác có thể reference đúng task.

---

### 14.4. `conversation_summary`

```json
{
  "conversation_summary": {
    "summary_id": "summary_001",
    "content": "The user is defining short-term memory scope and schema. The design separates short-term memory from long-term memory, adds structured task state, tool state, temporary facts, constraints, open questions, and summary policy.",
    "summary_version": 1,
    "strategy": "running_summary",
    "covered_from_message_id": "msg_001",
    "covered_to_message_id": "msg_030",
    "estimated_token_count": 120,
    "is_truncated": false,
    "summary_ref": null,
    "created_at": "2026-07-13T03:30:00Z",
    "updated_at": null
  }
}
```

`conversation_summary` không bị fix cứng `max_length`. Summary do caller tạo và cung cấp cho `MemoryManager`.

---

### 14.5. `recent_messages`

```json
{
  "recent_messages": [
    {
      "message_id": "msg_030",
      "role": "user",
      "content": "Please add examples for each schema field.",
      "message_type": "text",
      "parent_message_id": "msg_029",
      "tool_call_id": null,
      "created_at": "2026-07-13T03:35:00Z"
    }
  ]
}
```

`recent_messages` chỉ giữ các message gần đây còn liên quan, không lưu toàn bộ conversation history.

---

### 14.6. `task_state`

```json
{
  "task_state": {
    "task_id": "task_001",
    "status": "in_progress",
    "status_reason": null,
    "completed_steps": [
      "Define memory boundary",
      "Define main schema fields"
    ],
    "pending_steps": [
      "Add lifecycle rules",
      "Add examples"
    ],
    "current_step": "Add lifecycle rules"
  }
}
```

`task_state.task_id` phải khớp với `current_task.task_id`.

---

### 14.7. `tool_state`

```json
{
  "tool_state": [
    {
      "tool_call_id": "tool_001",
      "tool_name": "file_search",
      "status": "success",
      "input_summary": "Search for review comments related to short-term memory schema.",
      "output_summary": "Found comments about unclear ToolState, fixed summary length, and missing lifecycle rules.",
      "error_message": null,
      "called_at": "2026-07-13T03:10:00Z",
      "completed_at": "2026-07-13T03:10:03Z",
      "retry_count": 0,
      "related_task_id": "task_001",
      "related_step": "Review comments",
      "execution_group_id": null,
      "depends_on": [],
      "result_consumed": true
    }
  ]
}
```

`tool_state` lưu tool call gần đây, bao gồm input/output payload, trạng thái, retry, task/step liên quan và việc result đã được consume chưa.

---

### 14.8. `tool_execution_groups`

```json
{
  "tool_execution_groups": [
    {
      "execution_group_id": "group_001",
      "related_task_id": "task_001",
      "related_step": "Collect context",
      "tool_call_ids": [
        "tool_001",
        "tool_002"
      ],
      "status": "partial_success",
      "started_at": "2026-07-13T03:15:00Z",
      "completed_at": null
    }
  ]
}
```

`tool_execution_groups` dùng để track một nhóm tool calls chạy song song hoặc cùng phục vụ một step.

---

### 14.9. `constraints`

```json
{
  "constraints": [
    {
      "constraint_id": "constraint_001",
      "text": "Long-term memory and storage backend implementation are out of scope for this story.",
      "source": "user",
      "priority": "critical",
      "scope": "task",
      "status": "active",
      "source_message_id": null,
      "source_tool_call_id": null,
      "source_question_id": null,
      "related_task_id": "task_001",
      "related_step": null,
      "created_at": "2026-07-13T03:00:00Z",
      "updated_at": null,
      "expires_at": null,
      "supersedes_constraint_id": null
    }
  ]
}
```

`constraints` lưu rule đang ảnh hưởng đến hành vi agent, có source, priority, scope, status và traceability.

---

### 14.10. `temporary_facts`

```json
{
  "temporary_facts": [
    {
      "fact_id": "fact_001",
      "key": "summary_budget_unit",
      "value": "token",
      "value_type": "text",
      "status": "active",
      "source": "open_question",
      "source_message_id": "msg_020",
      "source_tool_call_id": null,
      "source_question_id": "q_001",
      "related_task_id": "task_001",
      "created_at": "2026-07-13T03:20:00Z",
      "updated_at": null,
      "expires_at": null,
      "supersedes_fact_id": null
    }
  ]
}
```

`temporary_facts` lưu thông tin tạm thời cần dùng trong task hiện tại, có type, source, status và lifecycle rõ ràng.

---

### 14.11. `open_questions`

```json
{
  "open_questions": [
    {
      "question_id": "q_001",
      "question": "Should conversation summary size be controlled by schema max_length or runtime policy?",
      "status": "answered",
      "answer": "It should be controlled by runtime policy using token budget.",
      "asked_at": "2026-07-13T03:18:00Z",
      "answered_at": "2026-07-13T03:19:00Z",
      "asked_in_message_id": "msg_018",
      "answered_by_message_id": "msg_019",
      "related_task_id": "task_001",
      "related_step": "Fix conversation summary design",
      "priority": "high",
      "expires_at": null
    }
  ]
}
```

`open_questions` lưu từng câu hỏi với trạng thái riêng, nên có thể xử lý case user chỉ trả lời một phần.

---

### 14.12. `decision_log`

```json
{
  "decision_log": [
    {
      "decision_id": "decision_001",
      "decision": "ConversationSummary is generated by the caller and stored by STM.",
      "reason": "Summary generation and token-budget policy are outside the current STM scope.",
      "source_message_id": "msg_025",
      "source_tool_call_id": null,
      "source_question_id": "q_001",
      "related_task_id": "task_001",
      "created_at": "2026-07-13T03:25:00Z"
    }
  ]
}
```

`decision_log` lưu các quyết định đã chốt để agent không đổi hướng lung tung trong cùng workflow.

---

### 14.13. `last_updated_at`

```json
{
  "last_updated_at": "2026-07-13T03:40:00Z"
}
```

`last_updated_at` cho biết thời điểm short-term memory được update lần cuối.

---

### 14.14. `revision`

```json
{
  "revision": 3
}
```

`revision` bắt đầu từ `0`. Mỗi lần compare-and-set save thành công tăng giá trị
này đúng một đơn vị. Writer dùng revision đã load làm `expected_revision`; nếu
revision hiện tại trong storage đã thay đổi, repository raise
`MemoryConflictError` và không ghi đè state mới hơn.

---

## 15. Acceptance Criteria Mapping

### AC1: Purpose, boundary, limitations clearly defined

Covered in:

* Section 1: Tổng quan
* Section 2: Định nghĩa Short-term Memory
* Section 3: Phân biệt Short-term Memory và Long-term Memory
* Section 4: Phạm vi
* Section 5: Ngoài phạm vi

---

### AC2: Schema includes required fields

Required fields:

| Required Field         | Included |
| ---------------------- | -------- |
| `session_id`           | Yes      |
| `user_goal`            | Yes      |
| `current_task`         | Yes      |
| `conversation_summary` | Yes      |
| `recent_messages`      | Yes      |
| `task_state`           | Yes      |
| `tool_state`           | Yes      |
| `constraints`          | Yes      |
| `temporary_facts`      | Yes      |
| `open_questions`       | Yes      |
| `decision_log`         | Yes      |
| `last_updated_at`      | Yes      |

Additional field:

| Additional Field        | Reason                                                  |
| ----------------------- | ------------------------------------------------------- |
| `tool_execution_groups` | Supports parallel tool calls and grouped tool execution |
| `revision`              | Supports optimistic locking for concurrent writers      |

---

### AC3: Long-term memory out of scope

Covered in:

* Section 3
* Section 5

---

### AC4: Rules for created, updated, summarized, expired, reset

Covered in:

* Section 11.1 Memory Creation Rule
* Section 11.2 Memory Update Rule
* Section 11.4 Conversation Summary Rule
* Section 11.10 Expiration Rule
* Section 11.11 Reset Rule

---

## 16. Design Notes

### 16.1. Why `conversation_summary` is an object

`conversation_summary` should not be a plain string with fixed `max_length`.

Summary behavior depends on:

* model context window
* token budget
* summarization strategy
* product requirements
* debugging needs

Trong scope hiện tại, STM không sở hữu summary policy. Caller chịu trách nhiệm tạo summary; STM chỉ lưu object `ConversationSummary` đã được validate.

---

### 16.2. Why STM stores tool summaries

Tool input/output can be:

* text
* JSON
* dict
* list
* file reference
* binary reference

STM không sở hữu Tool Runtime hoặc raw tool storage. Vì vậy `ToolState` chỉ lưu `input_summary` và `output_summary` cần thiết cho reasoning. Raw payload tiếp tục nằm ngoài STM component.

---

### 16.3. Why `OpenQuestion` is not `list[str]`

A plain string list cannot track:

* which question was answered
* which answer belongs to which question
* partial answers
* unanswered questions
* expiration
* priority
* related task/step

Therefore open questions need ID and status.

---

### 16.4. Why `TemporaryFact` has status and superseding

Temporary facts may conflict.

Example:

```text
Use Redis.
```

then later:

```text
Use in-memory first.
```

Without `status` and `supersedes_fact_id`, agent cannot know which fact is active.

---

### 16.5. Why `Constraint` has scope and status

Constraints may apply to:

* entire session
* one task
* one step

Constraints may also conflict or be replaced.

Therefore constraints need:

* status
* scope
* priority
* source tracking
* superseding

---

## 17. Kiến trúc triển khai

### 17.1. Nguyên tắc kiến trúc

Phần triển khai Short-Term Memory sử dụng Clean Architecture với ba layer:

* **Domain:** chứa aggregate root, domain models, enums và validation rules. Domain không biết Redis hoặc repository implementation.
* **Application:** chứa `MemoryManager` và repository interface. `MemoryManager` là application facade và là component duy nhất trong application layer được phép gọi repository.
* **Infrastructure:** chứa Redis repository implementation và Redis-specific configuration.

Dependency direction:

```text
External caller
      │
      ▼
Async MemoryManager
      │
      ├──────────────► ShortTermMemory aggregate
      │
      ▼
MemoryRepository (async interface)
      ▲
      │ implements
RedisMemoryRepository (async adapter) ─────► Redis
```

LLM, Agent và Tool Runtime là các consumer có thể được tích hợp trong tương lai. Chúng không thuộc package STM và không được truy cập repository hoặc Redis trực tiếp.

Repository contract:

```python
async def create(memory: ShortTermMemory) -> ShortTermMemory: ...
async def load(session_id: str) -> ShortTermMemory: ...
async def save(
    memory: ShortTermMemory,
    *,
    expected_revision: int,
) -> ShortTermMemory: ...
async def delete(
    session_id: str,
    *,
    expected_revision: int,
) -> None: ...
```

`create()` là atomic, yêu cầu và lưu aggregate mới với `revision = 0`; input
revision khác `0` raise `MemoryConflictError`. `save()` dùng compare-and-set:
chỉ persist khi revision trong storage bằng
`expected_revision`; `memory.revision` cũng phải bằng `expected_revision`. Sau
khi save thành công, revision tăng đúng một đơn vị. Revision mismatch raise
`MemoryConflictError`. Repository `delete()` cũng dùng compare-and-set.
`MemoryManager.delete()` cung cấp idempotent public behavior bằng cách xem
`MemoryNotFoundError` là thành công.

### 17.2. Cấu trúc thư mục

Mỗi domain model được đặt trong một file riêng ngay từ đầu:

```text
project-root/
├── pyproject.toml
├── README.md
├── docs/
│   ├── project_report.html
│   ├── short_term_memory_design.md
│   └── stm_class_diagram.html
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
│       │   ├── memory_manager.py
│       │   └── interfaces/
│       │       ├── __init__.py
│       │       └── memory_repository.py
│       │
│       └── infrastructure/
│           ├── __init__.py
│           └── redis/
│               ├── __init__.py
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

Trách nhiệm của các file:

| File | Trách nhiệm |
| --- | --- |
| `short_term_memory.py` | Chứa `ShortTermMemory`, aggregate root và aggregate-wide validation. |
| `recent_message.py` | Chứa `RecentMessage`. |
| `current_task.py` | Chứa `CurrentTask`. |
| `task_state.py` | Chứa `TaskState` và validation cho task lifecycle. |
| `tool_state.py` | Chứa `ToolState`; chỉ lưu trạng thái tool dưới dạng STM data, không thực thi tool. |
| `tool_execution_group.py` | Chứa `ToolExecutionGroup`. |
| `constraint.py` | Chứa `Constraint`. |
| `temporary_fact.py` | Chứa `TemporaryFact`. |
| `open_question.py` | Chứa `OpenQuestion`. |
| `decision_log.py` | Chứa `DecisionLogItem`. |
| `conversation_summary.py` | Chứa `ConversationSummary`; STM chỉ lưu summary do caller cung cấp. |
| `enums.py` | Chứa các enum được dùng chung bởi domain models. |
| `types.py` | Chứa các type alias dùng chung như `Priority`, `MemoryScalar` và `MemoryValue`. |
| `schema.py` | Chứa `CURRENT_SCHEMA_VERSION = 1`, contract của JSON STM hiện tại. |
| `exceptions.py` | Chứa stable exception hierarchy của STM library. |
| `memory_manager.py` | Chứa application facade và lifecycle orchestration. |
| `memory_repository.py` | Chứa async `MemoryRepository` interface. |
| `configuration/base.py` | Chứa `BaseSTMBackendConfig`, contract config tối thiểu và trung lập backend. |
| `bootstrap/factory.py` | Chứa registry `STMFactory`; chọn creator theo provider nhưng không import Redis. |
| `bootstrap/backend_runtime.py` | Chứa bundle trung lập `STMBackendRuntime` và async shutdown hook. |
| `infrastructure/redis/settings.py` | Chứa typed immutable config riêng của Redis backend. |
| `infrastructure/redis/environment.py` | Adapter standalone đọc environment và trả `RedisSTMBackendConfig`. |
| `infrastructure/redis/backend.py` | Tạo Redis runtime và đăng ký Redis creator với `STMFactory`. |
| `json_memory_serializer.py` | JSON serializer; yêu cầu đúng schema version hiện tại trước validation. |
| `redis_memory_repository.py` | Chứa async `RedisMemoryRepository`. |

`RedisMemoryRepository` nhận async Redis client và `RedisRepositorySettings` qua dependency
injection. `STMContainer` sở hữu và đóng Redis client; repository không có
`close()` và không tự tạo connection pool. Khi load, adapter verify
`ShortTermMemory.session_id` khớp với session ID dùng để tạo Redis key.

Serializer, strict schema validation, configuration provider, health và observability được
tách riêng vì chúng đang phục vụ trực tiếp các yêu cầu vận hành production.
Không tạo command bus, result wrapper hay summarizer khi chưa có use case.

Mỗi backend định nghĩa typed config riêng dựa trên `BaseSTMBackendConfig`.
Provider đọc environment hiện tại chỉ phục vụ Redis ở chế độ chạy standalone.
Khi tích hợp vào Agent production, Agent Platform sở hữu nguồn environment/secret,
global composition root và lựa chọn backend; Platform đăng ký các creator được
bật rồi gọi `await factory.create(config)`. STM không phụ thuộc ngược vào Platform.

STM tiếp tục sở hữu `RepositoryOperationEvent` và
`RepositoryOperationObserver` vì chúng mô tả semantics của STM repository.
Agent Platform sở hữu sampling, correlation, credential, exporter và global
telemetry configuration, rồi inject observer implementation vào
`factory.create(config, observer=...)`.

Tương tự, STM sở hữu `RedisHealthCheck` và `STMHealthCheck` vì chỉ STM biết
backend phải hỗ trợ những capability nào. `STMContainer` xuất đúng một kết quả
health cấp component có tên `stm`. Agent Platform sở hữu việc chạy song song và
tổng hợp health của STM, LLM, Tool Runtime cùng các component khác thành global
readiness; STM không tạo global health endpoint hoặc policy degraded mode.

---

## 18. Public API của MemoryManager

### 18.1. Vai trò

`MemoryManager` là public application facade của STM library.

Nó chịu trách nhiệm:

* Điều phối các STM use case.
* Load và persist aggregate thông qua async `MemoryRepository`.
* Gọi validation và behavior của `ShortTermMemory`.
* Cập nhật `last_updated_at` khi memory thay đổi.
* Chuyển repository error thành stable STM library error.

`MemoryManager` không:

* Truy cập Redis client trực tiếp.
* Parse hoặc suy luận ý nghĩa từ natural-language message.
* Gọi LLM.
* Thực thi tool.
* Tạo conversation summary.
* Lưu Long-Term Memory.

### 18.2. Quy ước chung

* Mọi method nhận `session_id` đều yêu cầu một non-empty identifier hợp lệ.
* Mọi object đầu vào phải là domain model đã được validate.
* Mọi operation có persistence đều là asynchronous.
* Với optional scalar hoặc object update, `None` có nghĩa là không thay đổi field hiện tại.
* Với collection update, `None` có nghĩa là không thay đổi collection. Collection được cung cấp sẽ được merge/upsert theo stable ID của item, không thay thế toàn bộ collection một cách ngầm định.
* Nếu merge/upsert vượt quá capacity trong schema, collection giữ các item hiện có hoặc vừa update gần nhất.
* `initialize()` là operation duy nhất tạo memory mới.
* `save()` chỉ lưu một memory đã tồn tại; nó không thay thế semantics của `initialize()`.
* Ngoại trừ `delete()`, operation trên session không tồn tại sẽ raise `MemoryNotFoundError`.
* Các method thay đổi state trả về `ShortTermMemory` sau khi đã persist thành công.
* Concurrent update dùng optimistic locking qua `revision`.
* Stale revision raise `MemoryConflictError` và không được ghi đè state mới hơn.

### 18.3. Method specification

#### `initialize`

| Thuộc tính | Đặc tả |
| --- | --- |
| Signature | `async def initialize(session_id: str) -> ShortTermMemory` |
| Parameters | `session_id: str` |
| Return type | `ShortTermMemory` |
| Trách nhiệm | Tạo một aggregate với default state, validate và persist nó. |
| Error chính | Raise `MemoryAlreadyExistsError` nếu session đã có STM. |

#### `load`

| Thuộc tính | Đặc tả |
| --- | --- |
| Signature | `async def load(session_id: str) -> ShortTermMemory` |
| Parameters | `session_id: str` |
| Return type | `ShortTermMemory` |
| Trách nhiệm | Load và deserialize STM thông qua repository, sau đó trả về aggregate đã được validate. |
| Error chính | Raise `MemoryNotFoundError` nếu session không tồn tại. |

#### `save`

| Thuộc tính | Đặc tả |
| --- | --- |
| Signature | `async def save(memory: ShortTermMemory) -> ShortTermMemory` |
| Parameters | `memory: ShortTermMemory` |
| Return type | `ShortTermMemory` |
| Trách nhiệm | Validate aggregate, cập nhật `last_updated_at` và persist toàn bộ STM hiện tại. |
| Error chính | Raise `MemoryNotFoundError` nếu `memory.session_id` chưa được initialize; raise `MemoryConflictError` nếu `memory.revision` đã stale. |

`save()` hỗ trợ integration hoặc administrative use case cần persist một aggregate hoàn chỉnh. Luồng hội thoại thông thường nên sử dụng `pre_reasoning_update()` và `post_reasoning_update()` để semantics rõ ràng hơn.

#### `pre_reasoning_update`

| Thuộc tính | Đặc tả |
| --- | --- |
| Signature | `async def pre_reasoning_update(...) -> ShortTermMemory` |
| Parameters | `session_id: str`; `user_message: RecentMessage`; `user_goal: str | None = None`; `current_task: CurrentTask | None = None`; `task_state: TaskState | None = None`; `constraint_updates: Sequence[Constraint] | None = None`; `temporary_fact_updates: Sequence[TemporaryFact] | None = None`; `open_question_updates: Sequence[OpenQuestion] | None = None` |
| Return type | `ShortTermMemory` |
| Trách nhiệm | Load STM, append user message, apply các structured update cần có trước reasoning, validate aggregate và persist state mới. |

Method này không tự suy luận goal, task, constraint, fact hoặc câu trả lời từ nội dung user message. Caller chịu trách nhiệm cung cấp các structured update nếu đã có.

#### `post_reasoning_update`

| Thuộc tính | Đặc tả |
| --- | --- |
| Signature | `async def post_reasoning_update(...) -> ShortTermMemory` |
| Parameters | `session_id: str`; `assistant_message: RecentMessage`; `current_task: CurrentTask | None = None`; `task_state: TaskState | None = None`; `tool_state_updates: Sequence[ToolState] | None = None`; `tool_execution_group_updates: Sequence[ToolExecutionGroup] | None = None`; `constraint_updates: Sequence[Constraint] | None = None`; `temporary_fact_updates: Sequence[TemporaryFact] | None = None`; `open_question_updates: Sequence[OpenQuestion] | None = None`; `decision_log_updates: Sequence[DecisionLogItem] | None = None`; `conversation_summary: ConversationSummary | None = None` |
| Return type | `ShortTermMemory` |
| Trách nhiệm | Load STM, append assistant message, apply các structured update sau reasoning, validate aggregate và persist state mới. |

`conversation_summary` chỉ được lưu khi caller cung cấp. `MemoryManager` không tự generate summary.

#### `reset`

| Thuộc tính | Đặc tả |
| --- | --- |
| Signature | `async def reset(session_id: str) -> ShortTermMemory` |
| Parameters | `session_id: str` |
| Return type | `ShortTermMemory` |
| Trách nhiệm | Thay state hiện tại bằng một aggregate default mới có cùng `session_id`, sau đó persist state mới. |
| Error chính | Raise `MemoryNotFoundError` nếu session không tồn tại. |

Reset chỉ ảnh hưởng Short-Term Memory của session. Reset dùng revision đã load
làm expected revision và nhận revision kế tiếp sau khi save thành công; revision
không quay lại `0`. Nó không có bất kỳ interaction nào với Long-Term Memory.

#### `delete`

| Thuộc tính | Đặc tả |
| --- | --- |
| Signature | `async def delete(session_id: str) -> None` |
| Parameters | `session_id: str` |
| Return type | `None` |
| Trách nhiệm | Load revision hiện tại và conditionally delete STM thông qua repository. |

`delete()` là idempotent: xóa một session không tồn tại vẫn được xem là thành công.

---

## 19. Lý do của các refinement

### 19.1. Một file cho mỗi domain model

STM aggregate đã có nhiều model với validation và lifecycle riêng. Tách từng model thành file riêng:

* Giúp mỗi file có một responsibility rõ ràng.
* Giảm kích thước và độ phức tạp của từng module.
* Giảm merge conflict khi nhiều developer sửa các model khác nhau.
* Cho phép test và review từng domain concept độc lập.
* Không tạo thêm runtime abstraction hoặc class không cần thiết.

Đây là tổ chức source code theo responsibility, không phải chia nhỏ business logic thành các service placeholder.

### 19.2. Ổn định public boundary trước implementation

Định nghĩa public API của `MemoryManager` trước implementation giúp:

* Consumer chỉ phụ thuộc vào một application facade ổn định.
* Repository và Redis không bị leak ra integration layer.
* Pre-reasoning và post-reasoning update có semantics rõ ràng.
* Tránh việc mỗi consumer tự thao tác aggregate theo một cách khác nhau.
* Cho phép thay đổi Redis implementation mà không thay đổi API dành cho consumer.

Thiết kế vẫn đơn giản vì API sử dụng trực tiếp domain models và return `ShortTermMemory`. Không có command bus, result wrapper, domain service placeholder hoặc infrastructure abstraction chưa cần thiết.

---

## 20. Final Notes

Thiết kế hiện tại chỉ bao gồm Short-Term Memory component.

Nó không implement:

* AI Agent.
* LLM/OpenAI integration.
* Tool Runtime.
* Long-Term Memory.
* Mem0.
* LangChain hoặc LangGraph.
* Summarization engine.
* Prompt assembly.

Architecture giữ lại các boundary cần thiết cho production code:

```text
Domain models
    ▲
    │
MemoryManager ─────► Repository interface
                         ▲
                         │
                    Redis repository
```

Các abstraction mới chỉ được thêm khi có requirement và business logic thực tế, theo YAGNI.
