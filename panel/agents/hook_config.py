"""Shared implementation for the install and uninstall entry points."""

import argparse
from datetime import datetime, timezone
import difflib
import json
import os
from pathlib import Path
import stat
import tempfile


_MARK = "#turzx-panel"
_COMMON = (
    "UserPromptSubmit", "PreToolUse", "PostToolUse", "PermissionRequest",
    "Stop", "SessionStart", "SessionEnd",
)
_EVENTS = {
    "claude": _COMMON + ("Notification", "PostToolUseFailure", "StopFailure"),
    "codex": _COMMON + ("Interrupt",),
}


def _handler(agent, event):
    url = f"http://127.0.0.1:47391/hook/{agent}"
    curl = '-q --silent --noproxy "*" --max-time 0.8 --data-binary @-'
    binary = "curl.exe" if os.name == "nt" and agent == "claude" else "curl"
    handler = {
        "type": "command",
        "command": f'{binary} {curl} "{url}" >/dev/null 2>&1; exit 0 {_MARK}',
        "async": agent == "claude" or event != "SessionEnd",
        "timeout": 1,
    }
    if agent == "codex":
        # Explicit cmd invocation works under either Windows hook shell and keeps
        # the inherited stdin stream byte-for-byte. curl omits the URL fragment.
        handler["commandWindows"] = (
            'cmd.exe /d /s /c "curl.exe -q --silent --noproxy * --max-time 0.8 '
            f'--data-binary @- {url}{_MARK} >NUL 2>&1 & exit /b 0"'
        )
    return handler


def _marked(handler):
    return isinstance(handler, dict) and any(
        isinstance(handler.get(key), str) and _MARK in handler[key]
        for key in ("command", "commandWindows", "command_windows")
    )


def _install(config, agent):
    hooks = config.setdefault("hooks", {})
    if not isinstance(hooks, dict):
        raise ValueError("hooks must be an object")
    for event in _EVENTS[agent]:
        groups = hooks.setdefault(event, [])
        if not isinstance(groups, list):
            raise ValueError(f"hooks.{event} must be an array")
        if any(
            _marked(handler)
            for group in groups if isinstance(group, dict) and isinstance(group.get("hooks"), list)
            for handler in group["hooks"]
        ):
            continue
        groups.append({"hooks": [_handler(agent, event)]})


def _uninstall(config):
    hooks = config.get("hooks")
    if not isinstance(hooks, dict):
        return
    for event, groups in list(hooks.items()):
        if not isinstance(groups, list):
            continue
        remaining_groups = []
        for group in groups:
            entries = group.get("hooks") if isinstance(group, dict) else None
            if not isinstance(entries, list):
                remaining_groups.append(group)
                continue
            remaining = [entry for entry in entries if not _marked(entry)]
            if remaining == entries:
                remaining_groups.append(group)
            elif remaining:
                remaining_groups.append({**group, "hooks": remaining})
        if remaining_groups == groups:
            continue
        if remaining_groups:
            hooks[event] = remaining_groups
        else:
            del hooks[event]


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key: {key!r}")
        result[key] = value
    return result


def _invalid_constant(value):
    raise ValueError(f"invalid JSON constant: {value}")


def _read(path):
    try:
        return path.read_bytes()
    except FileNotFoundError:
        return None


def _plan(path, agent, install):
    raw = _read(path)
    original = raw.decode("utf-8-sig") if raw is not None else ""
    config = json.loads(
        original, object_pairs_hook=_unique_object, parse_constant=_invalid_constant,
    ) if original.strip() else {}
    if not isinstance(config, dict):
        raise ValueError("configuration must be a JSON object")
    before = json.dumps(config, ensure_ascii=False, allow_nan=False)
    if install:
        _install(config, agent)
    else:
        _uninstall(config)
    if json.dumps(config, ensure_ascii=False, allow_nan=False) == before:
        return raw, original, original
    return raw, original, json.dumps(config, ensure_ascii=False, indent=2, allow_nan=False) + "\n"


def _write(path, raw, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    mode = stat.S_IMODE(path.stat().st_mode) if raw is not None else None
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, prefix=f".{path.name}.", delete=False) as out:
            temporary = Path(out.name)
            out.write(content.encode("utf-8"))
            out.flush()
            os.fsync(out.fileno())
        if mode is not None:
            temporary.chmod(mode)
        if _read(path) != raw:
            raise ValueError("configuration changed during this run")
        if raw is not None:
            stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
            backup = path.with_name(f"{path.name}.bak-turzx-{stamp}")
            fd = os.open(backup, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(fd, "wb") as out:
                out.write(raw)
                out.flush()
                os.fsync(out.fileno())
        os.replace(temporary, path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def main(*, install):
    action = "Install" if install else "Uninstall"
    parser = argparse.ArgumentParser(description=f"{action} the turzx panel hooks")
    parser.add_argument("--dry-run", action="store_true", help="show the complete resulting JSON and diff")
    args = parser.parse_args()
    home = Path.home()
    codex_home = Path(os.environ.get("CODEX_HOME") or home / ".codex").expanduser()
    paths = {"claude": home / ".claude" / "settings.json", "codex": codex_home / "hooks.json"}
    try:
        plans = []
        for agent, path in paths.items():
            raw, original, output = _plan(path, agent, install)
            plans.append((path, raw, original, output))
        for path, raw, original, output in plans:
            if args.dry_run:
                print(f"=== {path} ===")
                print(output, end="" if output.endswith("\n") else "\n")
                diff = difflib.unified_diff(
                    original.splitlines(), output.splitlines(), fromfile=str(path),
                    tofile=f"{path} (after)", lineterm="",
                )
                print("\n".join(diff) if original != output else "(no changes)")
            elif original != output:
                _write(path, raw, output)
                print(path)
    except (OSError, ValueError, RecursionError) as error:
        parser.exit(1, f"{path}: {error}\n")
