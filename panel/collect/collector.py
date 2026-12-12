"""Write the panel's state feed or display a single snapshot."""

import argparse
from concurrent.futures import ThreadPoolExecutor, wait
from functools import partial
import json
import logging
from logging.handlers import RotatingFileHandler
import os
from pathlib import Path
import tempfile
import time

import psutil

from sources import (EMPTY_LAUNCHES, GpuSource, LaunchSource, PLACE, SYMBOLS, SkySource, WEATHER_FIELDS,
                     lhm_cpu, stock, weather)
from windows_net import physical_interfaces


RUN = Path(__file__).resolve().parents[1] / "run"
LOG = logging.getLogger(__name__)
QUOTE_SPACING = 2
CPU_SENSORS = dict(temp_c=None, power_w=None)
GPU_FIELDS = dict(load=None, temp_c=None, clock_mhz=None, power_w=None, vram_pct=None, name=None)
EMPTY_WEATHER = dict.fromkeys((*WEATHER_FIELDS, "text", "hi_c", "lo_c", "updated")) | {"place": PLACE}
EMPTY_QUOTE = dict(price=None, prev=None, chg_pct=None, ccy=None, market_open=None, updated=None)


class Poll:
    def __init__(self, name, sample, value, interval, *, merge=False, clear_on_failure=False,
                 interval_from_finish=False):
        self.name = name
        self.sample = sample
        self.value = self.initial = value
        self.interval = interval
        self.merge = merge
        self.clear_on_failure = clear_on_failure
        self.interval_from_finish = interval_from_finish
        self.failed = False
        self.due = 0.0
        self.started = 0.0
        self.future = None

    def start(self, executor):
        self.started = time.monotonic()
        self.future = executor.submit(self.sample)

    def finish(self):
        if self.future is None or not self.future.done():
            return
        try:
            value = self.future.result()
            self.value = self.value | value if self.merge else value
            self.failed = False
        except Exception as error:
            if not self.clear_on_failure or not self.failed:
                LOG.warning("%s: %s", self.name, error)
            if self.clear_on_failure:
                self.value = self.initial
            self.failed = True
        finally:
            self.future = None
            base = time.monotonic() if self.interval_from_finish else self.started
            self.due = base + self.interval(self.value, self.failed)


class SystemSource:
    def __init__(self):
        self.net_time = None
        self.net_previous = {}
        self.net_rate = dict(up_bps=None, down_bps=None)
        self.cpu_load = None
        self.cpu_clock = None
        self.ram_pct = None
        self.interfaces = set()
        self.next_interfaces = 0.0
        self.failed = set()
        self.read("CPU load", psutil.cpu_percent, None)
        self.read("network counters", self.network, self.net_rate)

    def read(self, name, sample, previous):
        try:
            value = sample()
        except Exception as error:
            if name not in self.failed:
                LOG.warning("%s: %s", name, error)
                self.failed.add(name)
            return previous
        self.failed.discard(name)
        return value

    def network(self):
        now = time.monotonic()
        if now >= self.next_interfaces:
            self.next_interfaces = now + 30
            self.interfaces = self.read("physical adapter inventory", physical_interfaces, self.interfaces)
        if "physical adapter inventory" in self.failed and not self.interfaces:
            return self.net_rate
        counters = psutil.net_io_counters(pernic=True, nowrap=False)
        current = {name: counters[name] for name in self.interfaces & counters.keys()}
        if self.net_time is not None:
            elapsed = now - self.net_time
            up = down = 0
            for name in current.keys() & self.net_previous.keys():
                latest, previous = current[name], self.net_previous[name]
                up += max(0, latest.bytes_sent - previous.bytes_sent)
                down += max(0, latest.bytes_recv - previous.bytes_recv)
            self.net_rate = dict(up_bps=round(up / elapsed), down_bps=round(down / elapsed))
        self.net_time, self.net_previous = now, current
        return self.net_rate

    @staticmethod
    def clock():
        freq = psutil.cpu_freq()
        if freq is None or freq.current <= 0:
            raise ValueError("psutil has no current CPU frequency")
        return round(freq.current)

    def sample(self, sensors, gpu):
        self.cpu_load = self.read("CPU load", psutil.cpu_percent, self.cpu_load)
        self.cpu_clock = self.read("CPU frequency", self.clock, self.cpu_clock)
        self.ram_pct = self.read("RAM", lambda: psutil.virtual_memory().percent, self.ram_pct)
        return dict(cpu=dict(load=self.cpu_load, clock_mhz=self.cpu_clock, **sensors), gpu=gpu,
                    ram_pct=self.ram_pct, net=self.read("network counters", self.network, self.net_rate))


def quote_interval(value, failed):
    # an hour while the market is shut, a quarter-hour while it trades
    return 3600 if value["market_open"] is False else 900


