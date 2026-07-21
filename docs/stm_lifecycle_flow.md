# Short-term Memory Lifecycle

## 1. Overall Lifecycle

Luồng dưới đây mô tả toàn bộ vòng đời của **Short-term Memory (STM)** trong một session, từ lúc session được khởi tạo đến khi agent xử lý hai lượt hội thoại đầu tiên.

Mỗi lượt hội thoại đều tuân theo cùng một pipeline:

*_1. **MemoryManager cập nhật STM trước khi reasoning (Pre-reasoning).**
2. **Agent đọc STM hiện tại để suy luận và thực thi tool (nếu cần).**
3. **MemoryManager cập nhật S_*TM sau khi agent hoàn thành (Post-response).**

Điều này đảm bảo STM luôn phản ánh đúng trạng thái mới nhất của cuộc hội thoại trước khi agent bắt đầu reasoning.

```text
┌──────────────────────────┐
│ User starts new session  │
└────────────┬─────────────┘
             │
             ▼
┌──────────────────────────────────────────────┐
│ MemoryManager.initialize(session_id)         │
│                                              │
│ Create a new ShortTermMemory                 │
└────────────┬─────────────────────────────────┘
             │
             ▼
┌──────────────────────────────────────────────┐
│ STM after initialization                     │
│                                              │
│ session_id                                   │
│ user_goal = None                             │
│ current_task = None                          │
│ conversation_summary = None                  │
│ recent_messages = []                         │
│ task_state = idle                            │
│ tool_state = []                              │
│ tool_execution_groups = []                   │
│ constraints = []                             │
│ temporary_facts = []                         │
│ open_questions = []                          │
│ decision_log = []                            │
│ last_updated_at                              │
└────────────┬─────────────────────────────────┘
             │
             ▼
┌──────────────────────────┐
│ User sends Message 1     │
└────────────┬─────────────┘
             │
             ▼
┌──────────────────────────────────────────────┐
│ MemoryManager updates STM (Pre-reasoning)    │
│                                              │
│ • append user message                        │
│ • update user_goal if needed                 │
│ • create/update current_task                 │
│ • update task_state                          │
│ • update last_updated_at                     │
└────────────┬─────────────────────────────────┘
             │
             ▼
┌──────────────────────────────────────────────┐
│ Agent reasoning & tool execution             │
│                                              │
│ • read current STM                           │
│ • call tools if needed                       │
│ • raw tool outputs stay in runtime           │
│ • derive information for memory update       │
└────────────┬─────────────────────────────────┘
             │
             ▼
┌──────────────────────────────────────────────┐
│ MemoryManager updates STM (Post-response)    │
│                                              │
│ • append assistant response                  │
│ • add/update ToolState                       │
│ • add/update ToolExecutionGroup              │
│ • add/update TemporaryFacts                  │
│ • add/update Constraints                     │
│ • add/update OpenQuestions                   │
│ • add/update DecisionLog                     │
│ • update task_state                          │
│ • update last_updated_at                     │
└────────────┬─────────────────────────────────┘
             │
             ▼
┌──────────────────────────────────────────────┐
│ STM after processing Message 1               │
└────────────┬─────────────────────────────────┘
             │
             ▼
┌──────────────────────────┐
│ User sends Message 2     │
└────────────┬─────────────┘
             │
             ▼
┌──────────────────────────────────────────────┐
│ MemoryManager updates STM (Pre-reasoning)    │
│                                              │
│ • append user message                        │
│ • update current_task if needed              │
│ • update task_state                          │
│ • update last_updated_at                     │
└────────────┬─────────────────────────────────┘
             │
             ▼
┌──────────────────────────────────────────────┐
│ Agent reasoning & tool execution             │
│                                              │
│ • read updated STM                           │
│ • resolve references                         │
│ • call tools if needed                       │
│ • derive new information                     │
└────────────┬─────────────────────────────────┘
             │
             ▼
┌──────────────────────────────────────────────┐
│ MemoryManager updates STM (Post-response)    │
│                                              │
│ • append assistant response                  │
│ • update ToolState                           │
│ • update ToolExecutionGroup                  │
│ • update TemporaryFacts                      │
│ • update Constraints                         │
│ • update OpenQuestions                       │
│ • update DecisionLog                         │
│ • update task_state                          │
│ • update last_updated_at                     │
└────────────┬─────────────────────────────────┘
             │
             ▼
┌──────────────────────────────────────────────┐
│ STM after processing Message 2               │
└──────────────────────────────────────────────┘
```

