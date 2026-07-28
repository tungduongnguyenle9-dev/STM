```mermaid
flowchart LR

%% ================= Modules =================

subgraph MODULES["Application Modules"]

Start(("Start Session"))

Receive1[/Receive Message 1/]

MM1["MemoryManager

Create Session Context

• Append user message
• Create user goal
• Create current task
• Initialize task state"]

Agent1["LLM Reasoning"]

Decision1{"Need Tool?"}

Tool1["Tool Runtime"]

Post1["MemoryManager

Post-Reasoning Update

• Append assistant message
• Update tool state
• Promote temporary facts
• Update decision log
• Update task state"]

Receive2[/Receive Message 2/]

MM2["MemoryManager

Update Session Context

• Append user message
• Update current task (if needed)
• Update task state"]

Agent2["LLM Reasoning"]

Decision2{"Need Tool?"}

Tool2["Tool Runtime"]

Post2["MemoryManager

Post-Reasoning Update

• Append assistant message
• Update tool state
• Promote temporary facts
• Update decision log
• Update task state"]

end

%% ================= Data =================

subgraph DATA["Data Store"]

Redis[(Redis STM)]

end

%% ================= Turn 1 =================

Start --> Receive1

Receive1 --> MM1

MM1 -. Load STM .-> Redis

MM1 --> Agent1

Agent1 --> Decision1

Decision1 -- Yes --> Tool1

Tool1 --> Agent1

Decision1 -- No --> Post1

Agent1 --> Post1

Post1 -. Save STM .-> Redis

%% ================= Turn 2 =================

Post1 --> Receive2

Receive2 --> MM2

MM2 -. Load STM .-> Redis

MM2 --> Agent2

Agent2 --> Decision2

Decision2 -- Yes --> Tool2

Tool2 --> Agent2

Decision2 -- No --> Post2

Agent2 --> Post2

Post2 -. Save STM .-> Redis

%% ================= Styles =================

classDef startend fill:#1565C0,stroke:#0D47A1,color:#fff
classDef input fill:#FFF8E1,stroke:#F9A825,color:#000
classDef memory fill:#E3F2FD,stroke:#1E88E5,color:#000
classDef agent fill:#E8F5E9,stroke:#43A047,color:#000
classDef tool fill:#FFF3E0,stroke:#FB8C00,color:#000
classDef db fill:#F3E5F5,stroke:#8E24AA,color:#000
classDef decision fill:#FFF9C4,stroke:#FBC02D,color:#000

class Start startend
class Receive1,Receive2 input
class MM1,MM2,Post1,Post2 memory
class Agent1,Agent2 agent
class Tool1,Tool2 tool
class Redis db
class Decision1,Decision2 decision
class NeedTool1,NeedTool2 decision;
```