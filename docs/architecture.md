# Architecture

The CLI provides coordination for processes already working in a Git checkout. It never schedules a model, changes branches, performs a merge or opens a listening port.

```mermaid
flowchart LR
  A[Agent session A] --> C[commons CLI]
  B[Agent session B] --> C
  H[Human reviewer] --> C
  C --> T[Board transactions]
  T <--> S[(Local SQLite)]
  C --> G[Quality gates]
  G --> T
  G --> X[Operator-supplied argv]
  G --> R[Git HEAD and status]
  C --> F[Context snapshot]
  F --> R
  F --> T
  F --> E[Local renderers]
```

## Ownership and checks

```mermaid
stateDiagram-v2
  [*] --> Open: create
  [*] --> Claimed: assign
  Open --> Claimed: claim with required skill
  Claimed --> Claimed: transfer and increment cycle
  Claimed --> Done: latest checks pass on clean HEAD
  Done --> [*]
```

SQLite serializes writers with `BEGIN IMMEDIATE`. Registration, claim, handover and decision each commit as one unit. Two agents that race to claim an open task cannot both win. The sender, recipient, summary, risk and next action are written in the transaction that changes the owner. Every transfer starts a new check cycle, even if the original agent later takes over again.

A check first records a running attempt, releases the database lock and executes the operator's argument vector. The latest started attempt per named gate and cycle wins. A crash leaves a blocking running receipt. Rerun the same gate to supersede it. A late result from an old owner cannot complete a new owner's task.

The runner requires a clean working tree before and after each command, and for verification. A Git commit identifies the tracked input. Ignored files, packages, transient edits and environment variables are outside that guarantee. Git and SQLite cannot commit atomically together. Recheck at integration time and avoid concurrent edits to the shared worktree.

## Council protocol

1. Invite at least two distinct registered IDs. Each submits one proposal and one risk.
2. Withhold review text from CLI output until every seat has submitted. Then release all proposals together.
3. Each participant names another seat and improves that proposal. Withhold refinements until all are ready.
4. Any registered chair can record a single decision. This decision appears in later briefs. No automatic voting or model calling takes place.

## Storage and recovery

The board is a schema-versioned SQLite database on a local disk. Foreign keys are enabled. Timestamps use UTC. Board data stays out of Git through a private ignore file. Do not use shared network filesystems. Close writers before copying the whole directory or use SQLite's backup API. Keep backups private. The CLI rejects unknown schema versions. To start over safely, close every session and move the directory outside the checkout before initializing a replacement.

## Related projects

These projects solve adjacent problems and informed the choice of boundary.

| Project | Useful feature | How it can coexist with Agent Commons |
| --- | --- | --- |
| [LangGraph](https://github.com/langchain-ai/langgraph) | Durable execution and memory across graph runs | A graph node can claim a task with the CLI and leave a brief for a human |
| [AutoGen](https://github.com/microsoft/autogen) | Message passing and agent conversations | Record the resulting decision locally after a discussion |
| [CrewAI](https://github.com/crewAIInc/crewAI) | Role-based crews and event-driven flows | Share task ownership with tools outside a crew |
| [OpenAI Agents SDK](https://github.com/openai/openai-agents-python) | Agent delegation and guardrails | Start a new session with a saved handover and commit-specific checks |

The smallest shared interface here is a process exit code and JSON. Adopting one of these runtimes is optional. No framework code is bundled.
