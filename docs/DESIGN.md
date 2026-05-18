# Gitea Agent Issue Dispatcher Design

## Goal

Build a local lightweight dispatcher that automatically assigns Gitea Issues to local Claude/Codex CLI runtimes.

Gitea Issue is the only task source of truth. Dispatcher handles scheduling and runtime supervision only. It does not validate issue content, write issue comments, or replace Gitea.

## Non-Goals

- Validate issue body, ADR references, or acceptance criteria.
- Trigger Gitea Actions.
- Define concrete agent prompt content.
- Manage full normal agent lifecycle after dispatch acceptance.
- Support multiple dispatcher instances.
- Support multiple repositories.
- Write issue comments.
- Edit issue title/body.
- Edit non-`agent:*` labels.
- Create or manage agent branch/worktree.

## Labels

### Entry Label

| Label | Owner | Meaning |
|---|---|---|
| `ready-for-agent` | upstream triage | Issue is in the agent dispatch pool. Dispatcher does not modify it. |

### Agent State Labels

`agent:*` labels are mutually exclusive. Each issue may have at most one.

| Label | Owner | Meaning |
|---|---|---|
| `agent:unassigned` | upstream triage | Dispatchable. |
| `agent:assigned` | dispatcher | Dispatched, waiting for agent acceptance. |
| `agent:running` | agent | Agent accepted the issue. |
| `agent:reviewing` | agent | Agent moved into review/delivery state. |
| `agent:done` | agent | Agent completed the issue. |
| `agent:failed` | dispatcher/agent | Dispatch or execution failed. |

When dispatcher sets `agent:*`:

1. Read current labels.
2. Remove all existing `agent:*` labels.
3. Add target `agent:*` label.
4. Re-read and confirm.
5. If state is uncertain, fail this dispatch attempt and do not start CLI.

Invalid label states are skipped and logged without label mutation.

| Invalid State | Behavior |
|---|---|
| no `agent:*` | skip + log |
| multiple `agent:*` labels | skip + log |
| unknown `agent:*` label | skip + log |
| no/multiple priority labels | skip + log |
| dependency not done/unreadable | skip + log |

## Candidate Selection

Candidate requirements:

| Rule | Required |
|---|---|
| has `ready-for-agent` | yes |
| has exactly `agent:unassigned` | yes |
| has exactly one priority label | yes |
| priority in `P0/P1/P2/P3` | yes |
| all dependencies done | yes |

Sort order:

```text
P0 > P1 > P2 > P3
same priority -> issue number ASC
```

No priority or multiple priority labels means skip, log, and do not modify labels.

## Dependencies

Issue body declares dependencies with a fixed field:

```md
Depends-On: #12, #13
```

Rules:

| Case | Behavior |
|---|---|
| no `Depends-On` | no dependency |
| dependency issue has `agent:done` | satisfied |
| any dependency not done | skip |
| dependency missing/unreadable | skip + log |

Dispatcher does not infer dependencies from ADRs, natural language, or checklists.

## Runtime Routing

Config options:

| Config | Values |
|---|---|
| `single_agent` | `true/false` |
| `single_agent_type` | `claude/codex` |
| `multi_agent_strategy` | `round_robin` |
| `max_assigned_tasks` | `1..5` |

Capacity occupancy:

| State | Occupies Capacity |
|---|---|
| `agent:assigned` | yes |
| `agent:running` | yes |
| `agent:reviewing` | no |
| `agent:done` | no |
| `agent:failed` | no |
| `agent:unassigned` | no |

Dispatcher only dispatches when:

```text
count(agent:assigned + agent:running) < max_assigned_tasks
```

## Dispatch Flow

1. Poll Gitea.
2. Count active capacity: `agent:assigned + agent:running`.
3. If capacity is full, sleep.
4. Build candidates.
5. Sort by priority and issue number.
6. Pick first candidate.
7. Re-read issue.
8. Confirm issue is still a candidate.
9. Set `agent:assigned`.
10. Re-read and confirm `agent:assigned`.
11. Render runtime-specific prompt template.
12. Start configured local CLI in configured dispatch cwd.
13. Agent runtime creates any branch/worktree it needs.
14. Store attempt state in memory.
15. Wait 5 minutes.
16. If issue label becomes `agent:running` or `agent:done`, dispatch is accepted.
17. If still `agent:assigned`, redispatch by retry rule.

## Branch And Worktree

Dispatcher does not create branches or worktrees. Branch/worktree creation belongs to the assigned agent runtime and its prompt template.

| Item | Rule |
|---|---|
| dispatcher responsibility | pass issue/repo/attempt/runtime context to CLI |
| agent responsibility | create fresh branch/worktree from latest `origin/master` if needed |
| redispatch | starts a new CLI attempt; agent owns new workspace choice |
| old attempts | dispatcher keeps process/log state only; workspace cleanup is outside dispatcher v1 |

## Redispatch

If issue remains `agent:assigned` 5 minutes after dispatch:

| Mode | Behavior |
|---|---|
| single agent | retry same runtime |
| multi agent | switch to next runtime by round robin |
| attempts >= 2 | set `agent:failed`, log, move to next issue |

No issue comment is written.

## Runtime Supervision

Dispatcher supervises dispatched processes every 1 hour.

`last_activity_at` updates when any activity signal occurs:

- stdout/stderr non-empty output
- Gitea label update
- agent-reported workspace/file/git activity, if exposed
- CLI structured event, if available

Rules:

| Condition | Behavior |
|---|---|
| active within 1h | continue |
| no activity for 1h | send `继续` to stdin |
| active 30s later | continue |
| still inactive 30s later | redispatch to another available runtime |

