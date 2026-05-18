# ADR 0001: Use Gitea Issues As Only Task Source Of Truth

## Status

Accepted

## Context

Dispatcher sends work to local Claude/Codex agents. A second task store would create sync drift and unclear ownership.

## Decision

Gitea Issues are the only task source of truth. Dispatcher stores only ephemeral runtime and attempt state in memory.

## Consequences

- Simple task ownership model.
- No sync conflict with an internal task DB.
- Dispatcher restart loses runtime suspension and attempt memory.
- Restart recovery must infer issue state from Gitea labels.