### Key observations

- STM được khởi tạo một lần khi session bắt đầu.
- Mỗi user message đều trải qua hai lần cập nhật STM:
  - **Pre-reasoning Update:** cập nhật các thông tin cần thiết trước khi Agent suy luận.
  - **Post-response Update:** lưu lại kết quả reasoning và trạng thái mới sau khi Agent hoàn thành.
- Agent luôn đọc **STM đã được cập nhật mới nhất**, thay vì đọc trực tiếp conversation history.
- Raw tool input/output chỉ tồn tại trong runtime; STM chỉ lưu các thông tin đã được chắt lọc và có giá trị cho reasoning ở các lượt hội thoại tiếp theo.

# Ví dụ minh họa luồng Short-Term Memory (STM) trong AI Agent

Tài liệu này trình bày ví dụ thực tế có độ phức tạp cao minh họa quá trình khởi tạo và cập nhật Short-Term Memory qua 2 lượt hội thoại (Message 1 & Message 2) theo luồng cập nhật 2 giai đoạn: **Pre-reasoning** và **Post-response**.

---

## 1. Tóm tắt kịch bản (Du lịch Nhật Bản)

* **Message 1**: User yêu cầu lên lịch trình 6 ngày đi Nhật từ Hà Nội cho 2 người, ngân sách tối đa 60 triệu VNĐ, tra cứu vé máy bay và khách sạn khu Shibuya.
* **Message 2**: User yêu cầu hạ ngân sách xuống 50 triệu VNĐ, đổi khách sạn sang khu Asakusa cho rẻ hơn và hỏi có cần mua thẻ JR Pass không.

---

## 2. Chi tiết các Bước (Steps) & Snapshots Memory

### Step 0 — Khởi tạo Session mới

#### Event
```text
User clicks New Chat
```

Processing
Plaintext

```
1. Agent Orchestrator nhận event New Chat.
2. Hệ thống tạo session_id mới ("session_japan_2026").
3. MemoryManager.initialize(session_id) khởi tạo ShortTermMemory mới.
4. STM bắt đầu với các field rỗng/default.
```

STM Snapshot (After Initialization)
Plaintext

```
ShortTermMemory
├── session_id: "session_japan_2026"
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
└── last_updated_at: "2026-07-21T16:00:00Z"
```

Step 1 — User gửi tin nhắn đầu tiên
Event
Plaintext

```
User: "Lên giúp mình lịch trình đi Nhật 6 ngày từ Hà Nội vào giữa tháng 4/2026 cho 2 người. Ngân sách tối đa 60 triệu VNĐ tổng cộng. Kiểm tra vé máy bay và phòng khách sạn khu Shibuya giúp mình luôn."
```

Processing Flow
Plaintext

```
1. MemoryManager updates STM (Pre-reasoning):
   • Append user message (msg_001) vào recent_messages.
   • Set user_goal = "Plan a 6-day Japan trip from Hanoi for 2 people in mid-April 2026 with budget constraints".
   • Create current_task (task_001).
   • Add active Constraint (const_001: budget <= 60,000,000 VND).
   • Update task_state: status = "in_progress", current_step = "Search flights and Shibuya hotels".
   • Update last_updated_at.

2. Agent reasoning & tool execution:
   • Read updated STM.
   • Phát hiện 2 tác vụ tra cứu độc lập -> Tạo ToolExecutionGroup ("group_001") để gọi song song 2 tools:
     - tool_001: search_flights(origin="HAN", destination="TYO", date="2026-04-15", pax=2)
     - tool_002: search_hotels(location="Shibuya, Tokyo", checkin="2026-04-15", checkout="2026-04-21", room=1)
   • Raw outputs nằm trong execution runtime:
     - Flights: Vietjet Air khứ hồi = 22,000,000 VND / 2 pax.
     - Hotels: Hotel Wing Shibuya = 18,000,000 VND / 5 nights.
   • Agent suy luận: Chi phí cố định = 40,000,000 VND. Ngân sách còn lại = 20,000,000 VND.

3. MemoryManager updates STM (Post-response):
   • Add ToolState cho tool_001 và tool_002 (dùng input_summary và output_summary).
   • Update group_001 status = "success".
   • Add TemporaryFacts: total_passengers=2, flight_total_cost_vnd=22000000, selected_hotel_area="Shibuya".
   • Add OpenQuestion (q_001): "Do you want to allocate 2 days to visit Kyoto via Shinkansen?".
   • Append assistant response (msg_002) vào recent_messages.
   • Update task_state: status = "waiting", status_reason = "Waiting for user decision on Kyoto trip extension".
   • Update last_updated_at.
```

