"""Run the placeholder soak and recovery checks on the exclusive rev C serial port."""

import argparse
import os
from pathlib import Path
import re
import signal
import statistics
import subprocess
import sys
from threading import Thread
import time

import paneld


def worker(config: str, inject: bool, scene: str | None) -> None:
    class FaultPanel(paneld.Panel):
        patched = 0
        status_checks = 0
        frozen_counter = 0
        injected_resend = False
        injected_close = False

        def records(self, raw):
            FaultPanel.patched += 1
            if FaultPanel.patched == 8 and not FaultPanel.injected_resend:
                FaultPanel.injected_resend = True
                self.count += 1
                print("TEST skipped one patch sequence", flush=True)
            if FaultPanel.patched == 18 and not FaultPanel.injected_close:
                FaultPanel.injected_close = True
                print("TEST force-closing serial port", flush=True)
                self.close()
            return super().records(raw)

        def status(self):
            reply = super().status()
            FaultPanel.status_checks += 1
            if FaultPanel.status_checks == 22:
                _, FaultPanel.frozen_counter = paneld.parse_status(reply)
                print("TEST holding the reported counter while video still runs", flush=True)
            if 22 <= FaultPanel.status_checks <= 29:
                reply = re.sub(r"renderCnt:\d+", f"renderCnt:{FaultPanel.frozen_counter}", reply)
            return reply

    if inject:
        paneld.Panel = FaultPanel
    Thread(target=lambda: (sys.stdin.readline(), signal.raise_signal(signal.SIGTERM)), daemon=True).start()
    sys.argv = [sys.argv[0], "--config", config, "--debug"]
    if scene:
        sys.argv.extend(("--scene", scene))
    start = time.perf_counter()
    cpu_start = time.process_time()
    paneld.main()
    print(f"TEST elapsed_s={time.perf_counter() - start:.3f} cpu_s={time.process_time() - cpu_start:.3f}", flush=True)


def start_worker(config: Path, output: Path, *, inject: bool = False, scene: str | None = None) -> subprocess.Popen:
    args = [sys.executable, "-B", __file__, "--worker", str(config)]
    if inject:
        args.append("--inject")
    if scene:
        args.extend(("--scene", scene))
    with output.open("wb") as log:
        return subprocess.Popen(args, stdin=subprocess.PIPE, stdout=log, stderr=subprocess.STDOUT)


def kill_worker(process: subprocess.Popen, log: Path) -> int:
    # On Windows, the venv launcher can be a different process from Python.
    started = re.search(r"paneld started pid=(\d+)", log.read_text(encoding="utf-8", errors="replace"))
    pid = int(started[1]) if started else process.pid
    try:
        os.kill(pid, signal.SIGTERM if os.name == "nt" else signal.SIGKILL)
    except ProcessLookupError:
        pass
    process.wait(timeout=10)
    return pid


def wait_for(process: subprocess.Popen, log: Path, fragment: str, timeout: float = 30, *, after: str = "") -> None:
    until = time.monotonic() + timeout
    while time.monotonic() < until:
        data = log.read_text(encoding="utf-8", errors="replace")
        if after:
            data = data.rpartition(after)[2] if after in data else ""
        if fragment in data:
            return
        if process.poll() is not None:
            break
        time.sleep(0.25)
    raise RuntimeError(f"Missing {fragment!r} in {log}:\n{log.read_text(encoding='utf-8', errors='replace')[-3500:]}")


def stop_worker(process: subprocess.Popen, log: Path) -> None:
    process.stdin.write(b"stop\n")
    process.stdin.flush()
    if process.wait(timeout=25) != 0:
        raise RuntimeError(f"Worker exited unsuccessfully, see {log}")
    wait_for(process, log, "Transparent layer acknowledged")


def summarize_soak(log: Path) -> None:
    data = log.read_text(encoding="utf-8")
    ticks = re.findall(r"Tick renderCnt=(\d+) needReSend=(\d+) patch_bytes=(\d+)", data)
    if len(ticks) < 2:
        raise RuntimeError(f"Too few status samples, see {log}")
    counters, resends, sizes = (list(map(int, field)) for field in zip(*ticks))
    # ROM 1.90 rolls this counter from 5119 to zero during normal playback.
    advances = [(b - a) % 5120 for a, b in zip(counters, counters[1:])]
    if not all(advances) or "Video stalled" in data or "Panel transaction failed" in data:
        raise RuntimeError(f"Playback or connection stalled during soak, see {log}")
    elapsed, cpu = map(float, re.search(r"elapsed_s=([\d.]+) cpu_s=([\d.]+)", data).groups())
    print(
        f"SOAK ticks={len(sizes)} render_frames={sum(advances)} "
        f"wraps={sum(b < a for a, b in zip(counters, counters[1:]))} resends={sum(resends)} "
        f"elapsed_s={elapsed:.3f} cpu_s={cpu:.3f} single_core_pct={cpu / elapsed * 100:.3f} "
        f"patch_bytes_min={min(sizes)} avg={statistics.mean(sizes):.1f} "
        f"max={max(sizes)} total={sum(sizes)} bytes_s={sum(sizes) / elapsed:.1f}",
        flush=True,
    )


