# ADR 0002: Local CLI Dispatcher Instead Of Gitea Action

## Status

Accepted

## Context

The system must support Claude and Codex with the same dispatch and supervision model. Gitea Action flow fits Claude-only trigger workflows but is weak for unified runtime routing and local process supervision.

## Decision

Dispatcher starts local Claude/Codex CLI directly. It does not trigger Gitea Action.

## Consequences

- Unified runtime routing.
- Can supervise process activity.
- Can support Claude/Codex round-robin.
- Requires a local dispatcher host.
- Prompt templates are runtime-specific.