STM Snapshot (Post-Response Message 1)
Plaintext

```
ShortTermMemory
├── session_id: "session_japan_2026"
├── user_goal: "Plan a 6-day Japan trip from Hanoi for 2 people in mid-April 2026 with budget constraints"
│
├── current_task:
│   ├── task_id: "task_001"
│   ├── title: "Initial Japan trip cost estimation and itinerary outline"
│   ├── description: "Search flight and Shibuya hotel options, evaluate 60M VND budget sufficiency."
│   ├── created_at: "2026-07-21T16:00:05Z"
│   └── updated_at: "2026-07-21T16:00:20Z"
│
├── conversation_summary: None
│
├── recent_messages:
│   ├── RecentMessage
│   │   ├── message_id: "msg_001"
│   │   ├── role: "user"
│   │   ├── content: "Lên giúp mình lịch trình đi Nhật 6 ngày từ Hà Nội vào giữa tháng 4/2026 cho 2 người. Ngân sách tối đa 60 triệu VNĐ tổng cộng. Kiểm tra vé máy bay và phòng khách sạn khu Shibuya giúp mình luôn."
│   │   ├── message_type: "text"
│   │   ├── parent_message_id: None
│   │   ├── tool_call_id: None
│   │   └── created_at: "2026-07-21T16:00:05Z"
│   │
│   └── RecentMessage
│       ├── message_id: "msg_002"
│       ├── role: "assistant"
│       ├── content: "Dựa trên yêu cầu của bạn, mình đã tra cứu chi phí ước tính cho 2 người (15/04 - 21/04/2026):\n1. Vé máy bay khứ hồi (HAN-NRT): 22.000.000 VNĐ.\n2. Khách sạn khu Shibuya (5 đêm): 18.000.000 VNĐ.\nTổng cố định: 40.000.000 VNĐ. Bạn còn khoảng 20.000.000 VNĐ cho ăn uống và di chuyển.\n\nBạn có muốn dành 2 ngày di chuyển bằng tàu Shinkansen sang Kyoto ngắm hoa anh đào không?"
│       ├── message_type: "text"
│       ├── parent_message_id: "msg_001"
│       ├── tool_call_id: None
│       └── created_at: "2026-07-21T16:00:20Z"
│
├── task_state:
│   ├── task_id: "task_001"
│   ├── status: "waiting"
│   ├── status_reason: "Waiting for user decision on Kyoto trip extension"
│   ├── completed_steps:
│   │   ├── "Search round-trip flight HAN-TYO"
│   │   └── "Search Shibuya hotel accommodation"
│   ├── pending_steps:
│   │   └── "Confirm inter-city transportation and day-by-day itinerary"
│   └── current_step: None
│
├── tool_state:
│   ├── ToolState
│   │   ├── tool_call_id: "tool_001"
│   │   ├── tool_name: "search_flights"
│   │   ├── status: "success"
│   │   ├── input_summary: "Search round-trip flight Hanoi to Tokyo for 2 pax in mid-April 2026"
│   │   ├── output_summary: "Lowest round-trip fare is 22M VND for 2 passengers via Vietjet Air."
│   │   ├── error_message: None
│   │   ├── called_at: "2026-07-21T16:00:08Z"
│   │   ├── completed_at: "2026-07-21T16:00:12Z"
│   │   ├── retry_count: 0
│   │   ├── related_task_id: "task_001"
│   │   ├── related_step: "Search round-trip flight HAN-TYO"
│   │   ├── execution_group_id: "group_001"
│   │   ├── depends_on: []
│   │   └── result_consumed: true
│   │
│   └── ToolState
│       ├── tool_call_id: "tool_002"
│       ├── tool_name: "search_hotels"
│       ├── status: "success"
│       ├── input_summary: "Search 5 nights hotel in Shibuya for 2 pax"
│       ├── output_summary: "Hotel Wing Shibuya costs 18M VND for 5 nights."
│       ├── error_message: None
│       ├── called_at: "2026-07-21T16:00:08Z"
│       ├── completed_at: "2026-07-21T16:00:15Z"
│       ├── retry_count: 0
│       ├── related_task_id: "task_001"
│       ├── related_step: "Search Shibuya hotel accommodation"
│       ├── execution_group_id: "group_001"
│       ├── depends_on: []
│       └── result_consumed: true
│
├── tool_execution_groups:
│   └── ToolExecutionGroup
│       ├── execution_group_id: "group_001"
│       ├── related_task_id: "task_001"
│       ├── related_step: "Search flight and hotel options"
│       ├── tool_call_ids: ["tool_001", "tool_002"]
│       ├── status: "success"
│       ├── started_at: "2026-07-21T16:00:08Z"
│       └── completed_at: "2026-07-21T16:00:15Z"
│
├── constraints:
│   └── Constraint
│       ├── constraint_id: "const_001"
│       ├── text: "Total trip budget for 2 people must not exceed 60,000,000 VND"
│       ├── source: "user"
│       ├── priority: "high"
│       ├── scope: "session"
│       ├── status: "active"
│       ├── source_message_id: "msg_001"
│       ├── source_tool_call_id: None
│       ├── source_question_id: None
│       ├── related_task_id: "task_001"
│       ├── related_step: None
│       ├── created_at: "2026-07-21T16:00:05Z"
│       ├── updated_at: None
│       ├── expires_at: None
│       └── supersedes_constraint_id: None
│
├── temporary_facts:
│   ├── TemporaryFact
│   │   ├── fact_id: "fact_001"
│   │   ├── key: "total_passengers"
│   │   ├── value: 2
│   │   ├── value_type: "number"
│   │   ├── status: "active"
│   │   ├── source: "user"
│   │   ├── source_message_id: "msg_001"
│   │   └── related_task_id: "task_001"
│   │
│   ├── TemporaryFact
│   │   ├── fact_id: "fact_002"
│   │   ├── key: "flight_total_cost_vnd"
│   │   ├── value: 22000000
│   │   ├── value_type: "number"
│   │   ├── status: "active"
│   │   ├── source: "tool"
│   │   ├── source_tool_call_id: "tool_001"
│   │   └── related_task_id: "task_001"
│   │
│   └── TemporaryFact
│       ├── fact_id: "fact_003"
│       ├── key: "selected_hotel_area"
│       ├── value: "Shibuya"
│       ├── value_type: "text"
│       ├── status: "active"
│       ├── source: "tool"
│       ├── source_tool_call_id: "tool_002"
│       └── related_task_id: "task_001"
│
├── open_questions:
│   └── OpenQuestion
│       ├── question_id: "q_001"
│       ├── question: "Do you want to allocate 2 days to visit Kyoto via Shinkansen?"
│       ├── status: "open"
│       ├── answer: None
│       ├── asked_at: "2026-07-21T16:00:20Z"
│       ├── answered_at: None
│       ├── asked_in_message_id: "msg_002"
│       ├── answered_by_message_id: None
│       ├── related_task_id: "task_001"
│       ├── priority: "medium"
│       └── expires_at: None
│
├── decision_log: []
│
└── last_updated_at: "2026-07-21T16:00:20Z"
```

