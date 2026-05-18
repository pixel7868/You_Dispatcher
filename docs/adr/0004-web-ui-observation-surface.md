# ADR 0004: Web UI Is Dispatcher Observation Surface Only

## Status

Accepted

## Context

Operators need to see queue decisions, runtime state, attempts, and logs. Gitea remains the task source of truth.

## Decision

Dispatcher ships a built-in localhost Web UI for observation and limited control. It does not replace Gitea.

## Consequences

- Easier operations.
- No extra deployment needed.
- UI can pause, resume, poll, supervise, and redispatch.
- UI must not edit issue content or arbitrary labels.
