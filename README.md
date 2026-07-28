```mermaid
flowchart TB

%%==================== Initialization ====================

Start(("Start Session"))

Start --> Init["Initialize Short-Term Memory"]

Init --> SaveInit["Save STM"]

%%==================== Turn 1 ====================

SaveInit --> Receive1[/Receive Message 1/]

Receive1 --> Pre1["MemoryManager

Create Session Context

• Append user message
• Create user goal if needed
• Create current task if needed
• Initialize task state
• Initialize last_updated_at"]

Pre1 --> Agent1["LLM Reasoning"]

Agent1 --> Decision1{"Need Tool?"}

Decision1 -- Yes --> Tool1["Execute Tool"]

Tool1 --> Agent1

Decision1 -- No --> Post1

Agent1 --> Post1["MemoryManager

Post-Reasoning Update

• Append assistant response
• Update ToolState
• Update ToolExecutionGroup
• Update TemporaryFacts
• Update Constraints
• Update OpenQuestions
• Update DecisionLog
• Update task_state
• Update last_updated_at"]

Post1 --> Save1["Save STM"]

%%==================== Turn 2 ====================

Save1 --> Receive2[/Receive Message 2/]

Receive2 --> Pre2["MemoryManager

Update Session Context

• Append user message
• Update user goal if needed
• Update current task if needed
• Update task_state
• Update last_updated_at"]

Pre2 --> Agent2["LLM Reasoning"]

Agent2 --> Decision2{"Need Tool?"}

Decision2 -- Yes --> Tool2["Execute Tool"]

Tool2 --> Agent2

Decision2 -- No --> Post2

Agent2 --> Post2["MemoryManager

Post-Reasoning Update

• Append assistant response
• Update ToolState
• Update ToolExecutionGroup
• Update TemporaryFacts
• Update Constraints
• Update OpenQuestions
• Update DecisionLog
• Update task_state
• Update last_updated_at"]

Post2 --> Save2["Save STM"]

%%==================== Data Store ====================

Redis[(Redis STM)]

SaveInit -. Save STM .-> Redis

Pre1 -. Load STM .-> Redis
Save1 -. Save STM .-> Redis

Pre2 -. Load STM .-> Redis
Save2 -. Save STM .-> Redis

%%==================== Styles ====================

classDef start fill:#1565C0,stroke:#0D47A1,color:#fff;
classDef input fill:#FFF8E1,stroke:#F9A825,color:#000;
classDef memory fill:#E3F2FD,stroke:#1E88E5,color:#000;
classDef agent fill:#E8F5E9,stroke:#43A047,color:#000;
classDef tool fill:#FFF3E0,stroke:#FB8C00,color:#000;
classDef db fill:#F3E5F5,stroke:#8E24AA,color:#000;
classDef decision fill:#FFF9C4,stroke:#FBC02D,color:#000;

class Start start;
class Receive1,Receive2 input;
class Init,Pre1,Post1,SaveInit,Save1,Pre2,Post2,Save2 memory;
class Agent1,Agent2 agent;
class Tool1,Tool2 tool;
class Redis db;
class Decision1,Decision2 decision;
```