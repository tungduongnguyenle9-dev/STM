# Thiết kế Short-term Memory cho LLM Agent

## 1. Tổng quan

Tài liệu này định nghĩa phạm vi, schema dữ liệu, quy tắc cập nhật, quy tắc reset và quy tắc hết hạn cho short-term memory của LLM Agent.

Short-term memory được dùng để lưu ngữ cảnh tạm thời có liên quan trong session hiện tại hoặc workflow đang hoạt động. Nó giúp agent duy trì tính liên tục trong hội thoại nhiều lượt mà không cần đưa toàn bộ lịch sử hội thoại vào prompt, đồng thời tránh trộn lẫn các thông tin không liên quan.

Thiết kế này chỉ tập trung vào short-term memory ở cấp độ session. Long-term user memory, cross-session personalization và persistent user profile nằm ngoài phạm vi của tài liệu này.

---

## 2. Định nghĩa Short-term Memory

Short-term memory là trạng thái tạm thời có cấu trúc được agent sử dụng trong một session hoặc một workflow đang hoạt động.

Nó lưu các thông tin hữu ích cho task hiện tại, ví dụ:

* Mục tiêu hiện tại của user
* Task agent đang xử lý
* Tóm tắt ngắn gọn của cuộc hội thoại
* Các message gần đây cần thiết cho ngữ cảnh cục bộ
* Các bước đã hoàn thành và các bước còn pending
* Các constraint đang áp dụng
* Kết quả tool gần đây
* Các temporary fact liên quan đến task hiện tại
* Các câu hỏi còn mở cần user làm rõ
* Các quyết định quan trọng đã được đưa ra trong cuộc hội thoại

Short-term memory nên được xem như working memory của agent. Nó không phải là knowledge base lâu dài.

---

## 3. Mục đích

Mục đích của short-term memory là giúp agent:

1. Duy trì tính liên tục của task qua nhiều lượt hội thoại.
2. Tránh hỏi lại những thông tin user đã cung cấp trong session hiện tại.
3. Theo dõi tiến độ của workflow đang hoạt động.
4. Lưu các ngữ cảnh tạm thời quan trọng ở dạng có cấu trúc.
5. Giảm prompt pollution bằng cách chỉ giữ state cần thiết thay vì toàn bộ raw conversation.
6. Tránh trộn lẫn các topic hoặc task không liên quan.
7. Giới hạn kích thước memory để tránh memory bloat và performance degradation.

---

## 4. Phạm vi

Short-term memory chỉ nên lưu các thông tin tạm thời, liên quan đến task trong session hiện tại hoặc workflow đang hoạt động.

### Trong phạm vi

Các loại thông tin sau có thể được lưu trong short-term memory:

| Loại thông tin         | Mô tả                                                                                          |
| ---------------------- | ---------------------------------------------------------------------------------------------- |
| `session_id`           | Định danh duy nhất của session hiện tại.                                                       |
| `user_goal`            | Mục tiêu cấp cao hiện tại của user.                                                            |
| `current_task`         | Task cụ thể mà agent đang xử lý.                                                               |
| `conversation_summary` | Tóm tắt ngắn gọn các ngữ cảnh hội thoại quan trọng.                                            |
| `recent_messages`      | Danh sách giới hạn các message gần đây cần cho ngữ cảnh cục bộ.                                |
| `task_state`           | Trạng thái tiến độ task, gồm status, completed steps, pending steps và current step.           |
| `tool_state`           | Các tool call gần đây và kết quả quan trọng cần cho workflow hiện tại.                         |
| `constraints`          | Các giới hạn, rule hoặc requirement đang áp dụng cho task hiện tại, có kèm source và priority. |
| `temporary_facts`      | Các fact chỉ liên quan trong session hoặc workflow hiện tại.                                   |
| `open_questions`       | Các câu hỏi vẫn cần user làm rõ.                                                               |
| `decision_log`         | Các quyết định quan trọng được đưa ra trong cuộc hội thoại hiện tại.                           |
| `last_updated_at`      | Thời điểm memory được cập nhật lần gần nhất.                                                   |

---

## 5. Ngoài phạm vi

Short-term memory không được dùng để lưu thông tin dài hạn của user hoặc dữ liệu personalization xuyên session.

### Các mục ngoài phạm vi

Các thông tin sau không nên được lưu trong short-term memory:

1. Sở thích dài hạn của user.
2. Dữ liệu profile của user cần tồn tại qua nhiều session.
3. Các thông tin cá nhân lâu dài của user.
4. Dữ liệu personalization xuyên session.
5. Toàn bộ lịch sử hội thoại thô.
6. Các message không liên quan đến task hiện tại.
7. Thông tin nhạy cảm không cần thiết cho task hiện tại.
8. Kết quả tool cũ không còn hữu ích.
9. Log implementation không giúp agent xử lý workflow hiện tại.
10. Object phức tạp không thể serialize rõ ràng sang JSON.

Ví dụ các thông tin không nên lưu trong short-term memory:

```text
User muốn tất cả câu trả lời trong tương lai phải ngắn gọn.
User thường dùng Python.
User quan tâm đến các trường đại học ở Đức.
Mục tiêu học tập dài hạn của user.
Thông tin profile cố định của user.
```

Những thông tin này thuộc về long-term memory hoặc user profile system, không thuộc short-term memory.

---

## 6. Short-term Memory và Long-term Memory

