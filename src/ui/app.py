"""FastAPI application with API endpoints and HTMX pages."""
from __future__ import annotations

from typing import Any, Dict

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse

from src.config import Config

app = FastAPI(title="You Dispatcher")


def create_app(config: Config) -> FastAPI:
    """Create and configure the FastAPI app."""
    from src.scheduler.loop import Scheduler
    scheduler = Scheduler(config)
    app.state.scheduler = scheduler
    app.state.config = config
    app.state._log_lines: list[str] = []

    # --- API Routes ---

    @app.get("/api/status")
    async def api_status():
        return scheduler.status()

    @app.get("/api/queue")
    async def api_queue():
        result = scheduler.queue_info()
        # Enrich with candidate details
        gitea = scheduler.gitea
        try:
            issues = await gitea.list_issues(state="open")
            from src.dependency.resolver import build_dependency_map, collect_done_numbers
            from src.candidate.selector import filter_candidates, skip_reason
            dep_map = build_dependency_map(issues)
            done_nums = collect_done_numbers(issues)
            candidates = filter_candidates(issues, dep_map, done_nums)

            result["candidates"] = [
                {"number": c["number"], "title": c.get("title", ""), "priority": _extract_priority(c)}
                for c in candidates
            ]
            result["skipped"] = []
            for issue in issues:
                num = issue["number"]
                if num not in {c["number"] for c in candidates}:
                    reason = skip_reason(issue, dep_map, done_nums)
                    if reason:
                        result["skipped"].append({"number": num, "reason": reason})
        except Exception:
            result["candidates"] = []
            result["skipped"] = []
        return result

    @app.get("/api/attempts")
    async def api_attempts():
        attempts = []
        for attempt in scheduler.dispatch.attempts:
            attempts.append({
                "issue_number": attempt.issue_number,
                "attempt_number": attempt.attempt_number,
                "runtime_type": attempt.runtime_type,
                "branch": attempt.branch,
                "worktree_path": attempt.worktree_path,
                "pid": attempt.pid,
                "status": attempt.status,
                "inactive_seconds": attempt.inactive_seconds,
                "created_at": attempt.created_at,
                "last_activity_at": attempt.last_activity_at,
            })
        return {"attempts": attempts}

    @app.get("/api/runtimes")
    async def api_runtimes():
        runtimes = []
        for rt_type, rt in scheduler.dispatch.runtimes.items():
            runtimes.append({
                "type": rt_type,
                "status": rt.status.value,
                "active": rt.active_count,
                "available": rt.is_available,
                "assigned_issues": rt.assigned_issues,
                "suspended_until": rt.suspended_until,
            })
        return {"runtimes": runtimes}

    @app.get("/api/issues/{issue_number}")
    async def api_issue(issue_number: int):
        gitea = scheduler.gitea
        issue = await gitea.get_issue(issue_number)
        result = {
            "number": issue.get("number"),
            "title": issue.get("title"),
            "labels": [lbl.get("name", "") for lbl in issue.get("labels", [])],
            "body": issue.get("body", ""),
        }
        # Add dispatch info if exists
        attempt_list = [a for a in scheduler.dispatch.attempts if a.issue_number == issue_number]
        if attempt_list:
            attempt = attempt_list[-1]
            result["attempt"] = {
                "attempt_number": attempt.attempt_number,
                "runtime_type": attempt.runtime_type,
                "branch": attempt.branch,
                "worktree_path": attempt.worktree_path,
                "status": attempt.status,
                "pid": attempt.pid,
            }
        return result

    @app.get("/api/logs")
    async def api_logs(tail: int = 200):
        lines = app.state._log_lines[-tail:]
        return {"lines": lines}

    @app.get("/api/settings")
    async def api_settings():
        return config.to_dict_redacted()

    @app.post("/api/control/pause")
    async def control_pause():
        scheduler.pause()
        return {"status": "paused"}

    @app.post("/api/control/resume")
    async def control_resume():
        scheduler.resume()
        return {"status": "resumed"}

    @app.post("/api/control/poll-now")
    async def control_poll():
        await scheduler.run_once()
        return {"status": "polled"}

    @app.post("/api/control/supervise-now")
    async def control_supervise():
        await scheduler._supervise()
        return {"status": "supervised"}

    @app.post("/api/control/redispatch/{issue_number}")
    async def control_redispatch(issue_number: int):
        attempts = scheduler.dispatch.attempts
        attempts[:] = [a for a in attempts if a.issue_number != issue_number]
        rt = None
        for r in scheduler.dispatch.runtimes.values():
            if issue_number in r.assigned_issues:
                r.assigned_issues.remove(issue_number)
        await scheduler.run_once()
        return {"status": "redispatched", "issue": issue_number}

    # --- Pages ---

    @app.get("/")
    async def index():
        return HTMLResponse(_dashboard_page(app))

    @app.get("/dashboard")
    async def dashboard():
        return HTMLResponse(_dashboard_page(app))

    @app.get("/queue")
    async def queue_page():
        return HTMLResponse(_queue_page(app))

    @app.get("/attempts")
    async def attempts_page():
        return HTMLResponse(_attempts_page(app))

    @app.get("/logs")
    async def logs_page():
        return HTMLResponse(_logs_page(app))

    @app.get("/settings")
    async def settings_page():
        return HTMLResponse(_settings_page(app))

    return app


def _extract_priority(issue: Dict[str, Any]) -> str:
    """Extract priority label from issue labels."""
    for lbl in issue.get("labels", []):
        name = lbl.get("name", "")
        if name in ("P0", "P1", "P2", "P3"):
            return name
    return ""


