# Luồng Short-Term Memory của AI Agent

## 1. Mục tiêu

Tài liệu này mô tả luồng thay đổi của **Short-Term Memory (STM)** trong một AI Agent từ lúc một session mới được bắt đầu cho đến khi user gửi các tin nhắn tiếp theo.

Luồng tập trung vào 3 thời điểm:

1. User bắt đầu một session mới.
2. User gửi tin nhắn đầu tiên.
3. User gửi tin nhắn thứ hai.

Tất cả snapshot STM trong tài liệu này bám theo schema hiện tại:

```text
ShortTermMemory
├── session_id: str
├── user_goal: str | None
├── current_task: CurrentTask | None
├── conversation_summary: ConversationSummary | None
├── recent_messages: list[RecentMessage]
├── task_state: TaskState
├── tool_state: list[ToolState]
├── tool_execution_groups: list[ToolExecutionGroup]
├── constraints: list[Constraint]
├── temporary_facts: list[TemporaryFact]
├── open_questions: list[OpenQuestion]
├── decision_log: list[DecisionLogItem]
└── last_updated_at: datetime
```

---

## 2. Luồng tổng quát

```text
┌──────────────────────────┐
│ User starts new session  │
└────────────┬─────────────┘
             │
             v
┌──────────────────────────────────────────────┐
│ MemoryManager.initialize(session_id)          │
│                                              │
│ Tạo ShortTermMemory mới cho session hiện tại │
└────────────┬─────────────────────────────────┘
             │
             v
┌──────────────────────────────────────────────┐
│ STM after initialization                      │
│                                              │
│ session_id = session_001                      │
│ user_goal = None                              │
│ current_task = None                           │
│ conversation_summary = None                   │
│ recent_messages = []                          │
│ task_state.status = idle                      │
│ tool_state = []                               │
│ tool_execution_groups = []                    │
│ constraints = []                              │
│ temporary_facts = []                          │
│ open_questions = []                           │
│ decision_log = []                             │
└────────────┬─────────────────────────────────┘
             │
             v
┌──────────────────────────┐
│ User sends message 1     │
└────────────┬─────────────┘
             │
             v
┌──────────────────────────────────────────────┐
│ MemoryManager updates STM before reasoning   │
│                                              │
│ - append user message vào recent_messages     │
│ - detect user_goal                            │
│ - create current_task                         │
│ - update task_state = in_progress             │
└────────────┬─────────────────────────────────┘
             │
             v
┌──────────────────────────────────────────────┐
│ Agent reasons and may call tools              │
│                                              │
│ If tool is used:                              │
│ - raw output stays in runtime                 │
│ - ToolState stores input/output summaries     │
│ - useful typed data is promoted into facts    │
└────────────┬─────────────────────────────────┘
             │
             v
┌──────────────────────────────────────────────┐
│ MemoryManager updates STM after response      │
│                                              │
│ - append assistant response                   │
│ - add ToolState                               │
│ - add TemporaryFact if needed                 │
│ - update task_state                           │
│ - update last_updated_at                      │
└────────────┬─────────────────────────────────┘
             │
             v
┌──────────────────────────┐
│ User sends message 2     │
└────────────┬─────────────┘
             │
             v
┌──────────────────────────────────────────────┐
│ Agent reads existing STM                      │
│                                              │
│ - use recent_messages                         │
│ - use temporary_facts                         │
│ - use current_task/task_state                 │
│ - resolve references like "nó", "cái đó"      │
└────────────┬─────────────────────────────────┘
             │
             v
┌──────────────────────────────────────────────┐
│ MemoryManager updates the same STM again      │
│                                              │
│ - append user message 2                       │
│ - extract new facts                           │
│ - update current_task/task_state              │
│ - add decision_log if needed                  │
│ - append assistant response                   │
│ - update last_updated_at                      │
└──────────────────────────────────────────────┘
```

---

## 3. Ví dụ cụ thể

### Message 1

```text
User: "Kiểm tra phòng 505 hiện có bao nhiêu người."
```

Agent gọi tool:

```text
count_people(room="505")
```

Tool raw output:

```json
{
  "room": "505",
  "people_count": 48
}
```

Raw output này nằm trong execution runtime, không nằm trực tiếp trong STM.

### Message 2

```text
User: "Nó có vượt sức chứa 40 người không?"
```

Ở message 2, từ **"nó"** cần được resolve từ STM:

```text
"nó" = phòng 505
room_505_people_count = 48
capacity = 40
```

---

## 4. Step 0 — User bắt đầu session mới

### Event

```text
User clicks New Chat
```

### Processing

```text
1. Agent Orchestrator nhận event New Chat.
2. Hệ thống tạo session_id mới.
3. MemoryManager khởi tạo ShortTermMemory mới.
4. STM bắt đầu với các field rỗng/default.
```

### STM before

```text
Không có STM cho session hiện tại.
```

### STM after

```text
ShortTermMemory
├── session_id: "session_001"
├── user_goal: None
├── current_task: None
├── conversation_summary: None
│
├── recent_messages: []
│
├── task_state:
│   ├── task_id: None
│   ├── status: "idle"
│   ├── status_reason: None
│   ├── completed_steps: []
│   ├── pending_steps: []
│   └── current_step: None
│
├── tool_state: []
├── tool_execution_groups: []
├── constraints: []
├── temporary_facts: []
├── open_questions: []
├── decision_log: []
│
└── last_updated_at: "2026-07-16T09:00:00"
```

### Ý nghĩa

STM đã được tạo cho session mới, nhưng agent chưa có context nào từ user.

---

## 5. Step 1 — User gửi tin nhắn đầu tiên

### Event

```text
User: "Kiểm tra phòng 505 hiện có bao nhiêu người."
```

### Processing

```text
1. MemoryManager đọc STM hiện tại của session.
2. MemoryManager append user message vào recent_messages.
3. MemoryManager xác định user_goal.
4. MemoryManager tạo current_task.
5. task_state chuyển từ idle sang in_progress.
6. Agent gọi tool count_people(room="505").
7. Tool raw output nằm trong runtime.
8. MemoryManager tạo ToolState với input_summary/output_summary.
9. MemoryManager promote people_count = 48 sang TemporaryFact.
10. Agent trả lời user.
11. MemoryManager append assistant response vào recent_messages.
12. task_state chuyển sang completed.
13. MemoryManager update last_updated_at.
```

### Runtime tool output

```json
{
  "room": "505",
  "people_count": 48
}
```

### STM before

```text
ShortTermMemory
├── session_id: "session_001"
├── user_goal: None
├── current_task: None
├── conversation_summary: None
├── recent_messages: []
├── task_state:
│   ├── task_id: None
│   ├── status: "idle"
│   ├── status_reason: None
│   ├── completed_steps: []
│   ├── pending_steps: []
│   └── current_step: None
├── tool_state: []
├── tool_execution_groups: []
├── constraints: []
├── temporary_facts: []
├── open_questions: []
├── decision_log: []
└── last_updated_at: "2026-07-16T09:00:00"
```

### STM after

