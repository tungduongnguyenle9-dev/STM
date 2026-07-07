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

---

## 4. Phạm vi

Short-term memory chỉ nên lưu các thông tin tạm thời, liên quan đến task trong session hiện tại hoặc workflow đang hoạt động.

### Trong phạm vi

Các loại thông tin sau có thể được lưu trong short-term memory:

| Loại thông tin         | Mô tả                                                                           |
| ---------------------- | ------------------------------------------------------------------------------- |
| `session_id`           | Định danh duy nhất của session hiện tại.                                        |
| `user_goal`            | Mục tiêu cấp cao hiện tại của user.                                             |
| `current_task`         | Task cụ thể mà agent đang xử lý.                                                |
| `conversation_summary` | Tóm tắt ngắn gọn các ngữ cảnh hội thoại quan trọng.                             |
| `recent_messages`      | Danh sách giới hạn các message gần đây cần cho ngữ cảnh cục bộ.                 |
| `task_state`           | Trạng thái tiến độ task, gồm status, completed steps và pending steps.          |
| `tool_state`           | Các tool call gần đây và kết quả quan trọng cần cho workflow hiện tại.          |
| `constraints`          | Các giới hạn, rule, preference hoặc requirement đang áp dụng cho task hiện tại. |
| `temporary_facts`      | Các fact chỉ liên quan trong session hoặc workflow hiện tại.                    |
| `open_questions`       | Các câu hỏi vẫn cần user làm rõ.                                                |
| `decision_log`         | Các quyết định quan trọng được đưa ra trong cuộc hội thoại hiện tại.            |
| `last_updated_at`      | Thời điểm memory được cập nhật lần gần nhất.                                    |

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

Ví dụ các thông tin không nên lưu trong short-term memory:

```text
User muốn tất cả câu trả lời trong tương lai phải ngắn gọn.
User thường dùng Python.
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
| Hành vi reset         | Reset khi task/session kết thúc               | Tồn tại cho đến khi được cập nhật hoặc xóa |
| Ví dụ                 | "User đang thiết kế memory schema"            | "User thích ví dụ bằng Python"             |
| Thuộc scope story này | Có                                            | Không                                      |

Story này chỉ bao gồm short-term memory. Long-term memory được loại trừ rõ ràng.

---

## 7. Memory Schema

Short-term memory schema must include all fields required by the acceptance criteria.

The schema below is represented in Pydantic-style format to make the design implementation-ready.
It also includes basic size constraints, state consistency validation, metadata tracking, and expiration support to prevent memory bloat and inconsistent memory state.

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


MemoryValue = (
    str
    | int
    | float
    | bool
    | list[str | int | float | bool]
    | dict[str, str | int | float | bool]
)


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
        value = info.data.get("value")

        if value_type == FactValueType.TEXT and not isinstance(value, str):
            raise ValueError("value_type text requires value to be str")

        if value_type == FactValueType.NUMBER and not isinstance(value, (int, float)):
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


---

## 8. Giải thích các field

| Field                  | Type                    | Mô tả                                                                 |
| ---------------------- | ----------------------- | --------------------------------------------------------------------- |
| `session_id`           | `str`                   | Định danh duy nhất cho session hiện tại.                              |
| `user_goal`            | `str \| None`           | Mục tiêu cấp cao hiện tại của user.                                   |
| `current_task`         | `str \| None`           | Task cụ thể agent đang xử lý.                                         |
| `conversation_summary` | `str \| None`           | Tóm tắt ngắn gọn các ngữ cảnh hội thoại liên quan.                    |
| `recent_messages`      | `list[RecentMessage]`   | Các message gần đây cần thiết cho ngữ cảnh ngắn hạn.                  |
| `task_state`           | `TaskState`             | Trạng thái tiến độ có cấu trúc của task hiện tại.                     |
| `tool_state`           | `list[ToolState]`       | Các tool call gần đây và kết quả đã được tóm tắt.                     |
| `constraints`          | `list[str]`             | Các rule, requirement hoặc limitation đang áp dụng cho task hiện tại. |
| `temporary_facts`      | `list[TemporaryFact]`   | Các fact cấp session chỉ liên quan đến workflow hiện tại.             |
| `open_questions`       | `list[str]`             | Các câu hỏi vẫn cần được làm rõ.                                      |
| `decision_log`         | `list[DecisionLogItem]` | Các quyết định quan trọng được đưa ra trong session.                  |
| `last_updated_at`      | `datetime`              | Thời điểm memory được cập nhật lần gần nhất.                          |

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
    "Long-term memory is out of scope",
    "Schema must include all fields from the acceptance criteria"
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
    "completed_steps": [],
    "pending_steps": [],
    "current_step": null
  },
  "tool_state": [],
  "constraints": [],
  "temporary_facts": [],
  "open_questions": [],
  "decision_log": [],
  "last_updated_at": "2026-07-07T13:00:00+07:00"
}
```

### 10.2 Cập nhật User Goal

Cập nhật `user_goal` khi:

1. User nêu rõ một mục tiêu mới.
2. User thay đổi mục tiêu của workflow hiện tại.
3. Mục tiêu hiện tại trở nên cụ thể hơn sau khi được làm rõ.

Ví dụ:

```text
User: "I want to design short-term memory for an LLM Agent."
```

Memory được cập nhật:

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

Cập nhật `recent_messages` sau mỗi message quan trọng từ user hoặc assistant.

Quy tắc:

1. Chỉ giữ một số lượng giới hạn các message gần đây.
2. Xóa các message không còn liên quan.
3. Không lưu toàn bộ raw conversation mãi mãi.
4. Ưu tiên summarization khi danh sách message trở nên quá dài.

Giới hạn mặc định được khuyến nghị:

```text
Keep the latest 5 to 10 relevant messages.
```

### 10.6 Cập nhật Task State

Cập nhật `task_state` khi:

1. Một step mới bắt đầu.
2. Một step được hoàn thành.
3. Task bị blocked.
4. Task được hoàn thành.
5. Task bị cancel.

Ví dụ:

```json
{
  "task_state": {
    "status": "in_progress",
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

### 10.7 Cập nhật Tool State

Cập nhật `tool_state` khi:

1. Agent gọi tool.
2. Tool trả về kết quả quan trọng.
3. Tool bị lỗi và lỗi đó ảnh hưởng đến task hiện tại.
4. Kết quả tool cần được tham chiếu lại trong workflow.

Tool state nên lưu input và output ở dạng summary, không nhất thiết lưu toàn bộ raw payload.

Ví dụ:

```json
{
  "tool_name": "file_search",
  "status": "success",
  "input_summary": "Search for existing memory design docs",
  "output_summary": "No existing design document was found",
  "error_message": null,
  "called_at": "2026-07-07T13:10:00+07:00"
}
```

### 10.8 Cập nhật Constraints

Cập nhật `constraints` khi:

1. User đưa ra requirement.
2. User đưa ra limitation.
3. Acceptance criteria định nghĩa một rule bắt buộc.
4. Agent xác định được một boundary cần tuân thủ.

Ví dụ:

```json
{
  "constraints": [
    "Long-term memory must be excluded",
    "The schema must include session_id, user_goal, current_task, conversation_summary, recent_messages, task_state, tool_state, constraints, temporary_facts, open_questions, decision_log, and last_updated_at"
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
  "source": "user",
  "created_at": "2026-07-07T13:05:00+07:00",
  "expires_at": null
}
```

### 10.10 Cập nhật Open Questions

Cập nhật `open_questions` khi:

1. Agent cần clarification.
2. User chưa trả lời một câu hỏi quan trọng.
3. Task bị blocked do thiếu thông tin.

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
  "created_at": "2026-07-07T13:20:00+07:00"
}
```

---

## 11. Quy tắc Summarization

Memory nên được summarize khi:

1. `recent_messages` trở nên quá dài.
2. Cuộc hội thoại vượt quá context budget.
3. Nhiều message cũ có thể được thay bằng một summary ngắn gọn.
4. Task state đã đủ rõ để tóm tắt phần thảo luận đã hoàn thành.
5. Tool result quá lớn và chỉ cần giữ lại kết luận.

Summarization nên giữ lại:

1. User goal.
2. Current task.
3. Các constraint quan trọng.
4. Các bước đã hoàn thành.
5. Các bước pending.
6. Các câu hỏi còn mở.
7. Các quyết định quan trọng.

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
    "completed_steps": [],
    "pending_steps": [],
    "current_step": null
  },
  "tool_state": [],
  "constraints": [],
  "temporary_facts": [],
  "open_questions": [],
  "decision_log": [],
  "last_updated_at": "2026-07-07T14:00:00+07:00"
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
5. Tool result trở nên stale.
6. Memory không được cập nhật trong một khoảng thời gian được cấu hình.

TTL mặc định được khuyến nghị:

```text
Short-term memory TTL: current session or active workflow
Temporary fact TTL: configurable based on fact type
Tool state TTL: keep only while relevant to current task
```

Ví dụ:

```json
{
  "key": "selected_schema_format",
  "value": "Pydantic-style schema",
  "source": "user",
  "created_at": "2026-07-07T13:15:00+07:00",
  "expires_at": "2026-07-07T15:15:00+07:00"
}
```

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
    "completed_steps": [],
    "pending_steps": [],
    "current_step": null
  },
  "tool_state": [],
  "constraints": [],
  "temporary_facts": [],
  "open_questions": [],
  "decision_log": [],
  "last_updated_at": "2026-07-07T13:00:00+07:00"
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
      "role": "user",
      "content": "Define the scope and data schema for the LLM Agent short-term memory.",
      "created_at": "2026-07-07T13:01:00+07:00"
    }
  ],
  "task_state": {
    "status": "in_progress",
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
    "current_step": "Analyze story requirements"
  },
  "tool_state": [],
  "constraints": [
    "Short-term memory must be clearly distinguished from long-term memory",
    "Long-term user memory and cross-session personalization are out of scope",
    "Schema must include all fields listed in the acceptance criteria"
  ],
  "temporary_facts": [
    {
      "key": "story_title",
      "value": "Define Short-term Memory Scope and Schema",
      "source": "user",
      "created_at": "2026-07-07T13:01:00+07:00",
      "expires_at": null
    }
  ],
  "open_questions": [],
  "decision_log": [],
  "last_updated_at": "2026-07-07T13:01:00+07:00"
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
      "role": "user",
      "content": "vậy là bài này chỉ đi viết file md thôi à",
      "created_at": "2026-07-07T13:20:00+07:00"
    },
    {
      "role": "assistant",
      "content": "Đúng, về bản chất bài này chủ yếu là viết file .md design document...",
      "created_at": "2026-07-07T13:21:00+07:00"
    },
    {
      "role": "user",
      "content": "viết full file này đi t xem nào docs/short_term_memory_design.md",
      "created_at": "2026-07-07T13:25:00+07:00"
    }
  ],
  "task_state": {
    "status": "in_progress",
    "completed_steps": [
      "Confirmed that the story is mainly a design document task",
      "Confirmed that code implementation is optional",
      "Defined required document structure"
    ],
    "pending_steps": [
      "Write the full markdown design document",
      "Review the document against acceptance criteria"
    ],
    "current_step": "Write design document"
  },
  "tool_state": [],
  "constraints": [
    "The document must clearly define short-term memory scope",
    "The document must include all required schema fields",
    "The document must explicitly exclude long-term memory",
    "The document must define update, reset, summarization, expiration rules",
    "The document must include example memory states"
  ],
  "temporary_facts": [
    {
      "key": "target_file",
      "value": "docs/short_term_memory_design.md",
      "source": "user",
      "created_at": "2026-07-07T13:25:00+07:00",
      "expires_at": null
    },
    {
      "key": "schema_format",
      "value": "Pydantic-style schema inside markdown document",
      "source": "assistant",
      "created_at": "2026-07-07T13:26:00+07:00",
      "expires_at": null
    }
  ],
  "open_questions": [],
  "decision_log": [
    {
      "decision": "Use a markdown design document as the main deliverable",
      "reason": "The Jira story focuses on scope and schema design, not implementation",
      "created_at": "2026-07-07T13:21:00+07:00"
    },
    {
      "decision": "Use Pydantic-style schema in the document",
      "reason": "It is implementation-ready for a Python-based agent system",
      "created_at": "2026-07-07T13:26:00+07:00"
    }
  ],
  "last_updated_at": "2026-07-07T13:26:00+07:00"
}
```

---

### 14.4 Sau khi Task hoàn thành

Khi design document đã hoàn thành, memory có thể được đánh dấu là completed.

```json
{
  "session_id": "session_001",
  "user_goal": "Create a short-term memory design document for an LLM Agent",
  "current_task": "Complete docs/short_term_memory_design.md",
  "conversation_summary": "The short-term memory design document has been created. It includes definition, purpose, scope, out-of-scope items, schema, update rules, reset rules, expiration rules, and example memory states.",
  "recent_messages": [],
  "task_state": {
    "status": "completed",
    "completed_steps": [
      "Defined short-term memory",
      "Defined purpose and scope",
      "Defined out-of-scope items",
      "Compared short-term memory and long-term memory",
      "Provided Pydantic-style schema",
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
    "Long-term memory is out of scope",
    "Schema includes all fields required by acceptance criteria"
  ],
  "temporary_facts": [],
  "open_questions": [],
  "decision_log": [
    {
      "decision": "Complete the story with a markdown design document",
      "reason": "The acceptance criteria and definition of done require a design document, schema, and examples",
      "created_at": "2026-07-07T13:50:00+07:00"
    }
  ],
  "last_updated_at": "2026-07-07T13:50:00+07:00"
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

---

## 16. Ghi chú cho Implementation

Story này chỉ yêu cầu thiết kế scope và schema cho short-term memory. Phần implementation có thể được xử lý trong một story riêng.

Các component được khuyến nghị cho implementation sau này:

```text
src/memory/schema.py
src/memory/manager.py
src/memory/store.py
src/memory/summarizer.py
```

Trách nhiệm đề xuất:

| Component       | Trách nhiệm                                                    |
| --------------- | -------------------------------------------------------------- |
| `schema.py`     | Định nghĩa các Pydantic model cho memory state.                |
| `manager.py`    | Xử lý logic create, update, summarize, reset và expire memory. |
| `store.py`      | Lưu và truy xuất short-term memory state.                      |
| `summarizer.py` | Nén context hội thoại cũ vào `conversation_summary`.           |

Schema trong tài liệu này có thể được dùng làm điểm bắt đầu cho `src/memory/schema.py` trong story implementation sau này.

---

## 17. Ghi chú cuối

Short-term memory nên nhỏ gọn, liên quan và tập trung vào task.

Nó nên giúp agent tiếp tục workflow hiện tại, nhưng không được trở thành user profile lâu dài hoặc kho lưu trữ toàn bộ hội thoại.

Nguyên tắc thiết kế chính là:

```text
Store only what is useful for the current session or active workflow.
Forget or summarize everything else.
```
