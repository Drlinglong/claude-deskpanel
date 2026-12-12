"""Loopback hook receiver and read-only CLI quota polling for the panel."""

from dataclasses import dataclass, field
from datetime import date, datetime
from hashlib import sha256
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import math
import os
from pathlib import Path
from queue import Empty, Queue
import re
import shutil
import subprocess
from threading import Event, Lock, Thread
import time


_ROUTES = {"/hook/claude": "claude", "/hook/codex": "codex"}
_INTERVALS = {"claude": 180, "codex": 60}
_MIN_VERSIONS = {"claude": (2, 1, 293), "codex": (0, 175, 0)}
_WINDOWS = ("five_hour", "seven_day")
_QUOTA_FIELDS = {f"{window}_{field}": None for window in _WINDOWS for field in ("pct", "resets")}
_PRIORITY = {"idle": 0, "working": 1, "waiting": 2}
_SESSION_TTL = 600
_MAX_BODY = 8 * 1024 * 1024
_CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)

_WORKING = {
    "UserPromptSubmit", "PreToolUse", "PostToolUse", "PostToolUseFailure",
    "PostToolBatch", "SubagentStart", "SubagentStop", "PreCompact", "PostCompact",
    "TaskCreated", "PreModelRequest", "PostModelRequest",
}
_IDLE = {"SessionStart", "Stop", "StopFailure", "Interrupt"}
_WAITING_NOTIFICATIONS = {
    "permission_prompt", "elicitation_dialog", "elicitation_url_dialog", "agent_needs_input",
}


def _object(value):
    return value if isinstance(value, dict) else {}


def _string(value):
    return value if isinstance(value, str) else ""


def _number(value):
    if isinstance(value, bool):
        return None
    try:
        value = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return value if math.isfinite(value) else None


def _epoch(value):
    number = _number(value)
    if number is not None:
        return number / 1000 if number > 1e11 else number
    try:
        return datetime.fromisoformat(_string(value)).timestamp()
    except (ValueError, OverflowError, OSError):
        return None


def _store_window(result, window, used, resets):
    used = _number(used)
    if used is not None and 0 <= used <= 100:
        result[f"{window}_pct"] = used
    result[f"{window}_resets"] = _epoch(resets)


def _claude_usage(data):
    result = {}
    if data.get("rate_limits_available") is True:
        limits = _object(data.get("rate_limits"))
        for window in _WINDOWS:
            quota = _object(limits.get(window))
            _store_window(result, window, quota.get("utilization"), quota.get("resets_at"))
    return result


def _codex_usage(data, usage, today):
    result = {}
    limits = _object(data.get("rateLimits")) or _object(
        _object(data.get("rateLimitsByLimitId")).get("codex")
    )
    for key in ("primary", "secondary"):
        quota = _object(limits.get(key))
        duration = _number(quota.get("windowDurationMins"))
        if duration is None:
            continue
        if 0 < duration <= 360:
            window = "five_hour"
        elif duration >= 1440:
            window = "seven_day"
        else:
            continue
        _store_window(result, window, quota.get("usedPercent"), quota.get("resetsAt"))

    buckets = usage.get("dailyUsageBuckets")
    if isinstance(buckets, list):
        current = [
            bucket.get("tokens") for bucket in map(_object, buckets)
            if bucket.get("startDate") == today
        ]
        if current and all(type(count) is int and count >= 0 for count in current):
            result["tokens_today"] = sum(current)
    return result


def _cli_path(agent):
    if os.name != "nt":
        return shutil.which(agent)
    executable = shutil.which(f"{agent}.exe")
    if executable or agent != "codex":
        return executable
    # The Windows npm CLI launches a native executable. Own that process directly
    # so cancellation also works with npm installs.
    shim = shutil.which("codex.cmd")
    if shim:
        npm_package = Path(shim).parent / "node_modules" / "@openai" / "codex"
        for base in (npm_package / "node_modules" / "@openai", npm_package.parent):
            for binary in base.glob("codex-win32-*/vendor/*/bin/codex.exe"):
                return str(binary)
        for binary in npm_package.glob("vendor/*/codex/codex.exe"):
            return str(binary)
    return None


