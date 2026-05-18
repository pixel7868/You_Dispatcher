# ADR 0003: Agent Owns Branch And Worktree Creation

## Status

Accepted

## Context

Redispatch should not require dispatcher to understand or manage agent workspace details. Branch/worktree policy belongs closer to the agent prompt and runtime behavior than to dispatch scheduling.

## Decision

Dispatcher does not create branches or worktrees. It starts the selected local CLI runtime and passes issue/repo/attempt context. The assigned agent runtime is responsible for creating any fresh branch/worktree it needs.

## Consequences

- Dispatcher stays focused on scheduling and supervision.
- Agent templates can change workspace policy without dispatcher code changes.
- Dispatcher cannot rely on worktree filesystem changes as a universal activity signal.
- Workspace cleanup is outside dispatcher v1 unless a future runtime contract reports workspace paths.