Step 2 — User gửi tin nhắn thứ hai
Event
Plaintext

```
User: "40 triệu cho vé và khách sạn hơi cao. Đổi sang khách sạn ở Asakusa cho rẻ hơn, với lại đổi ngân sách tối đa thành 50 triệu thôi nhé. Có cần mua thẻ JR Pass không?"
```

Processing Flow
Plaintext

```
1. MemoryManager updates STM (Pre-reasoning):
   • Append user message (msg_003) vào recent_messages.
   • Xử lý xung đột Constraint:
     - Mark const_001 (60 triệu) -> status = "superseded".
     - Thêm const_002 (50 triệu) -> status = "active", supersedes_constraint_id = "const_001".
   • Update current_task & task_state: status = "in_progress", current_step = "Re-search accommodation in Asakusa".
   • Update last_updated_at = "2026-07-21T16:01:00Z".

2. Agent reasoning & tool execution:
   • Read updated STM (đọc snapshot Pre-reasoning dưới đây).
   • Giải mã ngữ cảnh & câu hỏi:
     - Nhận diện yêu cầu đổi khách sạn Asakusa & đổi ngân sách 50M.
     - Trả lời ngầm cho OpenQuestion (q_001): User tập trung ở Tokyo tiết kiệm chi phí, không đi Kyoto.
   • Call tools:
     - tool_003: search_hotels(location="Asakusa", nights=5) -> Output: Asakusa Hotel Kaminarimon = 11,000,000 VND / 5 nights.
     - tool_004: check_jr_pass_validity(cities=["Tokyo"], days=6) -> Output: JR Pass = 14M VND vs Vé lẻ nội thành = 2M VND -> Not recommended.
   • Suy luận tài chính mới: Vé máy bay (22M) + KS Asakusa (11M) = 33M VND (Còn dư 17M VND, thỏa mãn constraint 50M).

3. MemoryManager updates STM (Post-response):
   • Add ToolState cho tool_003 và tool_004.
   • Mark TemporaryFact fact_003 (Shibuya) -> status = "superseded".
   • Add TemporaryFacts: fact_004 (selected_hotel_area="Asakusa"), fact_005 (jr_pass_recommended=false).
   • Mark OpenQuestion q_001 -> status = "answered", set answer.
   • Add DecisionLogItem (dec_001): "Do not buy 7-Day JR Pass; recommend IC Card (Suica/Pasmo) for local Tokyo travel".
   • Append assistant response (msg_004) vào recent_messages.
   • Update task_state: status = "completed".
   • Update last_updated_at = "2026-07-21T16:01:15Z".
```