```text
ShortTermMemory
├── session_id: "session_001"
├── user_goal: "Check people count in room 505"
│
├── current_task:
│   ├── task_id: "task_001"
│   ├── title: "Check people count in room 505"
│   ├── description: None
│   ├── created_at: "2026-07-16T09:00:05"
│   └── updated_at: "2026-07-16T09:00:12"
│
├── conversation_summary: None
│
├── recent_messages:
│   ├── RecentMessage
│   │   ├── message_id: "msg_001"
│   │   ├── role: "user"
│   │   ├── content: "Kiểm tra phòng 505 hiện có bao nhiêu người."
│   │   ├── message_type: "text"
│   │   ├── parent_message_id: None
│   │   ├── tool_call_id: None
│   │   └── created_at: "2026-07-16T09:00:05"
│   │
│   └── RecentMessage
│       ├── message_id: "msg_002"
│       ├── role: "assistant"
│       ├── content: "Phòng 505 hiện có 48 người."
│       ├── message_type: "text"
│       ├── parent_message_id: "msg_001"
│       ├── tool_call_id: None
│       └── created_at: "2026-07-16T09:00:12"
│
├── task_state:
│   ├── task_id: "task_001"
│   ├── status: "completed"
│   ├── status_reason: None
│   ├── completed_steps:
│   │   └── "Count people in room 505"
│   ├── pending_steps: []
│   └── current_step: None
│
├── tool_state:
│   └── ToolState
│       ├── tool_call_id: "tool_001"
│       ├── tool_name: "count_people"
│       ├── status: "success"
│       ├── input_summary: "Count people in room 505."
│       ├── output_summary: "Room 505 currently has 48 people."
│       ├── error_message: None
│       ├── called_at: "2026-07-16T09:00:07"
│       ├── completed_at: "2026-07-16T09:00:09"
│       ├── retry_count: 0
│       ├── related_task_id: "task_001"
│       ├── related_step: "Count people in room 505"
│       ├── execution_group_id: None
│       ├── depends_on: []
│       └── result_consumed: true
│
├── tool_execution_groups: []
├── constraints: []
│
├── temporary_facts:
│   └── TemporaryFact
│       ├── fact_id: "fact_001"
│       ├── key: "room_505_people_count"
│       ├── value: 48
│       ├── value_type: "number"
│       ├── status: "active"
│       ├── source: "tool"
│       ├── source_message_id: None
│       ├── source_tool_call_id: "tool_001"
│       ├── source_question_id: None
│       ├── related_task_id: "task_001"
│       ├── created_at: "2026-07-16T09:00:10"
│       ├── updated_at: None
│       ├── expires_at: None
│       └── supersedes_fact_id: None
│
├── open_questions: []
├── decision_log: []
│
└── last_updated_at: "2026-07-16T09:00:12"
```

---

## 6. Step 2 — User gửi tin nhắn thứ hai

### Event

```text
User: "Nó có vượt sức chứa 40 người không?"
```

### Processing

```text
1. Agent đọc STM hiện tại của session.
2. Agent dùng recent_messages và current_task để resolve "nó" = phòng 505.
3. Agent dùng temporary_facts để lấy room_505_people_count = 48.
4. MemoryManager append user message 2 vào recent_messages.
5. MemoryManager extract fact mới: room_505_capacity = 40.
6. Agent reasoning: 48 > 40.
7. MemoryManager promote result mới: room_505_is_over_capacity = true.
8. MemoryManager ghi DecisionLogItem.
9. Agent trả lời user.
10. MemoryManager append assistant response vào recent_messages.
11. MemoryManager update current_task, task_state và last_updated_at.
```

### STM before