| Tiêu chí              | Short-term Memory                             | Long-term Memory                           |
| --------------------- | --------------------------------------------- | ------------------------------------------ |
| Vòng đời              | Session hiện tại hoặc workflow đang hoạt động | Qua nhiều session                          |
| Mục đích              | Duy trì ngữ cảnh task hiện tại                | Personalization và tri thức dài hạn        |
| Loại dữ liệu          | Task state tạm thời                           | Sở thích hoặc fact ổn định của user        |
| Reset behavior        | Reset khi task/session kết thúc               | Tồn tại cho đến khi được cập nhật hoặc xóa |
| Ví dụ                 | "User đang thiết kế memory schema"            | "User thích ví dụ bằng Python"             |
| Thuộc scope story này | Có                                            | Không                                      |

Story này chỉ bao gồm short-term memory. Long-term memory được loại trừ rõ ràng.

---

## 7. Memory Schema

Short-term memory schema phải bao gồm đầy đủ các field được yêu cầu trong acceptance criteria.

Schema dưới đây được mô tả theo dạng Pydantic-style để dễ chuyển sang implementation sau này. Schema này cũng bổ sung các điểm quan trọng để tránh memory bloat và inconsistent state:

* Giới hạn kích thước cho các list quan trọng.
* Validate consistency của `TaskState`.
* Bổ sung metadata cho message, tool call, constraint và temporary fact.
* Có cơ chế cleanup item hết hạn.
* Có helper method để serialize/deserialize memory state.

```python
from datetime import datetime, timezone
from enum import Enum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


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


class FactValueType(str, Enum):
    TEXT = "text"
    NUMBER = "number"
    BOOLEAN = "boolean"
    LIST = "list"
    DICT = "dict"


MemoryScalar = str | int | float | bool
MemoryValue = MemoryScalar | list[MemoryScalar] | dict[str, MemoryScalar]


class RecentMessage(BaseModel):
    message_id: str
    role: MessageRole
    content: str = Field(max_length=4000)
    message_type: MessageType = MessageType.TEXT
    parent_message_id: str | None = None
    tool_call_id: str | None = None
    created_at: datetime


class TaskState(BaseModel):
    status: TaskStatus = TaskStatus.IDLE
    status_reason: str | None = None
    completed_steps: list[str] = Field(default_factory=list, max_length=20)
    pending_steps: list[str] = Field(default_factory=list, max_length=20)
    current_step: str | None = None

    @model_validator(mode="after")
    def validate_task_state(self) -> "TaskState":
        """
        Validate cross-field consistency of task state.
        """
        if self.current_step is not None and self.current_step not in self.pending_steps:
            raise ValueError("current_step must be included in pending_steps")

        if self.status == TaskStatus.IDLE and self.current_step is not None:
            raise ValueError("idle task must not have current_step")

        if self.status == TaskStatus.COMPLETED and self.pending_steps:
            raise ValueError("completed task must not have pending_steps")

        if self.status in {TaskStatus.WAITING, TaskStatus.BLOCKED, TaskStatus.PAUSED}:
            if not self.status_reason:
                raise ValueError("waiting, blocked, and paused states must include status_reason")

        return self


class ToolState(BaseModel):
    tool_call_id: str
    tool_name: str
    status: ToolStatus
    input_summary: str | None = Field(default=None, max_length=1000)
    output_summary: str | None = Field(default=None, max_length=2000)
    error_message: str | None = Field(default=None, max_length=1000)
    called_at: datetime
    completed_at: datetime | None = None
    retry_count: int = Field(default=0, ge=0)
    related_to_step: str | None = None


class TemporaryFact(BaseModel):
    key: str
    value: MemoryValue
    value_type: FactValueType
    source: Literal["user", "assistant", "tool"]
    created_at: datetime
    expires_at: datetime | None = None

    @field_validator("value_type")
    @classmethod
    def validate_value_type(cls, value_type: FactValueType, info):
        """
        Ensure value_type matches the actual type of value.
        """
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
    text: str = Field(max_length=1000)
    source: Literal["user", "system", "tool", "acceptance_criteria"]
    priority: Literal["critical", "high", "medium", "low"] = "high"
    created_at: datetime
    expires_at: datetime | None = None


class DecisionLogItem(BaseModel):
    decision: str = Field(max_length=1000)
    reason: str | None = Field(default=None, max_length=1000)
    created_at: datetime


class ShortTermMemory(BaseModel):
    session_id: str
    user_goal: str | None = Field(default=None, max_length=1000)
    current_task: str | None = Field(default=None, max_length=1000)
    conversation_summary: str | None = Field(default=None, max_length=4000)

    recent_messages: list[RecentMessage] = Field(
        default_factory=list,
        max_length=10,
        description="Keep only the latest relevant messages."
    )

    task_state: TaskState = Field(default_factory=TaskState)

    tool_state: list[ToolState] = Field(
        default_factory=list,
        max_length=5,
        description="Keep only the latest relevant tool calls."
    )

    constraints: list[Constraint] = Field(
        default_factory=list,
        max_length=20
    )

    temporary_facts: list[TemporaryFact] = Field(
        default_factory=list,
        max_length=20
    )

    open_questions: list[str] = Field(
        default_factory=list,
        max_length=10
    )

    decision_log: list[DecisionLogItem] = Field(
        default_factory=list,
        max_length=10
    )

    last_updated_at: datetime

    model_config = ConfigDict(
        use_enum_values=True,
        str_strip_whitespace=True,
        json_schema_extra={
            "serialization_format": "JSON",
            "encoding": "UTF-8",
            "timezone": "UTC"
        }
    )

    def cleanup_expired(self) -> int:
        """
        Remove expired temporary facts and constraints.

        Returns:
            Number of removed items.
        """
        now = datetime.now(timezone.utc)

        original_fact_count = len(self.temporary_facts)
        original_constraint_count = len(self.constraints)

        self.temporary_facts = [
            fact
            for fact in self.temporary_facts
            if fact.expires_at is None or fact.expires_at > now
        ]

        self.constraints = [
            constraint
            for constraint in self.constraints
            if constraint.expires_at is None or constraint.expires_at > now
        ]

        removed_count = (
            original_fact_count
            - len(self.temporary_facts)
            + original_constraint_count
            - len(self.constraints)
        )

        if removed_count > 0:
            self.last_updated_at = now

        return removed_count

    def estimate_size_bytes(self) -> int:
        """
        Estimate serialized memory size in bytes.
        """
        return len(self.model_dump_json().encode("utf-8"))

    def to_json(self) -> str:
        """
        Serialize memory state to JSON.
        """
        return self.model_dump_json(exclude_none=True)

    @classmethod
    def from_json(cls, json_str: str) -> "ShortTermMemory":
        """
        Deserialize memory state from JSON.
        """
        return cls.model_validate_json(json_str)
```