STM Snapshot 2A (Pre-Reasoning Message 2)
(Trạng thái STM ngay sau khi MemoryManager ghi nhận User Message 2 nhưng trước khi Agent suy luận/gọi tool)
Plaintext

```
ShortTermMemory
├── session_id: "session_japan_2026"
├── user_goal: "Plan a 6-day Japan trip from Hanoi for 2 people in mid-April 2026 with budget constraints"
│
├── current_task:
│   ├── task_id: "task_001"
│   ├── title: "Initial Japan trip cost estimation and itinerary outline"
│   ├── description: "Search flight and Shibuya hotel options, evaluate 60M VND budget sufficiency."
│   ├── created_at: "2026-07-21T16:00:05Z"
│   └── updated_at: "2026-07-21T16:01:00Z"
│
├── conversation_summary: None
│
├── recent_messages:
│   ├── RecentMessage (msg_001)
│   ├── RecentMessage (msg_002)
│   │
│   └── RecentMessage  <-- [Đã append msg_003]
│       ├── message_id: "msg_003"
│       ├── role: "user"
│       ├── content: "40 triệu cho vé và khách sạn hơi cao. Đổi sang khách sạn ở Asakusa cho rẻ hơn, với lại đổi ngân sách tối đa thành 50 triệu thôi nhé. Có cần mua thẻ JR Pass không?"
│       ├── message_type: "text"
│       ├── parent_message_id: "msg_002"
│       ├── tool_call_id: None
│       └── created_at: "2026-07-21T16:01:00Z"
│
├── task_state:
│   ├── task_id: "task_001"
│   ├── status: "in_progress"  <-- [Cập nhật từ waiting -> in_progress]
│   ├── status_reason: None
│   ├── completed_steps:
│   │   ├── "Search round-trip flight HAN-TYO"
│   │   └── "Search Shibuya hotel accommodation"
│   ├── pending_steps:
│   │   ├── "Re-search accommodation in Asakusa"
│   │   └── "Analyze JR Pass cost benefit for Tokyo local trip"
│   └── current_step: "Re-search accommodation in Asakusa"
│
├── tool_state:
│   ├── ToolState (tool_001 - search_flights)
│   └── ToolState (tool_002 - search_hotels_shibuya)
│
├── tool_execution_groups:
│   └── ToolExecutionGroup (group_001)
│
├── constraints:
│   ├── Constraint  <-- [Đã mark superseded]
│   │   ├── constraint_id: "const_001"
│   │   ├── text: "Total trip budget for 2 people must not exceed 60,000,000 VND"
│   │   ├── source: "user"
│   │   ├── priority: "high"
│   │   ├── scope: "session"
│   │   ├── status: "superseded"
│   │   ├── source_message_id: "msg_001"
│   │   └── created_at: "2026-07-21T16:00:05Z"
│   │
│   └── Constraint  <-- [Đã thêm Constraint 50M active mới]
│       ├── constraint_id: "const_002"
│       ├── text: "Total trip budget for 2 people must not exceed 50,000,000 VND"
│       ├── source: "user"
│       ├── priority: "high"
│       ├── scope: "session"
│       ├── status: "active"
│       ├── source_message_id: "msg_003"
│       ├── created_at: "2026-07-21T16:01:00Z"
│       └── supersedes_constraint_id: "const_001"
│
├── temporary_facts:
│   ├── TemporaryFact (fact_001 - total_passengers: 2)
│   ├── TemporaryFact (fact_002 - flight_total_cost_vnd: 22000000)
│   └── TemporaryFact (fact_003 - selected_hotel_area: "Shibuya")
│
├── open_questions:
│   └── OpenQuestion (q_001 - Kyoto trip extension) [status: "open"]
│
├── decision_log: []
│
└── last_updated_at: "2026-07-21T16:01:00Z"
```