```text
ShortTermMemory
├── session_id: "session_001"
├── user_goal: "Check people count in room 505"
│
├── current_task:
│   ├── task_id: "task_001"
│   ├── title: "Check people count in room 505"
│   ├── description: None
│   ├── created_at: "2026-07-16T09:00:05"
│   └── updated_at: "2026-07-16T09:00:12"
│
├── conversation_summary: None
│
├── recent_messages:
│   ├── RecentMessage
│   │   ├── message_id: "msg_001"
│   │   ├── role: "user"
│   │   ├── content: "Kiểm tra phòng 505 hiện có bao nhiêu người."
│   │   ├── message_type: "text"
│   │   ├── parent_message_id: None
│   │   ├── tool_call_id: None
│   │   └── created_at: "2026-07-16T09:00:05"
│   │
│   └── RecentMessage
│       ├── message_id: "msg_002"
│       ├── role: "assistant"
│       ├── content: "Phòng 505 hiện có 48 người."
│       ├── message_type: "text"
│       ├── parent_message_id: "msg_001"
│       ├── tool_call_id: None
│       └── created_at: "2026-07-16T09:00:12"
│
├── task_state:
│   ├── task_id: "task_001"
│   ├── status: "completed"
│   ├── status_reason: None
│   ├── completed_steps:
│   │   └── "Count people in room 505"
│   ├── pending_steps: []
│   └── current_step: None
│
├── tool_state:
│   └── ToolState
│       ├── tool_call_id: "tool_001"
│       ├── tool_name: "count_people"
│       ├── status: "success"
│       ├── input_summary: "Count people in room 505."
│       ├── output_summary: "Room 505 currently has 48 people."
│       ├── error_message: None
│       ├── called_at: "2026-07-16T09:00:07"
│       ├── completed_at: "2026-07-16T09:00:09"
│       ├── retry_count: 0
│       ├── related_task_id: "task_001"
│       ├── related_step: "Count people in room 505"
│       ├── execution_group_id: None
│       ├── depends_on: []
│       └── result_consumed: true
│
├── tool_execution_groups: []
├── constraints: []
│
├── temporary_facts:
│   └── TemporaryFact
│       ├── fact_id: "fact_001"
│       ├── key: "room_505_people_count"
│       ├── value: 48
│       ├── value_type: "number"
│       ├── status: "active"
│       ├── source: "tool"
│       ├── source_message_id: None
│       ├── source_tool_call_id: "tool_001"
│       ├── source_question_id: None
│       ├── related_task_id: "task_001"
│       ├── created_at: "2026-07-16T09:00:10"
│       ├── updated_at: None
│       ├── expires_at: None
│       └── supersedes_fact_id: None
│
├── open_questions: []
├── decision_log: []
│
└── last_updated_at: "2026-07-16T09:00:12"
```

### STM after