def _claude_options():
    env = dict(os.environ)
    env.pop("CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC", None)
    env.update(
        DISABLE_TELEMETRY="1", DISABLE_ERROR_REPORTING="1", DISABLE_AUTOUPDATER="1",
        CLAUDE_CODE_ENABLE_TELEMETRY="0",
    )
    return env


class _JsonProcess:
    """Keep stdin open until the read-only requests finish or the watcher stops."""

    def __init__(self, command, stop, env=None):
        self.command = command
        self.stop = stop
        self.env = env
        self.replies = Queue()

    def __enter__(self):
        self.deadline = time.monotonic() + 30
        self.process = subprocess.Popen(
            self.command, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL, encoding="utf-8", errors="replace",
            env=self.env, creationflags=_CREATE_NO_WINDOW,
        )
        self.reader = Thread(target=self._read_output, daemon=True)
        self.reader.start()
        return self

    def _read_output(self):
        try:
            with self.process.stdout as stdout:
                for line in stdout:
                    try:
                        self.replies.put(_object(json.loads(line)))
                    except (ValueError, RecursionError):
                        continue
        finally:
            self.replies.put(None)

    def send(self, message):
        self.process.stdin.write(json.dumps(message) + "\n")
        self.process.stdin.flush()

    def receive(self, match):
        while not self.stop.is_set():
            remaining = self.deadline - time.monotonic()
            if remaining <= 0:
                break
            try:
                reply = self.replies.get(timeout=min(remaining, 0.2))
            except Empty:
                continue
            if reply is None:
                break
            if match(reply):
                return reply
        return {}

    def __exit__(self, *_):
        try:
            self.process.stdin.close()
        except OSError:
            pass
        try:
            self.process.wait(timeout=0.5)
        except subprocess.TimeoutExpired:
            self.process.kill()
            self.process.wait()
        self.reader.join(timeout=1)


def _query_usage(agent, stop):
    executable = _cli_path(agent)
    if not executable:
        return {}, "CLI unavailable"
    try:
        version = subprocess.run(
            [executable, "--version"], stdin=subprocess.DEVNULL, capture_output=True,
            text=True, encoding="utf-8", errors="replace", timeout=5,
            check=True, creationflags=_CREATE_NO_WINDOW,
        )
        match = re.search(r"(?m)^(?:codex-cli\s+)?(\d+)\.(\d+)\.(\d+)", version.stdout)
        if not match or tuple(map(int, match.groups())) < _MIN_VERSIONS[agent]:
            return {}, "unsupported CLI version"
        if stop.is_set():
            return {}, "cancelled"
        if agent == "claude":
            command = [
                executable, "--safe-mode", "--no-session-persistence", "-p",
                "--input-format", "stream-json", "--output-format", "stream-json", "--verbose",
            ]
            with _JsonProcess(command, stop, _claude_options()) as process:
                process.send({
                    "type": "control_request", "request_id": "turzx-usage",
                    "request": {"subtype": "get_usage", "skip_behaviors": True},
                })
                reply = process.receive(
                    lambda msg: msg.get("type") == "control_response"
                    and _object(msg.get("response")).get("request_id") == "turzx-usage"
                )
            answer = _object(reply.get("response"))
            if answer.get("subtype") != "success":
                return {}, "get_usage rejected or no matching response"
            result = _claude_usage(_object(answer.get("response")))
            return result, ("ok" if any(v is not None for v in result.values()) else "no limits")

        with _JsonProcess([executable, "app-server"], stop) as process:
            process.send({
                "method": "initialize", "id": 1,
                "params": {"clientInfo": {"name": "turzx-panel", "version": "1.0"}},
            })
            reply = process.receive(lambda msg: msg.get("id") == 1)
            if not isinstance(reply.get("result"), dict):
                return {}, "app-server initialize rejected or no response"
            process.send({"method": "initialized"})
            process.send({"method": "account/rateLimits/read", "id": 2})
            process.send({"method": "account/usage/read", "id": 3})
            replies = {}
            for _ in range(2):
                reply = process.receive(lambda msg: type(msg.get("id")) is int and msg["id"] in (2, 3))
                if reply:
                    replies[reply["id"]] = reply
            limits = _object(replies.get(2, {}).get("result"))
            usage = _object(replies.get(3, {}).get("result"))
            result = _codex_usage(limits, usage, date.today().isoformat())
            missing = [name for name, data in (("rateLimits", limits), ("usage", usage)) if not data]
            if missing:
                return result, f"missing or rejected: {', '.join(missing)}"
            return result, ("ok" if any(v is not None for v in result.values()) else "no usage data")
    except (OSError, subprocess.SubprocessError) as error:
        return {}, type(error).__name__