STM Snapshot 2B (Post-Response Message 2)
(Trạng thái STM hoàn chỉnh sau khi Agent xử lý, gọi tool và gửi câu trả lời)
Plaintext

```
ShortTermMemory
├── session_id: "session_japan_2026"
├── user_goal: "Plan a 6-day Japan trip from Hanoi for 2 people in mid-April 2026 with budget constraints"
│
├── current_task:
│   ├── task_id: "task_001"
│   ├── title: "Adjust Japan trip itinerary to Asakusa hotel and 50M VND budget limit"
│   ├── description: "Update hotel search to Asakusa, adjust budget constraint, evaluate JR Pass necessity."
│   ├── created_at: "2026-07-21T16:00:05Z"
│   └── updated_at: "2026-07-21T16:01:15Z"
│
├── conversation_summary: None
│
├── recent_messages:
│   ├── RecentMessage (msg_001)
│   ├── RecentMessage (msg_002)
│   ├── RecentMessage (msg_003)
│   │
│   └── RecentMessage
│       ├── message_id: "msg_004"
│       ├── role: "assistant"
│       ├── content: "Mình đã cập nhật lại kế hoạch theo ngân sách 50.000.000 VNĐ mới:\n1. Khách sạn ở Asakusa: 11.000.000 VNĐ / 5 đêm (giảm được 7.000.000 VNĐ so với Shibuya).\n2. Tổng vé máy bay + khách sạn: 33.000.000 VNĐ. Bạn còn dư 17.000.000 VNĐ cho ăn uống và vé tham quan.\n\nVề thẻ JR Pass: Bạn KHÔNG NÊN MUA. Vì bạn chỉ di chuyển nội thành Tokyo, chi phí đi lại bằng thẻ Suica/Pasmo chỉ khoảng 2.000.000 VNĐ/2 người, trong khi thẻ JR Pass tốn tới 14.000.000 VNĐ/2 người."
│       ├── message_type: "text"
│       ├── parent_message_id: "msg_003"
│       ├── tool_call_id: None
│       └── created_at: "2026-07-21T16:01:15Z"
│
├── task_state:
│   ├── task_id: "task_001"
│   ├── status: "completed"
│   ├── status_reason: "Cost optimizations updated and JR Pass inquiry resolved under 50M VND budget."
│   ├── completed_steps:
│   │   ├── "Search round-trip flight HAN-TYO"
│   │   ├── "Search Shibuya hotel accommodation"
│   │   ├── "Re-search accommodation in Asakusa"
│   │   └── "Analyze JR Pass cost benefit for Tokyo local trip"
│   ├── pending_steps: []
│   └── current_step: None
│
├── tool_state:
│   ├── ToolState (tool_001 - search_flights)
│   ├── ToolState (tool_002 - search_hotels_shibuya)
│   │
│   ├── ToolState
│   │   ├── tool_call_id: "tool_003"
│   │   ├── tool_name: "search_hotels"
│   │   ├── status: "success"
│   │   ├── input_summary: "Search 5 nights hotel in Asakusa for 2 pax"
│   │   ├── output_summary: "Asakusa Hotel Kaminarimon costs 11M VND for 5 nights."
│   │   ├── error_message: None
│   │   ├── called_at: "2026-07-21T16:01:02Z"
│   │   ├── completed_at: "2026-07-21T16:01:06Z"
│   │   ├── retry_count: 0
│   │   ├── related_task_id: "task_001"
│   │   ├── related_step: "Re-search accommodation in Asakusa"
│   │   ├── execution_group_id: None
│   │   ├── depends_on: []
│   │   └── result_consumed: true
│   │
│   └── ToolState
│       ├── tool_call_id: "tool_004"
│       ├── tool_name: "check_jr_pass_validity"
│       ├── status: "success"
│       ├── input_summary: "Evaluate JR Pass cost-effectiveness for Tokyo-only travel"
│       ├── output_summary: "JR Pass costs 14M VND vs 2M VND for local subway passes. Not recommended."
│       ├── error_message: None
│       ├── called_at: "2026-07-21T16:01:03Z"
│       ├── completed_at: "2026-07-21T16:01:08Z"
│       ├── retry_count: 0
│       ├── related_task_id: "task_001"
│       ├── related_step: "Analyze JR Pass cost benefit for Tokyo local trip"
│       ├── execution_group_id: None
│       ├── depends_on: []
│       └── result_consumed: true
│
├── tool_execution_groups:
│   └── ToolExecutionGroup (group_001)
│
├── constraints:
│   ├── Constraint
│   │   ├── constraint_id: "const_001"
│   │   ├── text: "Total trip budget for 2 people must not exceed 60,000,000 VND"
│   │   ├── source: "user"
│   │   ├── priority: "high"
│   │   ├── scope: "session"
│   │   ├── status: "superseded"
│   │   ├── source_message_id: "msg_001"
│   │   ├── created_at: "2026-07-21T16:00:05Z"
│   │   └── updated_at: "2026-07-21T16:01:00Z"
│   │
│   └── Constraint
│       ├── constraint_id: "const_002"
│       ├── text: "Total trip budget for 2 people must not exceed 50,000,000 VND"
│       ├── source: "user"
│       ├── priority: "high"
│       ├── scope: "session"
│       ├── status: "active"
│       ├── source_message_id: "msg_003"
│       ├── created_at: "2026-07-21T16:01:00Z"
│       └── supersedes_constraint_id: "const_001"
│
├── temporary_facts:
│   ├── TemporaryFact (fact_001 - total_passengers: 2)
│   ├── TemporaryFact (fact_002 - flight_total_cost_vnd: 22000000)
│   │
│   ├── TemporaryFact
│   │   ├── fact_id: "fact_003"
│   │   ├── key: "selected_hotel_area"
│   │   ├── value: "Shibuya"
│   │   ├── value_type: "text"
│   │   ├── status: "superseded"
│   │   ├── source: "tool"
│   │   ├── source_tool_call_id: "tool_002"
│   │   └── related_task_id: "task_001"
│   │
│   ├── TemporaryFact
│   │   ├── fact_id: "fact_004"
│   │   ├── key: "selected_hotel_area"
│   │   ├── value: "Asakusa"
│   │   ├── value_type: "text"
│   │   ├── status: "active"
│   │   ├── source: "tool"
│   │   ├── source_tool_call_id: "tool_003"
│   │   ├── related_task_id: "task_001"
│   │   └── supersedes_fact_id: "fact_003"
│   │
│   └── TemporaryFact
│       ├── fact_id: "fact_005"
│       ├── key: "jr_pass_recommended"
│       ├── value: false
│       ├── value_type: "boolean"
│       ├── status: "active"
│       ├── source: "tool"
│       ├── source_tool_call_id: "tool_004"
│       └── related_task_id: "task_001"
│
├── open_questions:
│   └── OpenQuestion
│       ├── question_id: "q_001"
│       ├── question: "Do you want to allocate 2 days to visit Kyoto via Shinkansen?"
│       ├── status: "answered"
│       ├── answer: "User implicitly declined Kyoto trip by choosing lower budget (50M) and staying in Tokyo (Asakusa)."
│       ├── asked_at: "2026-07-21T16:00:20Z"
│       ├── answered_at: "2026-07-21T16:01:00Z"
│       ├── asked_in_message_id: "msg_002"
│       ├── answered_by_message_id: "msg_003"
│       ├── related_task_id: "task_001"
│       ├── priority: "medium"
│       └── expires_at: None
│
├── decision_log:
│   └── DecisionLogItem
│       ├── decision_id: "dec_001"
│       ├── decision: "Do not buy 7-Day JR Pass; recommend IC Card (Suica/Pasmo) for local Tokyo travel"
│       ├── reason: "JR Pass costs 14M VND for 2 pax, while local Tokyo transit costs only 2M VND."
│       ├── source_message_id: "msg_004"
│       ├── source_tool_call_id: "tool_004"
│       ├── source_question_id: None
│       ├── related_task_id: "task_001"
│       └── created_at: "2026-07-21T16:01:15Z"
│
└── last_updated_at: "2026-07-21T16:01:15Z"
```