> Note: Nếu implementation team muốn strict Single Responsibility Principle hơn, các method như `cleanup_expired`, `estimate_size_bytes`, `to_json`, `from_json` có thể được chuyển sang `MemoryManager` hoặc `MemorySerializer`. Trong document này, các method được đặt cùng schema để mô tả rõ expected behavior.

---

## 8. Giải thích các field

| Field                  | Type                    | Mô tả                                                                                                                    |
| ---------------------- | ----------------------- | ------------------------------------------------------------------------------------------------------------------------ |
| `session_id`           | `str`                   | Định danh duy nhất cho session hiện tại.                                                                                 |
| `user_goal`            | `str \| None`           | Mục tiêu cấp cao hiện tại của user.                                                                                      |
| `current_task`         | `str \| None`           | Task cụ thể agent đang xử lý.                                                                                            |
| `conversation_summary` | `str \| None`           | Tóm tắt ngắn gọn các ngữ cảnh hội thoại liên quan.                                                                       |
| `recent_messages`      | `list[RecentMessage]`   | Tối đa 10 message gần đây cần thiết cho ngữ cảnh ngắn hạn.                                                               |
| `task_state`           | `TaskState`             | Trạng thái tiến độ có cấu trúc của task hiện tại.                                                                        |
| `tool_state`           | `list[ToolState]`       | Tối đa 5 tool call gần đây và kết quả đã được tóm tắt.                                                                   |
| `constraints`          | `list[Constraint]`      | Các rule, requirement hoặc limitation đang áp dụng cho task hiện tại, có kèm source, priority, created_at và expires_at. |
| `temporary_facts`      | `list[TemporaryFact]`   | Các fact cấp session chỉ liên quan đến workflow hiện tại.                                                                |
| `open_questions`       | `list[str]`             | Tối đa 10 câu hỏi vẫn cần được làm rõ.                                                                                   |
| `decision_log`         | `list[DecisionLogItem]` | Tối đa 10 quyết định quan trọng được đưa ra trong session.                                                               |
| `last_updated_at`      | `datetime`              | Thời điểm memory được cập nhật lần gần nhất.                                                                             |

### 8.1 Giải thích các model phụ

| Model             | Vai trò                                                                                                                |
| ----------------- | ---------------------------------------------------------------------------------------------------------------------- |
| `RecentMessage`   | Lưu một message gần đây, có `message_id`, `role`, `message_type`, `parent_message_id`, `tool_call_id` và `created_at`. |
| `TaskState`       | Lưu trạng thái task, completed steps, pending steps, current step và lý do nếu task waiting/blocked/paused.            |
| `ToolState`       | Lưu một lần gọi tool, có `tool_call_id`, input/output summary, retry count và step liên quan.                          |
| `TemporaryFact`   | Lưu một fact tạm thời có `key`, `value`, `value_type`, `source`, `created_at`, `expires_at`.                           |
| `Constraint`      | Lưu rule/requirement/limitation với metadata để trace và cleanup.                                                      |
| `DecisionLogItem` | Lưu một quyết định đã được chốt, lý do và thời điểm tạo.                                                               |

---

## 9. Quy tắc lưu trữ

### 9.1 Những gì nên được lưu

Short-term memory nên lưu:

1. Mục tiêu hiện tại của user.
2. Task hiện tại.
3. Tóm tắt hội thoại có liên quan.
4. Một số lượng nhỏ các message gần đây.
5. Tiến độ task.
6. Các bước pending.
7. Các constraint đang áp dụng.
8. Các temporary fact cần cho workflow hiện tại.
9. Kết quả tool gần đây có ý nghĩa.
10. Các câu hỏi còn mở.
11. Các quyết định quan trọng.

Ví dụ:

```json
{
  "user_goal": "Design short-term memory for an LLM Agent",
  "current_task": "Define memory scope and schema",
  "constraints": [
    {
      "text": "Long-term memory is out of scope",
      "source": "acceptance_criteria",
      "priority": "critical",
      "created_at": "2026-07-07T06:00:00+00:00",
      "expires_at": null
    },
    {
      "text": "Schema must include all fields from the acceptance criteria",
      "source": "acceptance_criteria",
      "priority": "critical",
      "created_at": "2026-07-07T06:00:00+00:00",
      "expires_at": null
    }
  ]
}
```

### 9.2 Những gì không nên được lưu

Short-term memory không nên lưu:

1. Toàn bộ transcript hội thoại.
2. Các message cũ không còn liên quan.
3. Sở thích dài hạn của user.
4. Dữ liệu user profile xuyên session.
5. Dữ liệu nhạy cảm không cần thiết cho task hiện tại.
6. Raw tool output nếu chỉ cần summary.
7. Log implementation không có giá trị cho reasoning.
8. Thông tin từ các task không liên quan.
9. Object phức tạp không serialize được sang JSON.