```text
ShortTermMemory
├── session_id: "session_001"
├── user_goal: "Check room 505 occupancy and capacity"
│
├── current_task:
│   ├── task_id: "task_002"
│   ├── title: "Check whether room 505 is over capacity"
│   ├── description: None
│   ├── created_at: "2026-07-16T09:01:00"
│   └── updated_at: "2026-07-16T09:01:05"
│
├── conversation_summary: None
│
├── recent_messages:
│   ├── RecentMessage
│   │   ├── message_id: "msg_001"
│   │   ├── role: "user"
│   │   ├── content: "Kiểm tra phòng 505 hiện có bao nhiêu người."
│   │   ├── message_type: "text"
│   │   ├── parent_message_id: None
│   │   ├── tool_call_id: None
│   │   └── created_at: "2026-07-16T09:00:05"
│   │
│   ├── RecentMessage
│   │   ├── message_id: "msg_002"
│   │   ├── role: "assistant"
│   │   ├── content: "Phòng 505 hiện có 48 người."
│   │   ├── message_type: "text"
│   │   ├── parent_message_id: "msg_001"
│   │   ├── tool_call_id: None
│   │   └── created_at: "2026-07-16T09:00:12"
│   │
│   ├── RecentMessage
│   │   ├── message_id: "msg_003"
│   │   ├── role: "user"
│   │   ├── content: "Nó có vượt sức chứa 40 người không?"
│   │   ├── message_type: "text"
│   │   ├── parent_message_id: "msg_002"
│   │   ├── tool_call_id: None
│   │   └── created_at: "2026-07-16T09:01:00"
│   │
│   └── RecentMessage
│       ├── message_id: "msg_004"
│       ├── role: "assistant"
│       ├── content: "Có. Phòng 505 vượt sức chứa vì có 48 người, trong khi sức chứa là 40 người."
│       ├── message_type: "text"
│       ├── parent_message_id: "msg_003"
│       ├── tool_call_id: None
│       └── created_at: "2026-07-16T09:01:05"
│
├── task_state:
│   ├── task_id: "task_002"
│   ├── status: "completed"
│   ├── status_reason: None
│   ├── completed_steps:
│   │   └── "Compare people count with room capacity"
│   ├── pending_steps: []
│   └── current_step: None
│
├── tool_state:
│   └── ToolState
│       ├── tool_call_id: "tool_001"
│       ├── tool_name: "count_people"
│       ├── status: "success"
│       ├── input_summary: "Count people in room 505."
│       ├── output_summary: "Room 505 currently has 48 people."
│       ├── error_message: None
│       ├── called_at: "2026-07-16T09:00:07"
│       ├── completed_at: "2026-07-16T09:00:09"
│       ├── retry_count: 0
│       ├── related_task_id: "task_001"
│       ├── related_step: "Count people in room 505"
│       ├── execution_group_id: None
│       ├── depends_on: []
│       └── result_consumed: true
│
├── tool_execution_groups: []
├── constraints: []
│
├── temporary_facts:
│   ├── TemporaryFact
│   │   ├── fact_id: "fact_001"
│   │   ├── key: "room_505_people_count"
│   │   ├── value: 48
│   │   ├── value_type: "number"
│   │   ├── status: "active"
│   │   ├── source: "tool"
│   │   ├── source_message_id: None
│   │   ├── source_tool_call_id: "tool_001"
│   │   ├── source_question_id: None
│   │   ├── related_task_id: "task_001"
│   │   ├── created_at: "2026-07-16T09:00:10"
│   │   ├── updated_at: None
│   │   ├── expires_at: None
│   │   └── supersedes_fact_id: None
│   │
│   ├── TemporaryFact
│   │   ├── fact_id: "fact_002"
│   │   ├── key: "room_505_capacity"
│   │   ├── value: 40
│   │   ├── value_type: "number"
│   │   ├── status: "active"
│   │   ├── source: "user"
│   │   ├── source_message_id: "msg_003"
│   │   ├── source_tool_call_id: None
│   │   ├── source_question_id: None
│   │   ├── related_task_id: "task_002"
│   │   ├── created_at: "2026-07-16T09:01:01"
│   │   ├── updated_at: None
│   │   ├── expires_at: None
│   │   └── supersedes_fact_id: None
│   │
│   └── TemporaryFact
│       ├── fact_id: "fact_003"
│       ├── key: "room_505_is_over_capacity"
│       ├── value: true
│       ├── value_type: "boolean"
│       ├── status: "active"
│       ├── source: "agent_inferred"
│       ├── source_message_id: None
│       ├── source_tool_call_id: None
│       ├── source_question_id: None
│       ├── related_task_id: "task_002"
│       ├── created_at: "2026-07-16T09:01:03"
│       ├── updated_at: None
│       ├── expires_at: None
│       └── supersedes_fact_id: None
│
├── open_questions: []
│
├── decision_log:
│   └── DecisionLogItem
│       ├── decision_id: "decision_001"
│       ├── decision: "Room 505 is over capacity."
│       ├── reason: "people_count = 48 is greater than capacity = 40."
│       ├── source_message_id: "msg_004"
│       ├── source_tool_call_id: None
│       ├── source_question_id: None
│       ├── related_task_id: "task_002"
│       └── created_at: "2026-07-16T09:01:05"
│
└── last_updated_at: "2026-07-16T09:01:05"
```

---

## 7. Tóm tắt sự thay đổi của STM

| Step | Event | STM before | STM after |
|---|---|---|---|
| 0 | User starts new session | Không có STM | STM mới được tạo với các field rỗng/default |
| 1 | User sends first message | STM rỗng | STM có user message, assistant message, current_task, task_state, ToolState, TemporaryFact |
| 2 | User sends second message | STM có context từ message 1 | STM được đọc lại để resolve context, sau đó thêm message mới, facts mới, decision mới |

---

## 8. Kết luận

Short-Term Memory được khởi tạo khi một session mới bắt đầu.

Ở message đầu tiên, STM chuyển từ trạng thái rỗng sang có context ban đầu như:

```text
recent_messages
current_task
task_state
tool_state
temporary_facts
```

Ở message thứ hai, agent không tạo STM mới. Agent đọc lại STM hiện tại để hiểu context trước đó, ví dụ resolve từ **"nó"** thành **"phòng 505"**, sau đó MemoryManager tiếp tục cập nhật cùng một STM object bằng message mới, facts mới, decision mới và response mới.

Tóm lại:

```text
New session creates STM.
First message populates STM.
Second message reuses and updates the same STM.
```