---
name: tasks
description: Understanding of contents of tasks.json
---

# Formatting
## Syntax:
 ```
 {
    "category": "",
    "description": "",
    "steps": [
      "...",
      "..."
    ],
    "passes": 
  }
 ```

## Meanings:
 category -> planned / in-progress / functional
 description -> small descriptive text that explains purpose of this task
 steps: -> List of step checklist when implementing feature
 passes: -> true / false

# Usage Facts
Tasks are located in @tasks.json
Tasks located in @tasks.json are all considered the same priority.
You may only select one task at a time.
You must rigerously validate all tasks as you mark them completed. Only then are you allowed to mark it as "passes" in @tasks.json and then move on to the next step.

# Task Generation
Tasks can be generated from a user prompt in @tasks.json