def verify(seconds: int, output: Path, recovery_only: bool = False) -> None:
    output.mkdir(parents=True, exist_ok=True)
    config = output / "config.toml"
    state = paneld.PANEL_DIR / "run" / "state.json"
    if not state.is_file():
        state = output / "state.json"
        state.write_text(
            '{"ts": %f, "sys": {"cpu": {"load": 42}}, "weather": {"place": "Melbourne", "temp_c": 14}}'
            % time.time(),
            encoding="utf-8",
        )
    source = (paneld.PANEL_DIR / "claude-corp-test.mp4").as_posix()
    config.write_text(
        f'scene = "placeholder"\nbrightness = 60\nstate_path = "{state.as_posix()}"\n'
        f'[scenes.placeholder]\nvideo = "{source}"\npanel_file = "claude-corp-test.mp4"\n'
        f'[scenes.second]\nvideo = "{source}"\npanel_file = "claude-corp-test.mp4"\n',
        encoding="utf-8",
    )
    if not recovery_only:
        log = output / "soak.log"
        process = start_worker(config, log)
        try:
            wait_for(process, log, "Tick renderCnt=")
            print(f"SOAK running pid={process.pid} for {seconds} s", flush=True)
            until = time.monotonic() + seconds
            while time.monotonic() < until:
                if process.poll() is not None:
                    raise RuntimeError(f"Soak exited early, see {log}")
                time.sleep(min(1, max(0, until - time.monotonic())))
            stop_worker(process, log)
            summarize_soak(log)
        finally:
            if process.poll() is None:
                kill_worker(process, log)

    log = output / "killed.log"
    process = start_worker(config, log, scene="second")
    try:
        wait_for(process, log, "Looping video and full layer active scene=second")
        wait_for(process, log, "Tick renderCnt=")
        pid = kill_worker(process, log)
        if "Transparent layer acknowledged" in log.read_text(encoding="utf-8"):
            raise RuntimeError("Forced termination unexpectedly ran graceful cleanup")
        print(f"TEST killed daemon pid={pid}", flush=True)
    finally:
        if process.poll() is None:
            kill_worker(process, log)
    log = output / "recovery.log"
    process = start_worker(config, log, inject=True)
    try:
        wait_for(process, log, "needReSend recovery acknowledged")
        wait_for(process, log, "needReSend=0", after="needReSend recovery acknowledged")
        wait_for(process, log, "Serial connection recovered", timeout=40)
        wait_for(process, log, "Tick renderCnt=", after="Serial connection recovered")
        wait_for(process, log, "Looping video and full layer active scene=placeholder", after="Video stalled")
        replacement = config.with_suffix(".tmp")
        replacement.write_text(
            config.read_text(encoding="utf-8").replace('scene = "placeholder"', 'scene = "second"')
            .replace("brightness = 60", "brightness = 55"),
            encoding="utf-8",
        )
        os.replace(replacement, config)
        wait_for(process, log, "Looping video and full layer active scene=second")
        wait_for(process, log, "Brightness applied percent=55")
        replacement.write_text(
            config.read_text(encoding="utf-8").replace("brightness = 55", "brightness = 60"),
            encoding="utf-8",
        )
        os.replace(replacement, config)
        wait_for(process, log, "Brightness applied percent=60", after="Brightness applied percent=55")
        stop_worker(process, log)
        print("TEST restart, real resend, serial reconnect, stall replay, live controls, and graceful stop passed", flush=True)
    finally:
        if process.poll() is None:
            kill_worker(process, log)

    panel = paneld.Panel()
    try:
        _, before = paneld.parse_status(panel.status())
        time.sleep(1)
        _, after = paneld.parse_status(panel.status())
        if before == after:
            raise RuntimeError("Video counter froze after graceful stop")
        print(f"TEST panel kept playing without the daemon renderCnt={before}..{after}", flush=True)
    finally:
        panel.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seconds", type=int, default=600)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--recovery-only", action="store_true")
    parser.add_argument("--worker")
    parser.add_argument("--inject", action="store_true")
    parser.add_argument("--scene")
    args = parser.parse_args()
    if args.worker:
        worker(args.worker, args.inject, args.scene)
    elif args.output is None or args.seconds < 1:
        parser.error("--output and a positive --seconds are required")
    else:
        verify(args.seconds, args.output, args.recovery_only)