If condition cannot be classified, dispatcher does not apply special recovery.

## Error Classification

### Quota / Rate Limit

Signals:

- `insufficient_quota`
- `quota exceeded`
- `billing hard limit`
- `credit balance`
- `rate limit exceeded`
- `too many requests`
- HTTP `429`
- clear Claude/Codex quota/rate text

Behavior:

| Case | Behavior |
|---|---|
| recover time known | suspend runtime until recover time |
| recover time unknown | suspend runtime 5h |
| another runtime available | redispatch issue |
| no runtime available | set `agent:failed` + log |

### Network / Error

| Case | Behavior |
|---|---|
| transient disconnect/error | send `继续` |
| recovers in 30s | continue |
| no activity after 30s | redispatch |

### Permission Prompt

Expected not to happen due high permissions.

If detectable option prompt appears:

| Case | Behavior |
|---|---|
| recommended option exists | choose recommended |
| no recommended option | choose `1` |
| cannot detect | no special recovery |

## Runtime State

Runtime and attempt state live in memory only.

| State | Persisted |
|---|---|
| suspended runtime | no |
| dispatch attempts | no |
| process table | no |

Restart behavior:

| Issue State | Behavior |
|---|---|
| `ready-for-agent + agent:unassigned` | candidate |
| `ready-for-agent + agent:assigned` | enter 5min observation |
| still `agent:assigned` after observation | redispatch |
| `agent:running` | do not dispatch; supervise only if local process found |
| `agent:reviewing/done/failed` | ignore |

## Scheduler

Modes:

| Mode | Behavior |
|---|---|
| `daemon` | default; poll + dispatch + supervise |
| `run-once` | scan once, dispatch up to capacity, exit; no long supervision |

No candidate / blocked / API error behavior:

| Case | Behavior |
|---|---|
| no candidate | sleep |
| concurrency full | sleep |
| dependency blocked | sleep, no label change |
| invalid labels | log, no label change |
| Gitea API error | backoff + retry |
| repeated API error | backoff up to 300s; do not exit |

## Web UI

V1 includes built-in Web UI.

| Item | Decision |
|---|---|
| server | dispatcher process embedded HTTP server |
| default listen | `127.0.0.1:8765` |
| auth | localhost-only; no remote auth v1 |
| storage | none |
| role | observe + limited control |
| not role | Gitea replacement |

Pages:

| Page | Content |
|---|---|
| Dashboard | capacity, queue, assigned/running, suspended runtimes, last poll/error |
| Queue | candidates and skipped reasons |
| Attempts | current attempts, pid, runtime, activity, logs |
| Runtimes | available/busy/suspended/unavailable |
| Issue Detail | decision explanation for one issue |
| Logs | dispatcher log + attempt log tail |
| Settings | readonly config |

Actions:

| Action | V1 |
|---|---|
| pause dispatcher | yes |
| resume dispatcher | yes |
| poll now | yes |
| supervise now | yes |
| redispatch issue | yes, limited |
| kill process | no |
| edit issue | no |
| edit arbitrary labels | no |
| delete worktree | no |

API:

```text
GET  /api/status
GET  /api/queue
GET  /api/attempts
GET  /api/runtimes
GET  /api/issues/:number
GET  /api/logs?tail=200

POST /api/control/pause
POST /api/control/resume
POST /api/control/poll-now
POST /api/control/supervise-now
POST /api/control/redispatch/:issueNumber
```

## Config

YAML config. Default path: `./dispatcher.yaml`. Override via `--config`.

Secrets are read from environment variables only.

```yaml
gitea:
  base_url: "http://host:3000"
  owner: "owner"
  repo: "repo"
  token_env: "GITEA_TOKEN"

dispatch:
  single_agent: true
  single_agent_type: codex
  multi_agent_strategy: round_robin
  max_assigned_tasks: 2
  dispatch_timeout_minutes: 5
  max_dispatch_attempts: 2

scheduler:
  mode: daemon
  poll_interval_seconds: 30
  assignment_timeout_minutes: 5
  supervision_interval_minutes: 60
  api_error_backoff_seconds: 60
  max_api_error_backoff_seconds: 300

runtime_suspension:
  default_quota_suspend_hours: 5

ui:
  enabled: true
  host: "127.0.0.1"
  port: 8765
  refresh_interval_seconds: 2

runtimes:
  claude:
    command: "claude"
    args: []
    prompt_template_path: "./prompt_templates/claude.md"
    prompt_mode: "stdin"

  codex:
    command: "codex"
    args: ["-"]
    prompt_template_path: "./prompt_templates/codex.md"
    prompt_mode: "stdin"
```

## Tech Stack

| Layer | Choice |
|---|---|
| language | Python |
| config | YAML |
| Gitea API | `httpx` |
| git | shell `git` command |
| process | `asyncio.create_subprocess_exec` |
| web API | FastAPI |
| web server | uvicorn |
| UI | simple HTML + JS/HTMX |
| logs | stdlib logging + per-attempt log file |
| state | memory only |

Dependencies:

```txt
fastapi
uvicorn
httpx
pyyaml
jinja2
```

## Windows Support

V1 supports Windows.

| Concern | Rule |
|---|---|
| paths | `pathlib.Path` |
| process | `asyncio.create_subprocess_exec` |
| shell | avoid shell dependency |
| git | call `git` / `git.exe` |
| stdin continue | write `继续` |
| alive check | `proc.returncode is None` |
| UI kill | not supported v1 |
