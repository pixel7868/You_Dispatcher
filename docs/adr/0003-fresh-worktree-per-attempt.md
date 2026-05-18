# ADR 0003: Fresh Worktree And Branch Per Dispatch Attempt

## Status

Accepted

## Context

Redispatch should not reuse polluted state from a failed or stalled attempt.

## Decision

Every dispatch attempt creates a fresh branch and worktree from latest `origin/master`.

## Consequences

- Strong isolation.
- Easier debugging per attempt.
- Higher disk usage.
- Later GC is required.
