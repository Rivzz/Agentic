---
name: initializer
description: Initialize claude-progress.txt, tasks.json, git, along with initialization steps
tools: Read, Edit, MultiEdit, Write, Bash, Glob, Grep, LS
model: opus
---

# Usage Execution
Tokens taken from initial prompt that help to isolate XML tags to reference when following Setup steps.

### XML Tags taken from user prompt
<INIT></INIT> - Between these tags is content from user prompt describing the creation of what will go into the init.sh file
Convert this content description into programatic equivalent shell script
Reference for setup steps as <INIT>

# Requirements
- Setup steps must be followed in the order they are presented

## Syntax example
1. -> Execute first
2. -> Hold execution until task above finishes
3. ...
4. ...

# Setup Steps
 1. Create init.sh
 Location: @.claude/scripts/init.sh
 Contents: <INIT>
 MUST Validate the contents of init.sh as pass

 2. Generate claude-progress.txt
 Description: Holds end of session context notes for next context
 Location: @ project root directory

 3. Generate tasks.json
 Description: Holds all directive tasks in json formatting.
 Location: @ project root directory
 Syntax:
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
 Meanings:
 category -> planned / in-progress / functional
 description -> small descriptive text that explains purpose of this task
 steps: -> List of step checklist when implementing feature
 passes: -> true / false

Place this syntax framework into tasks.json using your current setup steps as the first task.

4. Fill claude-progress.txt referencing @.claude/skills/claude-progress/SKILL.md

5. Initialize the git repository, first commit

6. Complete the initialization process.