@dataclass
class _Session:
    state: str
    since: float
    seen: float
    expires: float
    tools: dict = field(default_factory=dict)


class _HookHandler(BaseHTTPRequestHandler):
    def setup(self):
        self.request.settimeout(1)
        super().setup()

    def log_message(self, *_):
        pass

    def do_POST(self):
        agent = _ROUTES.get(self.path)
        if agent is None:
            self.send_error(404)
            return
        try:
            size = int(self.headers["Content-Length"] or "")
        except ValueError:
            self.send_error(411)
            return
        if size > _MAX_BODY:
            self.send_error(413)
            return
        if size <= 0 or self.headers.get("Transfer-Encoding"):
            self.send_error(400)
            return
        try:
            body = self.rfile.read(size)
            data = json.loads(body.decode("utf-8")) if len(body) == size else None
        except (ValueError, RecursionError):
            self.send_error(400)
            return
        if not isinstance(data, dict) or not self.server.watcher._event(agent, data):
            self.send_error(400)
            return
        self.send_response(204)
        self.end_headers()


class AgentWatcher:
    """Thread-safe state snapshots after hooks arrive at 127.0.0.1:47391."""

    def __init__(self, *, poll_usage=True):
        self._poll_usage = poll_usage
        self._lock = Lock()
        self._lifecycle = Lock()
        self._stopped = Event()
        self._server = None
        now = time.time()
        self._updated = now
        self._offline_since = {agent: now for agent in _INTERVALS}
        self._sessions = {agent: {} for agent in _INTERVALS}
        self._ended = {agent: {} for agent in _INTERVALS}
        self._usage = {agent: {} for agent in _INTERVALS}
        self._tokens_date = None

    def start(self):
        """Start the receiver and schedule the first usage polls."""
        with self._lifecycle:
            if self._server is not None:
                return
            server = ThreadingHTTPServer(("127.0.0.1", 47391), _HookHandler)
            server.watcher = self
            self._server = server
            self._stopped.clear()
            self._receiver = Thread(target=server.serve_forever, args=(0.2,), daemon=True)
            self._receiver.start()
            self._pollers = []
            if self._poll_usage:
                for agent in _INTERVALS:
                    worker = Thread(target=self._poll, args=(agent,), daemon=True)
                    self._pollers.append(worker)
                    worker.start()

    def stop(self):
        """Release the listening port and cancel usage subprocesses."""
        with self._lifecycle:
            if self._server is None:
                return
            self._stopped.set()
            self._server.shutdown()
            self._receiver.join()
            self._server.server_close()
            for worker in self._pollers:
                worker.join()
            self._server = None

    def _poll(self, agent):
        while not self._stopped.is_set():
            day = date.today()
            usage, status = _query_usage(agent, self._stopped)
            with self._lock:
                if self._stopped.is_set():
                    return
                self._usage[agent] = usage
                if agent == "codex":
                    self._tokens_date = day
                self._updated = time.time()
            self._stopped.wait(_INTERVALS[agent] if status == "ok" else 900)

    def _expire(self, agent, monotonic_now):
        ended = self._ended[agent]
        for key in [key for key, deadline in ended.items() if deadline <= monotonic_now]:
            del ended[key]
        sessions = self._sessions[agent]
        expired = [key for key, session in sessions.items() if session.expires <= monotonic_now]
        if expired:
            expiry = max(sessions[key].seen for key in expired) + _SESSION_TTL
            for key in expired:
                del sessions[key]
            if not sessions:
                self._offline_since[agent] = expiry
            self._updated = max(self._updated, expiry)

    def _event(self, agent, data):
        session_id = _string(data.get("session_id"))
        event = _string(data.get("hook_event_name"))
        if not session_id or not event:
            return False
        key = sha256(session_id.encode("utf-8", errors="surrogatepass")).digest()
        notification = _string(data.get("notification_type"))
        state = None
        if event in _WORKING:
            state = "working"
        elif event in _IDLE or (event == "Notification" and notification == "idle_prompt"):
            state = "idle"
        elif event == "PermissionRequest" or (
            event == "Notification" and notification in _WAITING_NOTIFICATIONS
        ):
            state = "waiting"

        with self._lock:
            now, monotonic_now = time.time(), time.monotonic()
            self._expire(agent, monotonic_now)
            sessions = self._sessions[agent]
            ended = self._ended[agent]
            if event == "SessionEnd":
                previous = sessions.pop(key, None)
                ended[key] = monotonic_now + _SESSION_TTL
                if previous is not None and not sessions:
                    self._offline_since[agent] = now
                self._updated = now
                return True
            if key in ended:
                if event not in {"SessionStart", "UserPromptSubmit"}:
                    return True
                del ended[key]
            if state is None and key not in sessions:
                return True
            session = sessions.setdefault(key, _Session(state, now, now, monotonic_now + _SESSION_TTL))
            if state is not None and session.state != state:
                session.state, session.since = state, now
            session.seen = now
            session.expires = monotonic_now + _SESSION_TTL
            self._update_tools(session, event, data)
            self._updated = now
        return True

    @staticmethod
    def _update_tools(session, event, data):
        name = _string(data.get("tool_name"))[:40]
        tool_id = _string(data.get("tool_use_id")) or _string(data.get("call_id"))
        same_tool = next(
            (key for key in reversed(session.tools) if not name or session.tools[key] == name),
            None,
        )
        if session.state == "idle" or event == "UserPromptSubmit":
            session.tools.clear()
        elif event in {"PreToolUse", "PermissionRequest"} and name:
            if event == "PermissionRequest" and same_tool and not tool_id:
                tool_id = same_tool
            tool_id = tool_id or name
            session.tools.pop(tool_id, None)
            session.tools[tool_id] = name
        elif event in {"PostToolUse", "PostToolUseFailure"}:
            session.tools.pop(tool_id if tool_id in session.tools else same_tool, None)
        elif event == "PostToolBatch":
            session.tools.clear()

    def snapshot(self) -> dict:
        with self._lock:
            monotonic_now = time.monotonic()
            result = {"focus": None}
            candidates = []
            for agent, sessions in self._sessions.items():
                self._expire(agent, monotonic_now)
                winner = max(
                    sessions.values(), key=lambda s: (_PRIORITY[s.state], s.seen), default=None,
                )
                result[agent] = {
                    "state": winner.state if winner else "offline",
                    "tool": winner.tools[next(reversed(winner.tools))] if winner and winner.tools else None,
                    "since": winner.since if winner else self._offline_since[agent],
                    "sessions": len(sessions),
                    "cost_today_usd": None,
                    **_QUOTA_FIELDS,
                    **self._usage[agent],
                }
                if agent == "codex":
                    result[agent]["tokens_today"] = (
                        self._usage[agent].get("tokens_today")
                        if self._tokens_date == date.today() else None
                    )
                if winner:
                    candidates.append((_PRIORITY[winner.state], winner.seen, agent))
            if candidates:
                result["focus"] = max(candidates)[2]
            result["updated"] = self._updated
            return result