### 9.3 Size limits

Để tránh memory grow vô hạn, schema áp dụng các giới hạn mặc định:

| Field             | Max size |
| ----------------- | -------- |
| `recent_messages` | 10 items |
| `tool_state`      | 5 items  |
| `constraints`     | 20 items |
| `temporary_facts` | 20 items |
| `open_questions`  | 10 items |
| `decision_log`    | 10 items |
| `completed_steps` | 20 items |
| `pending_steps`   | 20 items |

Khi vượt giới hạn, hệ thống nên summarize, trim hoặc reset memory tùy theo context.

---

## 10. Quy tắc cập nhật

Short-term memory nên được cập nhật khi có thông tin quan trọng liên quan đến task thay đổi.

### 10.1 Tạo memory

Một short-term memory object mới nên được tạo khi:

1. Một session mới bắt đầu.
2. Một workflow mới bắt đầu.
3. Agent nhận message từ user nhưng chưa có memory object cho session đó.

Trạng thái khởi tạo:

```json
{
  "session_id": "session_001",
  "user_goal": null,
  "current_task": null,
  "conversation_summary": null,
  "recent_messages": [],
  "task_state": {
    "status": "idle",
    "status_reason": null,
    "completed_steps": [],
    "pending_steps": [],
    "current_step": null
  },
  "tool_state": [],
  "constraints": [],
  "temporary_facts": [],
  "open_questions": [],
  "decision_log": [],
  "last_updated_at": "2026-07-07T06:00:00+00:00"
}
```

### 10.2 Cập nhật User Goal

Cập nhật `user_goal` khi:

1. User nêu rõ một mục tiêu mới.
2. User thay đổi mục tiêu của workflow hiện tại.
3. Mục tiêu hiện tại trở nên cụ thể hơn sau khi được làm rõ.

Ví dụ:

```json
{
  "user_goal": "Design short-term memory for an LLM Agent"
}
```

### 10.3 Cập nhật Current Task

Cập nhật `current_task` khi:

1. Agent bắt đầu xử lý một bước cụ thể.
2. User yêu cầu agent chuyển sang task khác.
3. Step hiện tại thay đổi trong cùng một workflow.

Ví dụ:

```json
{
  "current_task": "Define memory schema fields"
}
```

### 10.4 Cập nhật Conversation Summary

Cập nhật `conversation_summary` khi:

1. Cuộc hội thoại trở nên quá dài.
2. Ngữ cảnh quan trọng cần được nén lại.
3. Danh sách recent messages đạt giới hạn kích thước.
4. Topic thay đổi nhưng vẫn cần giữ lại một phần context.

Summary nên ngắn gọn và tập trung vào task.

Summary không tốt:

```text
The user and assistant discussed many things.
```

Summary tốt:

```text
The user is working on a Jira story about defining short-term memory for an LLM Agent. The design must include scope, schema, update rules, reset rules, expiration rules, and example memory objects.
```

### 10.5 Cập nhật Recent Messages

Cập nhật `recent_messages` sau mỗi message quan trọng từ user, assistant hoặc tool.

Quy tắc:

1. Chỉ giữ tối đa 10 message gần đây.
2. Xóa các message không còn liên quan.
3. Không lưu toàn bộ raw conversation mãi mãi.
4. Ưu tiên summarization khi danh sách message trở nên quá dài.
5. Nếu message liên quan đến tool, set `message_type` và `tool_call_id`.

Ví dụ:

```json
{
  "message_id": "msg_001",
  "role": "user",
  "content": "Write the full short-term memory design document.",
  "message_type": "text",
  "parent_message_id": null,
  "tool_call_id": null,
  "created_at": "2026-07-07T06:05:00+00:00"
}
```

### 10.6 Cập nhật Task State

Cập nhật `task_state` khi:

1. Một step mới bắt đầu.
2. Một step được hoàn thành.
3. Task đang chờ user clarification.
4. Task bị blocked.
5. Task bị paused.
6. Task được hoàn thành.
7. Task bị cancel.

Ví dụ:

```json
{
  "task_state": {
    "status": "in_progress",
    "status_reason": null,
    "completed_steps": [
      "Defined short-term memory purpose",
      "Defined out-of-scope items"
    ],
    "pending_steps": [
      "Define schema",
      "Define update rules",
      "Add example memory objects"
    ],
    "current_step": "Define schema"
  }
}
```

Nếu task đang chờ user:

```json
{
  "task_state": {
    "status": "waiting",
    "status_reason": "Waiting for user to confirm whether implementation code is required",
    "completed_steps": [
      "Defined short-term memory scope"
    ],
    "pending_steps": [
      "Confirm implementation scope",
      "Finalize schema"
    ],
    "current_step": "Confirm implementation scope"
  }
}
```

### 10.7 Cập nhật Tool State

Cập nhật `tool_state` khi:

1. Agent gọi tool.
2. Tool trả về kết quả quan trọng.
3. Tool bị lỗi và lỗi đó ảnh hưởng đến task hiện tại.
4. Kết quả tool cần được tham chiếu lại trong workflow.
5. Tool call được retry.

Tool state nên lưu input và output ở dạng summary, không nhất thiết lưu toàn bộ raw payload.

Ví dụ:

```json
{
  "tool_call_id": "tool_001",
  "tool_name": "file_search",
  "status": "success",
  "input_summary": "Search for existing memory design docs",
  "output_summary": "No existing design document was found",
  "error_message": null,
  "called_at": "2026-07-07T06:10:00+00:00",
  "completed_at": "2026-07-07T06:10:03+00:00",
  "retry_count": 0,
  "related_to_step": "Check existing documentation"
}
```

### 10.8 Cập nhật Constraints

