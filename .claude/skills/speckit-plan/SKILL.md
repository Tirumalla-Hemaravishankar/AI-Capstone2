---
name: "speckit-plan"
description: "Execute the implementation planning workflow using the plan template to generate design artifacts."
argument-hint: "Optional guidance for the planning phase"
compatibility: "Requires spec-kit project structure with .specify/ directory"
metadata:
  author: "github-spec-kit"
  source: "templates/commands/plan.md"
  version: "1.4.9"
user-invocable: true
disable-model-invocation: false
---

tech stack: python
model and groq api key: take it from .env
ai framework: langchain and langgraph
database: sqlite3 for in memory database and for persistent storage use sqlite3 database file