# --- Page Templates ---

def _base_html(title: str, body: str) -> str:
    return f"""\
<!DOCTYPE html>
<html>
<head><title>{title}</title>
<meta http-equiv="refresh" content="5">
<style>
body {{ font-family: monospace; margin: 20px; }}
table {{ border-collapse: collapse; width: 100%; }}
th, td {{ border: 1px solid #ccc; padding: 6px; text-align: left; }}
th {{ background: #f4f4f4; }}
a {{ color: #0366d6; }}
</style>
</head>
<body>
<h1>{title}</h1>
<nav><a href="/dashboard">Dashboard</a> | <a href="/queue">Queue</a> | <a href="/attempts">Attempts</a> | <a href="/logs">Logs</a> | <a href="/settings">Settings</a></nav>
<hr>
{body}
</body>
</html>"""


def _dashboard_page(app: FastAPI) -> str:
    s = app.state.scheduler.status()
    capacity = f"{s['capacity_used']}/{s['capacity_max']}"
    paused = "PAUSED" if s["paused"] else "RUNNING"
    body = f"""\
<p>Status: <strong>{paused}</strong> | Capacity: {capacity}</p>
<h2>Runtimes</h2>
<table>
<tr><th>Type</th><th>Status</th><th>Active</th></tr>
"""
    for rt_type, info in s.get("runtimes", {}).items():
        body += f"<tr><td>{rt_type}</td><td>{info['status']}</td><td>{info['active']}</td></tr>\n"
    body += "</table>"
    body += f"""
<div>
<button onclick="fetch('/api/control/pause',{{method:'POST'}})">Pause</button>
<button onclick="fetch('/api/control/resume',{{method:'POST'}})">Resume</button>
<button onclick="fetch('/api/control/poll-now',{{method:'POST'}})">Poll Now</button>
</div>"""
    return _base_html("Dispatcher Dashboard", body)


def _queue_page(app: FastAPI) -> str:
    q = app.state.scheduler.queue_info()
    candidates = q.get("candidates", [])
    skipped = q.get("skipped", [])
    body = f"<p>Tracked attempts: {q['attempts']} | Processes: {q['tracked_processes']} | Candidates: {len(candidates)}</p>\n"
    if candidates:
        body += "<table>\n<tr><th>#</th><th>Title</th><th>Priority</th></tr>\n"
        for c in candidates:
            body += f"<tr><td><a href='/api/issues/{c['number']}'>#{c['number']}</a></td><td>{c['title']}</td><td>{c['priority']}</td></tr>\n"
        body += "</table>"
    if skipped:
        body += "<h3>Skipped</h3><table>\n<tr><th>#</th><th>Reason</th></tr>\n"
        for s in skipped:
            body += f"<tr><td>#{s['number']}</td><td>{s['reason']}</td></tr>\n"
        body += "</table>"
    return _base_html("Queue", body)


def _attempts_page(app: FastAPI) -> str:
    body = "<table>\n<tr><th>Issue</th><th>Attempt</th><th>Runtime</th><th>Branch</th><th>PID</th><th>Status</th></tr>\n"
    for attempt in app.state.scheduler.dispatch.attempts:
        pid = attempt.pid or "—"
        body += f"<tr><td><a href='/api/issues/{attempt.issue_number}'>#{attempt.issue_number}</a></td><td>{attempt.attempt_number}</td><td>{attempt.runtime_type}</td><td>{attempt.branch}</td><td>{pid}</td><td>{attempt.status}</td></tr>\n"
    body += "</table>"
    return _base_html("Attempts", body)


def _logs_page(app: FastAPI) -> str:
    lines = app.state._log_lines[-200:]
    body = "<pre>" + "".join(lines) + "</pre>"
    return _base_html("Logs", body)


def _settings_page(app: FastAPI) -> str:
    cfg = app.state.config.to_dict_redacted()
    body = "<table>"
    for section, values in cfg.items():
        body += f"<tr><td><strong>{section}</strong></td><td>"
        if isinstance(values, dict):
            body += "".join(f"{k}: {v}<br>" for k, v in values.items())
        else:
            body = str(values)
        body += "</td></tr>"
    body += "</table>"
    return _base_html("Settings", body)


def _attempts_page(app: FastAPI) -> str:
    body = "<table>\n<tr><th>Issue</th><th>Attempt</th><th>Runtime</th><th>Branch</th><th>Status</th></tr>\n"
    for num, attempt in app.state.scheduler.dispatch.attempts.items():
        body += f"<tr><td><a href='/api/issues/{num}'>#{num}</a></td><td>{attempt.attempt_number}</td><td>{attempt.runtime_type}</td><td>{attempt.branch}</td><td>{attempt.status}</td></tr>\n"
    body += "</table>"
    return _base_html("Attempts", body)


def _logs_page(app: FastAPI) -> str:
    lines = app.state._log_lines[-200:]
    body = "<pre>" + "".join(lines) + "</pre>"
    return _base_html("Logs", body)


def _settings_page(app: FastAPI) -> str:
    cfg = app.state.config.to_dict()
    body = "<table>"
    for section, values in cfg.items():
        body += f"<tr><td><strong>{section}</strong></td><td>"
        if isinstance(values, dict):
            body += "".join(f"{k}: {v}<br>" for k, v in values.items())
        else:
            body = str(values)
        body += "</td></tr>"
    body += "</table>"
    return _base_html("Settings", body)