Cập nhật `constraints` khi:

1. User đưa ra requirement.
2. User đưa ra limitation.
3. Acceptance criteria định nghĩa một rule bắt buộc.
4. System instruction định nghĩa một boundary cần tuân thủ.
5. Tool result tạo ra constraint mới cho workflow.

Ví dụ:

```json
{
  "constraints": [
    {
      "text": "Long-term memory must be excluded",
      "source": "acceptance_criteria",
      "priority": "critical",
      "created_at": "2026-07-07T06:00:00+00:00",
      "expires_at": null
    },
    {
      "text": "The schema must include session_id, user_goal, current_task, conversation_summary, recent_messages, task_state, tool_state, constraints, temporary_facts, open_questions, decision_log, and last_updated_at",
      "source": "acceptance_criteria",
      "priority": "critical",
      "created_at": "2026-07-07T06:00:00+00:00",
      "expires_at": null
    }
  ]
}
```

### 10.9 Cập nhật Temporary Facts

Cập nhật `temporary_facts` khi:

1. Một fact hữu ích cho workflow hiện tại.
2. Fact đó không cần tồn tại qua nhiều session.
3. Fact đó giúp tránh hỏi lại user.
4. Fact đó có vòng đời giới hạn.

Ví dụ:

```json
{
  "key": "jira_story",
  "value": "Define Short-term Memory Scope and Schema",
  "value_type": "text",
  "source": "user",
  "created_at": "2026-07-07T06:05:00+00:00",
  "expires_at": null
}
```

Ví dụ fact dạng list:

```json
{
  "key": "required_schema_fields",
  "value": [
    "session_id",
    "user_goal",
    "current_task",
    "conversation_summary",
    "recent_messages",
    "task_state",
    "tool_state",
    "constraints",
    "temporary_facts",
    "open_questions",
    "decision_log",
    "last_updated_at"
  ],
  "value_type": "list",
  "source": "user",
  "created_at": "2026-07-07T06:05:00+00:00",
  "expires_at": null
}
```

### 10.10 Cập nhật Open Questions

Cập nhật `open_questions` khi:

1. Agent cần clarification.
2. User chưa trả lời một câu hỏi quan trọng.
3. Task bị blocked hoặc waiting do thiếu thông tin.

Xóa một open question khi câu hỏi đó đã được trả lời.

Ví dụ:

```json
{
  "open_questions": [
    "Should the schema be documented only or also implemented as code?"
  ]
}
```

### 10.11 Cập nhật Decision Log

Cập nhật `decision_log` khi:

1. Một design decision được đưa ra.
2. User xác nhận một hướng làm.
3. Agent chọn một hướng thiết kế sẵn sàng cho implementation.
4. Một quyết định về scope được chốt.

Ví dụ:

```json
{
  "decision": "Use Pydantic-style schema in the design document",
  "reason": "The project is Python-based and Pydantic-style schema makes the design easier to implement later",
  "created_at": "2026-07-07T06:20:00+00:00"
}
```

---

## 11. Quy tắc Summarization

Memory nên được summarize khi:

1. `recent_messages` đạt giới hạn 10 items.
2. Cuộc hội thoại vượt quá context budget.
3. Nhiều message cũ có thể được thay bằng một summary ngắn gọn.
4. Task state đã đủ rõ để tóm tắt phần thảo luận đã hoàn thành.
5. Tool result quá lớn và chỉ cần giữ lại kết luận.
6. `estimate_size_bytes()` vượt quá threshold do hệ thống cấu hình.

Summarization nên giữ lại:

1. User goal.
2. Current task.
3. Các constraint quan trọng.
4. Các bước đã hoàn thành.
5. Các bước pending.
6. Các câu hỏi còn mở.
7. Các quyết định quan trọng.
8. Các tool result quan trọng ở dạng summary.

Summarization nên loại bỏ:

1. Message lặp lại.
2. Chit-chat.
3. Chi tiết không liên quan.
4. Raw tool output khi chỉ cần kết quả tóm tắt.
5. Ngữ cảnh cũ không liên quan đến active workflow.

---

## 12. Quy tắc Reset

Short-term memory nên được reset khi:

1. Session kết thúc.
2. User bắt đầu một task hoàn toàn không liên quan.
3. Workflow hiện tại đã hoàn thành.
4. User yêu cầu reset hoặc quên context hiện tại.
5. Memory trở nên stale hoặc gây hiểu nhầm.
6. Task bị cancel.

Hành vi reset:

| Trường hợp                             | Hành vi mong muốn                                                        |
| -------------------------------------- | ------------------------------------------------------------------------ |
| Cùng workflow tiếp tục                 | Giữ memory và cập nhật tiếp.                                             |
| Sub-task liên quan bắt đầu             | Giữ phần memory liên quan và cập nhật `current_task`.                    |
| Task hoàn toàn không liên quan bắt đầu | Reset memory hoặc tạo memory object mới.                                 |
| User yêu cầu reset                     | Clear current memory.                                                    |
| Task hoàn thành                        | Mark task là completed, sau đó expire hoặc archive session-level memory. |

Ví dụ trạng thái sau reset:

```json
{
  "session_id": "session_001",
  "user_goal": null,
  "current_task": null,
  "conversation_summary": null,
  "recent_messages": [],
  "task_state": {
    "status": "idle",
    "status_reason": null,
    "completed_steps": [],
    "pending_steps": [],
    "current_step": null
  },
  "tool_state": [],
  "constraints": [],
  "temporary_facts": [],
  "open_questions": [],
  "decision_log": [],
  "last_updated_at": "2026-07-07T07:00:00+00:00"
}
```

---

## 13. Quy tắc Expiration