class Collector:
    def __init__(self, executor):
        self.executor = executor
        self.gpu_source = GpuSource()
        self.gpu = Poll("GPU", self.gpu_source.sample, GPU_FIELDS, lambda value, failed: 0, merge=True)
        self.lhm = Poll("LibreHardwareMonitor", lhm_cpu, CPU_SENSORS,
                        lambda value, failed: 30 if failed else 0, clear_on_failure=True)
        self.weather = Poll("Open-Meteo", weather, EMPTY_WEATHER, lambda value, failed: 600)
        launch_source = LaunchSource()
        self.launches = Poll("Launch Library 2", launch_source.sample, EMPTY_LAUNCHES,
                             lambda value, failed: launch_source.delay, interval_from_finish=True)
        self.sky = SkySource()
        self.background_polls = (self.gpu, self.lhm, self.weather, self.launches)
        self.quotes = [Poll(f"Yahoo {sym}", partial(stock, sym, label), dict(sym=sym, label=label, **EMPTY_QUOTE),
                            quote_interval) for sym, label in SYMBOLS]
        self.next_quote = 0.0

    def update(self):
        for poll in (*self.background_polls, *self.quotes):
            poll.finish()
        now = time.monotonic()
        for poll in self.background_polls:
            if poll.future is None and now >= poll.due:
                poll.start(self.executor)
        if now >= self.next_quote and all(poll.future is None for poll in self.quotes):
            poll = min(self.quotes, key=lambda item: item.due)
            if now >= poll.due:
                poll.start(self.executor)
                self.next_quote = now + QUOTE_SPACING

    def snapshot(self, system):
        timestamp = time.time()
        return dict(ts=timestamp, sys=system.sample(self.lhm.value, self.gpu.value), weather=self.weather.value,
                    quotes=[poll.value for poll in self.quotes],
                    launches=self.launches.value, sky=self.sky.sample(timestamp),
                    agents=self.agents.snapshot() if self.agents else None)

    def once(self):
        # Wait for each quote in order, while independent sources run in parallel.
        for poll in self.background_polls:
            poll.start(self.executor)
        for poll in self.quotes:
            time.sleep(max(0, self.next_quote - time.monotonic()))
            self.next_quote = time.monotonic() + QUOTE_SPACING
            poll.start(self.executor)
            wait([poll.future])
            poll.finish()
        wait([poll.future for poll in self.background_polls])
        for poll in self.background_polls:
            poll.finish()
        system = SystemSource()
        time.sleep(0.2)
        return self.snapshot(system)


def write_state(state):
    payload = json.dumps(state, allow_nan=False, separators=(",", ":")) + "\n"
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=RUN, prefix="state-", suffix=".tmp",
                                     delete=False) as stream:
        path = Path(stream.name)
        try:
            stream.write(payload)
            stream.close()
            # A reader briefly holding the Windows file without delete sharing can block replacement.
            for attempt in range(10):
                try:
                    os.replace(path, RUN / "state.json")
                    return
                except PermissionError:
                    if attempt == 9:
                        raise
                    time.sleep(0.01)
        finally:
            stream.close()
            path.unlink(missing_ok=True)


def run(collector):
    system = SystemSource()
    collector.update()
    time.sleep(0.2)
    tick = time.monotonic()
    LOG.info("Collector started")
    while True:
        collector.update()
        try:
            write_state(collector.snapshot(system))
        except (OSError, ValueError) as error:
            LOG.warning("state.json: %s", error)
        tick += 1
        now = time.monotonic()
        if now > tick:
            tick = now + 1
        time.sleep(tick - now)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--once", action="store_true", help="print one JSON snapshot and exit")
    args = parser.parse_args()
    RUN.mkdir(exist_ok=True)
    handler = RotatingFileHandler(RUN / "collector.log", maxBytes=1024 * 1024, backupCount=1, encoding="utf-8")
    logging.basicConfig(level=logging.INFO, handlers=[handler], format="%(asctime)s %(levelname)s %(message)s")
    executor = ThreadPoolExecutor(max_workers=5)
    collector = Collector(executor)
    collector.agents = None
    if not args.once:
        try:
            from agents import AgentWatcher  # collect/agents.py: hook receiver on 127.0.0.1:47391 + usage polls
            collector.agents = AgentWatcher()
            collector.agents.start()
        except Exception as error:  # the panel still runs without agent status
            LOG.warning("agent watcher: %s", error)
            collector.agents = None
    try:
        with executor:
            if args.once:
                print(json.dumps(collector.once(), allow_nan=False))
            else:
                run(collector)
    except KeyboardInterrupt:
        LOG.info("Collector stopped")
    finally:
        if collector.agents:
            collector.agents.stop()
        collector.gpu_source.close()


if __name__ == "__main__":
    main()
