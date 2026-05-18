# Context

## Glossary

| Term | Meaning |
|---|---|
| Gitea Issue | Only task source of truth. Dispatcher does not own task state truth. |
| Dispatcher | Local single-instance scheduling process. Scans Gitea issues, selects candidates, starts local CLI runtimes, supervises dispatch and runtime failures. |
| Agent Runtime | Task execution target. V1 supports local `claude` and `codex` CLI runtimes. |
| Agent State Label | Mutually exclusive `agent:*` label. Each issue may have at most one at any time. |
| Candidate Issue | Issue eligible for dispatch after entry, state, priority, and dependency checks pass. |
| Dispatch Attempt | One dispatch try. Dispatcher starts one local CLI process and records its in-memory attempt state. |
| Agent Workspace | Branch/worktree created by the assigned agent runtime. Dispatcher does not create or manage it. |
| Dependency | Prerequisite issue declared in issue body with `Depends-On: #12, #13`. |
| Runtime Suspension | Runtime temporarily disabled after quota/rate-limit failure. Stored in memory only. |
| Activity Signal | Any stdout/stderr output, Gitea label update, agent-reported workspace activity, or CLI structured event. |
| Web UI | Built-in dispatcher observation surface. Shows queue, attempts, runtimes, and logs. It does not replace Gitea. |