Short-term memory nên expire khi nó không còn hữu ích cho session hoặc workflow hiện tại.

Các điều kiện expiration được khuyến nghị:

1. Session timeout.
2. Workflow hoàn thành.
3. User chuyển sang workflow không liên quan.
4. Temporary fact đạt đến timestamp `expires_at`.
5. Constraint đạt đến timestamp `expires_at`.
6. Tool result trở nên stale.
7. Memory không được cập nhật trong một khoảng thời gian được cấu hình.

TTL mặc định được khuyến nghị:

```text
Short-term memory TTL: current session or active workflow
Temporary fact TTL: configurable based on fact type
Constraint TTL: configurable based on source and priority
Tool state TTL: keep only while relevant to current task
```

Ví dụ temporary fact có expiration:

```json
{
  "key": "selected_schema_format",
  "value": "Pydantic-style schema",
  "value_type": "text",
  "source": "user",
  "created_at": "2026-07-07T06:15:00+00:00",
  "expires_at": "2026-07-07T08:15:00+00:00"
}
```

Expired items nên được cleanup bằng lifecycle logic của memory system. Trong schema tham khảo, behavior này được mô tả bằng method `cleanup_expired()`.

---

## 14. Ví dụ Memory State

### 14.1 Initial Memory State

Đây là trạng thái memory khi một session mới bắt đầu.

```json
{
  "session_id": "session_001",
  "user_goal": null,
  "current_task": null,
  "conversation_summary": null,
  "recent_messages": [],
  "task_state": {
    "status": "idle",
    "status_reason": null,
    "completed_steps": [],
    "pending_steps": [],
    "current_step": null
  },
  "tool_state": [],
  "constraints": [],
  "temporary_facts": [],
  "open_questions": [],
  "decision_log": [],
  "last_updated_at": "2026-07-07T06:00:00+00:00"
}
```

---

### 14.2 Sau khi User cung cấp Jira Story

User message:

```text
Define the scope and data schema for the LLM Agent short-term memory.
```

Memory state:

```json
{
  "session_id": "session_001",
  "user_goal": "Define the scope and data schema for the LLM Agent short-term memory",
  "current_task": "Understand the Jira story requirements",
  "conversation_summary": "The user provided a Jira story about designing short-term memory for an LLM Agent. The story requires defining memory scope, schema, update rules, reset rules, expiration rules, and examples.",
  "recent_messages": [
    {
      "message_id": "msg_001",
      "role": "user",
      "content": "Define the scope and data schema for the LLM Agent short-term memory.",
      "message_type": "text",
      "parent_message_id": null,
      "tool_call_id": null,
      "created_at": "2026-07-07T06:01:00+00:00"
    }
  ],
  "task_state": {
    "status": "in_progress",
    "status_reason": null,
    "completed_steps": [
      "Identified story goal",
      "Identified required acceptance criteria"
    ],
    "pending_steps": [
      "Define short-term memory scope",
      "Design memory schema",
      "Define update and reset rules",
      "Create example memory objects"
    ],
    "current_step": "Define short-term memory scope"
  },
  "tool_state": [],
  "constraints": [
    {
      "text": "Short-term memory must be clearly distinguished from long-term memory",
      "source": "acceptance_criteria",
      "priority": "critical",
      "created_at": "2026-07-07T06:01:00+00:00",
      "expires_at": null
    },
    {
      "text": "Long-term user memory and cross-session personalization are out of scope",
      "source": "acceptance_criteria",
      "priority": "critical",
      "created_at": "2026-07-07T06:01:00+00:00",
      "expires_at": null
    },
    {
      "text": "Schema must include all fields listed in the acceptance criteria",
      "source": "acceptance_criteria",
      "priority": "critical",
      "created_at": "2026-07-07T06:01:00+00:00",
      "expires_at": null
    }
  ],
  "temporary_facts": [
    {
      "key": "story_title",
      "value": "Define Short-term Memory Scope and Schema",
      "value_type": "text",
      "source": "user",
      "created_at": "2026-07-07T06:01:00+00:00",
      "expires_at": null
    }
  ],
  "open_questions": [],
  "decision_log": [],
  "last_updated_at": "2026-07-07T06:01:00+00:00"
}
```

---

### 14.3 Sau Multi-turn Conversation

Conversation context:

```text
User hỏi liệu task này có phải chỉ viết markdown file không.
Assistant giải thích rằng deliverable chính là design document.
User yêu cầu viết full file docs/short_term_memory_design.md.
```

Memory state:

```json
{
  "session_id": "session_001",
  "user_goal": "Create a short-term memory design document for an LLM Agent",
  "current_task": "Write docs/short_term_memory_design.md",
  "conversation_summary": "The user is working on a Jira story named 'Define Short-term Memory Scope and Schema'. The main deliverable is a design document that defines short-term memory, distinguishes it from long-term memory, lists in-scope and out-of-scope items, provides a Pydantic-style schema, defines update/reset/expiration rules, and includes example memory objects.",
  "recent_messages": [
    {
      "message_id": "msg_010",
      "role": "user",
      "content": "vậy là bài này chỉ đi viết file md thôi à",
      "message_type": "text",
      "parent_message_id": null,
      "tool_call_id": null,
      "created_at": "2026-07-07T06:20:00+00:00"
    },
    {
      "message_id": "msg_011",
      "role": "assistant",
      "content": "Đúng, về bản chất bài này chủ yếu là viết file .md design document...",
      "message_type": "text",
      "parent_message_id": "msg_010",
      "tool_call_id": null,
      "created_at": "2026-07-07T06:21:00+00:00"
    },
    {
      "message_id": "msg_012",
      "role": "user",
      "content": "viết full file này đi t xem nào docs/short_term_memory_design.md",
      "message_type": "text",
      "parent_message_id": null,
      "tool_call_id": null,
      "created_at": "2026-07-07T06:25:00+00:00"
    }
  ],
  "task_state": {
    "status": "in_progress",
    "status_reason": null,
    "completed_steps": [
      "Confirmed that the story is mainly a design document task",
      "Confirmed that code implementation is optional",
      "Defined required document structure"
    ],
    "pending_steps": [
      "Write the full markdown design document",
      "Review the document against acceptance criteria"
    ],
    "current_step": "Write the full markdown design document"
  },
  "tool_state": [],
  "constraints": [
    {
      "text": "The document must clearly define short-term memory scope",
      "source": "acceptance_criteria",
      "priority": "critical",
      "created_at": "2026-07-07T06:25:00+00:00",
      "expires_at": null
    },
    {
      "text": "The document must include all required schema fields",
      "source": "acceptance_criteria",
      "priority": "critical",
      "created_at": "2026-07-07T06:25:00+00:00",
      "expires_at": null
    },
    {
      "text": "The document must explicitly exclude long-term memory",
      "source": "acceptance_criteria",
      "priority": "critical",
      "created_at": "2026-07-07T06:25:00+00:00",
      "expires_at": null
    },
    {
      "text": "The document must define update, reset, summarization, and expiration rules",
      "source": "acceptance_criteria",
      "priority": "critical",
      "created_at": "2026-07-07T06:25:00+00:00",
      "expires_at": null
    },
    {
      "text": "The document must include example memory states",
      "source": "acceptance_criteria",
      "priority": "critical",
      "created_at": "2026-07-07T06:25:00+00:00",
      "expires_at": null
    }
  ],
  "temporary_facts": [
    {
      "key": "target_file",
      "value": "docs/short_term_memory_design.md",
      "value_type": "text",
      "source": "user",
      "created_at": "2026-07-07T06:25:00+00:00",
      "expires_at": null
    },
    {
      "key": "schema_format",
      "value": "Pydantic-style schema inside markdown document",
      "value_type": "text",
      "source": "assistant",
      "created_at": "2026-07-07T06:26:00+00:00",
      "expires_at": null
    }
  ],
  "open_questions": [],
  "decision_log": [
    {
      "decision": "Use a markdown design document as the main deliverable",
      "reason": "The Jira story focuses on scope and schema design, not implementation",
      "created_at": "2026-07-07T06:21:00+00:00"
    },
    {
      "decision": "Use Pydantic-style schema in the document",
      "reason": "It is implementation-ready for a Python-based agent system",
      "created_at": "2026-07-07T06:26:00+00:00"
    }
  ],
  "last_updated_at": "2026-07-07T06:26:00+00:00"
}
```

---

### 14.4 Sau khi nhận review schema

Conversation context:

```text
Review chỉ ra schema thiếu size constraints, TaskState có thể inconsistent, ToolState thiếu tool_call_id, constraints thiếu source tracking, và expiration chỉ có field nhưng chưa có cleanup mechanism.
```

Memory state:

```json
{
  "session_id": "session_001",
  "user_goal": "Create a short-term memory design document for an LLM Agent",
  "current_task": "Revise memory schema based on review",
  "conversation_summary": "The user is refining the short-term memory design document. A review identified issues around size constraints, TaskState consistency, missing task statuses, tool state ambiguity, generic temporary facts, missing message metadata, constraint source tracking, serialization, and expiration cleanup.",
  "recent_messages": [
    {
      "message_id": "msg_020",
      "role": "user",
      "content": "đọc review trên và xem cái nào hợp lý thì hãy sửa đi",
      "message_type": "text",
      "parent_message_id": null,
      "tool_call_id": null,
      "created_at": "2026-07-07T06:40:00+00:00"
    },
    {
      "message_id": "msg_021",
      "role": "assistant",
      "content": "Có nhiều điểm hợp lý nên sửa: size constraints, validator, metadata cho tool/message, Constraint model, cleanup expired.",
      "message_type": "text",
      "parent_message_id": "msg_020",
      "tool_call_id": null,
      "created_at": "2026-07-07T06:41:00+00:00"
    }
  ],
  "task_state": {
    "status": "in_progress",
    "status_reason": null,
    "completed_steps": [
      "Reviewed schema feedback",
      "Selected reasonable changes",
      "Updated schema design"
    ],
    "pending_steps": [
      "Update examples to match revised schema",
      "Finalize markdown document"
    ],
    "current_step": "Update examples to match revised schema"
  },
  "tool_state": [],
  "constraints": [
    {
      "text": "All examples must match the revised schema",
      "source": "user",
      "priority": "high",
      "created_at": "2026-07-07T06:42:00+00:00",
      "expires_at": null
    },
    {
      "text": "Avoid over-engineering features that are not required by the story",
      "source": "assistant",
      "priority": "medium",
      "created_at": "2026-07-07T06:42:00+00:00",
      "expires_at": null
    }
  ],
  "temporary_facts": [
    {
      "key": "review_decision",
      "value": "Apply size constraints, consistency validation, metadata tracking, Constraint model, and expiration cleanup; leave change tracking as nice-to-have.",
      "value_type": "text",
      "source": "assistant",
      "created_at": "2026-07-07T06:42:00+00:00",
      "expires_at": null
    }
  ],
  "open_questions": [],
  "decision_log": [
    {
      "decision": "Apply the reasonable schema review items",
      "reason": "The review identifies real risks such as memory bloat, inconsistent task state, ambiguous tool state, and missing expiration cleanup.",
      "created_at": "2026-07-07T06:42:00+00:00"
    },
    {
      "decision": "Do not add change tracking to the core schema",
      "reason": "Change tracking is useful but not required by the current story and can be treated as nice-to-have.",
      "created_at": "2026-07-07T06:43:00+00:00"
    }
  ],
  "last_updated_at": "2026-07-07T06:43:00+00:00"
}
```

