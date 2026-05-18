# You_Dispatcher

You_Dispatcher 是一个规划中的 Gitea 原生本地调度器，用于把已准备好的 Gitea Issues 分配给本地 Claude 和 Codex CLI 运行时。

核心规则：**Gitea Issues 是唯一的任务事实来源**。Dispatcher 只负责调度、本地运行时启动、运行监督和运行状态观察。branch/worktree 新建由被派发的 agent runtime 负责。它不替代 Gitea，不编辑 issue 内容，也不维护持久化任务数据库。

## 当前状态

本仓库目前包含产品/设计规格、ADR 和已拆分的实现 issues。运行时代码尚未加入。

主要规划 issues：

- [PRD #1：实现 Gitea 原生本地 CLI issue 调度器](https://github.com/pixel7868/You_Dispatcher/issues/1)
- [PRD #2：实现本地 Claude/Codex CLI runtime dispatcher](https://github.com/pixel7868/You_Dispatcher/issues/2)
- [PRD #3：agent runtime 负责 branch 和 worktree](https://github.com/pixel7868/You_Dispatcher/issues/3)
- [PRD #4：实现 localhost Web UI 观察界面](https://github.com/pixel7868/You_Dispatcher/issues/4)

## 目标

- 轮询 Gitea Issues 并选择可调度任务。
- 启动本地 Claude/Codex CLI runtime，由 runtime 自己创建需要的 branch/worktree。
- 将 runtime 和 attempt 状态仅保存在内存中。
- 使用 Gitea labels 作为持久化协调机制。
- 监督本地 runtime 活动，并重新调度停滞的 attempts。
- 提供 localhost Web UI，用于观察和有限控制。

## 非目标

- 替代 Gitea 作为任务跟踪器。
- 验证 issue body 质量、ADR 引用或 acceptance criteria。
- 触发 Gitea Actions。
- 在 V1 支持多个仓库或多个 Dispatcher 实例。
- 编辑 issue title、body、comments 或非 `agent:*` labels。
- 跨重启持久化 runtime suspension、process table 或 dispatch attempts。

## 调度模型

候选 issue 必须满足：

- 拥有 `ready-for-agent`
- 拥有且只拥有一个 Agent State Label
- 状态必须是 `agent:unassigned`
- 拥有且只拥有一个优先级 label：`P0`、`P1`、`P2` 或 `P3`
- 所有 `Depends-On: #12, #13` 依赖都已满足，即依赖 issue 为 `agent:done`

候选 issue 排序规则：

```text
P0 > P1 > P2 > P3
同优先级 -> issue number 升序
```

## Agent State Labels

`agent:*` labels 互斥。每个 issue 最多只能有一个。

| Label | Owner | 含义 |
|---|---|---|
| `agent:unassigned` | upstream triage | 可调度 |
| `agent:assigned` | dispatcher | 已调度，等待 agent 接受 |
| `agent:running` | agent | agent 已接受 issue |
| `agent:reviewing` | agent | agent 进入 review/delivery 状态 |
| `agent:done` | agent | agent 已完成 issue |
| `agent:failed` | dispatcher/agent | 调度或执行失败 |

当 Dispatcher 设置 `agent:*` label 时，必须移除已有 `agent:*` labels，添加目标 label，重新读取 issue，并确认最终状态后才允许启动 runtime。

## Runtime 模型

V1 支持本地 CLI runtimes：

- `claude`
- `codex`

Dispatcher 使用 `asyncio.create_subprocess_exec` 直接启动 CLI。它不触发 Gitea Actions。每个 Agent Runtime 通过 runtime-specific prompt template 获取启动指令。

路由模式：

- single-agent mode：始终使用配置的 runtime
- multi-agent mode：在可用 runtimes 之间 round-robin

## Worktree 模型

Dispatcher 不创建 branch 或 worktree。每个 Dispatch Attempt 只启动一个本地 CLI runtime；runtime 根据自身 prompt/template 决定如何从最新 `origin/master` 创建 branch/worktree。

| 项目 | 规则 |
|---|---|
| dispatcher | 传递 issue/repo/attempt/runtime 上下文 |
| agent runtime | 负责创建和管理 branch/worktree |
| redispatch | 启动新的 CLI attempt；workspace 策略仍归 agent |
| cleanup | V1 不由 dispatcher 管理 |

这让 dispatcher 保持调度职责，workspace 策略可通过 Claude/Codex 各自模板演进。

## Web UI

V1 包含内置 localhost Web UI。

默认地址：

```text
127.0.0.1:8765
```

页面：

- Dashboard
- Queue
- Attempts
- Runtimes
- Issue Detail
- Logs
- Settings

允许的控制：

- pause dispatcher
- resume dispatcher
- poll now
- supervise now
- limited redispatch

V1 明确不支持：

- 编辑 issue
- 编辑任意 label
- kill process
- 删除 worktree

## 配置

规划中的配置格式为 YAML。默认路径：

```text
./dispatcher.yaml
```

Secrets 只从环境变量读取。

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

## 计划技术栈

| 层 | 选择 |
|---|---|
| language | Python |
| config | YAML |
| Gitea API | `httpx` |
| git | `git` / `git.exe` subprocess |
| process | `asyncio.create_subprocess_exec` |
| web API | FastAPI |
| web server | uvicorn |
| UI | simple HTML + JavaScript/HTMX |
| logs | stdlib logging + per-attempt log file |
| state | memory only |

## 文档

- [Context](CONTEXT.md)
- [Design](docs/DESIGN.md)
- [ADR 0001：Gitea Issues as source of truth](docs/adr/0001-gitea-issues-source-of-truth.md)
- [ADR 0002：Local CLI dispatcher](docs/adr/0002-local-cli-dispatcher.md)
- [ADR 0003：Agent-owned branch/worktree](docs/adr/0003-fresh-worktree-per-attempt.md)
- [ADR 0004：Web UI as observation surface](docs/adr/0004-web-ui-observation-surface.md)

## 实现 Issues

实现已拆成 `ready-for-agent` GitHub issues：

- [Source of truth issues #5-#12](https://github.com/pixel7868/You_Dispatcher/issues?q=is%3Aissue%20%235%20OR%20%236%20OR%20%237%20OR%20%238%20OR%20%239%20OR%20%2310%20OR%20%2311%20OR%20%2312)
- [Runtime dispatcher issues #13-#20](https://github.com/pixel7868/You_Dispatcher/issues?q=is%3Aissue%20%2313%20OR%20%2314%20OR%20%2315%20OR%20%2316%20OR%20%2317%20OR%20%2318%20OR%20%2319%20OR%20%2320)
- [Worktree issues #21-#28](https://github.com/pixel7868/You_Dispatcher/issues?q=is%3Aissue%20%2321%20OR%20%2322%20OR%20%2323%20OR%20%2324%20OR%20%2325%20OR%20%2326%20OR%20%2327%20OR%20%2328)
- [Web UI issues #29-#36](https://github.com/pixel7868/You_Dispatcher/issues?q=is%3Aissue%20%2329%20OR%20%2330%20OR%20%2331%20OR%20%2332%20OR%20%2333%20OR%20%2334%20OR%20%2335%20OR%20%2336)

## 本地 Secret 说明

开发时如果使用本地 token，请放在未跟踪文件中。本仓库忽略 `.secrets/`，用于保存本地私密材料。
