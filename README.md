┌──────────────────────────────────────────────┐
│ STEP 0: User starts a new chat/session        │
└───────────────────────┬──────────────────────┘
                        │
                        v
┌──────────────────────────────────────────────┐
│ MemoryManager.initialize(session_id)          │
│                                              │
│ Tạo ShortTermMemory mới cho session hiện tại │
└───────────────────────┬──────────────────────┘
                        │
                        v
┌──────────────────────────────────────────────┐
│ STM after session start                       │
│                                              │
│ session_id: session_001                       │
│ user_goal: None                               │
│ current_task: None                            │
│ task_state: idle                              │
│ recent_messages: []                           │
│ conversation_summary: None                    │
│ tool_states: []                               │
│ temporary_facts: []                           │
│ constraints: []                               │
│ open_questions: []                            │
│ decision_log: []                              │
│ created_at: now                               │
│ updated_at: now                               │
└──────────────────────────────────────────────┘