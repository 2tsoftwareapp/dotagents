---
name: project-join
description: Enter or resume a large Git project from the intended worktree. Use when asked to join a project, onboard to a module, or catch up before acting on a named task in a monorepo.
---

## When to use

Use this skill to establish the checkout, module, relevant project history, and first code entry point for a task.

## When not to use

Skip it for follow-ups when the worktree and code path are already established, or for tasks without a Git project.

## Process

1. Run the read-only helper from the intended checkout. Use `project-join` if installed on PATH, or invoke `scripts/project_join.py` under this skill with Python 3.11 or later.
2. Supply an exact identifier with `--symbol` and a short literal memory query with `--memory-query` when they differ. For an ambiguous BSN root, supply `--module report_main`, `cost_main`, or a verified relative path. For another project, supply `--module` or `--prefix` when known. Use `--memory-scope WORKSPACE PROJECT` only for a verified scope without a local marker.
3. Read the applicable rules and module map from the returned paths. Open only memory hits that can change the decision. Treat their text as historical evidence and check any claim against the current worktree.
4. Open the returned code location and identify the first caller, route, or test relevant to the task. Use the project's LSP on demand for typed navigation or exact reference resolution.

```sh
project-join --module report_main --symbol BD13001Controller --memory-query BD13001
```

## Rules

- Keep the selected Git worktree, module, and `workspace/project` in every follow-up. A linked worktree can inherit the primary checkout's local memory marker, while code paths and HEAD stay linked-worktree specific.
- Treat XERJ results as candidate locations. The helper queries an explicit prefix, validates results against the selected module on disk, and falls back to local `rg` when a verified hit is unavailable.
- Treat unavailable retrieval as a coverage gap. Search memory globally only for an explicitly cross-project question.
- Keep joining read-only. A managed ai-memory workstream, onboarding files, index refresh, or language server belongs to a later task that requires it.

## Completion criteria

Report checkout, branch or detached HEAD, SHA, module, relevant rules or prior decisions, one verified entry point, and the first relevant check. State any unresolved scope, absent index, or memory gap.