---

### 14.5 Sau khi Task hoàn thành

Khi design document đã hoàn thành, memory có thể được đánh dấu là completed.

```json
{
  "session_id": "session_001",
  "user_goal": "Create a short-term memory design document for an LLM Agent",
  "current_task": "Complete docs/short_term_memory_design.md",
  "conversation_summary": "The short-term memory design document has been created and revised based on review. It includes definition, purpose, scope, out-of-scope items, schema, update rules, reset rules, expiration rules, and example memory states.",
  "recent_messages": [],
  "task_state": {
    "status": "completed",
    "status_reason": null,
    "completed_steps": [
      "Defined short-term memory",
      "Defined purpose and scope",
      "Defined out-of-scope items",
      "Compared short-term memory and long-term memory",
      "Provided revised Pydantic-style schema",
      "Added size constraints",
      "Added TaskState consistency validation",
      "Added metadata for message and tool state",
      "Changed constraints to structured Constraint model",
      "Defined update rules",
      "Defined summarization rules",
      "Defined reset rules",
      "Defined expiration rules",
      "Provided example memory states"
    ],
    "pending_steps": [],
    "current_step": null
  },
  "tool_state": [],
  "constraints": [
    {
      "text": "Long-term memory is out of scope",
      "source": "acceptance_criteria",
      "priority": "critical",
      "created_at": "2026-07-07T06:00:00+00:00",
      "expires_at": null
    },
    {
      "text": "Schema includes all fields required by acceptance criteria",
      "source": "acceptance_criteria",
      "priority": "critical",
      "created_at": "2026-07-07T06:00:00+00:00",
      "expires_at": null
    }
  ],
  "temporary_facts": [],
  "open_questions": [],
  "decision_log": [
    {
      "decision": "Complete the story with a revised markdown design document",
      "reason": "The acceptance criteria and definition of done require a design document, schema, and examples.",
      "created_at": "2026-07-07T06:50:00+00:00"
    }
  ],
  "last_updated_at": "2026-07-07T06:50:00+00:00"
}
```

Sau khi hoàn thành, memory có thể expire hoặc được reset khi user bắt đầu một task mới không liên quan.

---

## 15. Đối chiếu với Acceptance Criteria

### AC1: Memory scope is clearly defined

Được cover bởi:

* Section 2: Định nghĩa Short-term Memory
* Section 3: Mục đích
* Section 4: Phạm vi
* Section 5: Ngoài phạm vi
* Section 6: Short-term Memory và Long-term Memory

Tài liệu giải thích rõ purpose, boundary và limitation của short-term memory.

### AC2: Memory fields are defined

Được cover bởi:

* Section 7: Memory Schema
* Section 8: Giải thích các field

Các field bắt buộc đã được bao gồm:

* `session_id`
* `user_goal`
* `current_task`
* `conversation_summary`
* `recent_messages`
* `task_state`
* `tool_state`
* `constraints`
* `temporary_facts`
* `open_questions`
* `decision_log`
* `last_updated_at`

Ngoài ra, schema còn bổ sung metadata và validation để memory an toàn hơn khi implement.

### AC3: Long-term memory is excluded

Được cover bởi:

* Section 5: Ngoài phạm vi
* Section 6: Short-term Memory và Long-term Memory

Tài liệu đã nêu rõ long-term user memory và cross-session personalization nằm ngoài phạm vi.

### AC4: Update and reset rules are defined

Được cover bởi:

* Section 10: Quy tắc cập nhật
* Section 11: Quy tắc Summarization
* Section 12: Quy tắc Reset
* Section 13: Quy tắc Expiration

Tài liệu cũng mô tả khi nào memory được tạo, cập nhật, summarize, expire và reset.

---

## 16. Ghi chú cho Implementation

Story này chỉ yêu cầu thiết kế scope và schema cho short-term memory. Phần implementation có thể được xử lý trong một story riêng.

Các component được khuyến nghị cho implementation sau này:

```text
src/memory/schema.py
src/memory/manager.py
src/memory/store.py
src/memory/summarizer.py
src/memory/serializer.py
```

Trách nhiệm đề xuất:

| Component       | Trách nhiệm                                                                     |
| --------------- | ------------------------------------------------------------------------------- |
| `schema.py`     | Định nghĩa các Pydantic model cho memory state.                                 |
| `manager.py`    | Xử lý logic create, update, summarize, reset, cleanup expired và expire memory. |
| `store.py`      | Lưu và truy xuất short-term memory state.                                       |
| `summarizer.py` | Nén context hội thoại cũ vào `conversation_summary`.                            |
| `serializer.py` | Serialize/deserialize memory state nếu muốn tách logic khỏi model.              |

Nếu team áp dụng strict Single Responsibility Principle, các lifecycle method như `cleanup_expired()` nên được implement trong `MemoryManager` thay vì để trực tiếp trong Pydantic model. Tuy nhiên behavior của các method này vẫn được mô tả trong document để implementation team hiểu expected behavior.

---

## 17. Ghi chú cuối

Short-term memory nên nhỏ gọn, liên quan và tập trung vào task.

Nó nên giúp agent tiếp tục workflow hiện tại, nhưng không được trở thành user profile lâu dài hoặc kho lưu trữ toàn bộ hội thoại.

Nguyên tắc thiết kế chính là:

```text
Store only what is useful for the current session or active workflow.
Forget, summarize, trim, or expire everything else.
```
