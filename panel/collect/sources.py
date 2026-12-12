"""Read and normalize data from the collector's HTTP and GPU sources."""

import csv
import json
import logging
import math
import re
import subprocess
import time
from datetime import date, datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from functools import lru_cache
from urllib.error import HTTPError
from urllib.parse import quote, urlencode
from urllib.request import ProxyHandler, Request, build_opener, urlopen
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import pynvml as nvml


def _location():
    """Weather and sky location. Copy location.example.toml to location.toml (kept out of git) and edit it."""
    import tomllib
    from pathlib import Path
    loc = {"place": "Melbourne", "latitude": -37.8136, "longitude": 144.9631, "timezone": "Australia/Melbourne"}
    path = Path(__file__).with_name("location.toml")
    if path.exists():
        loc |= tomllib.loads(path.read_text(encoding="utf-8"))
    return loc["place"], float(loc["latitude"]), float(loc["longitude"]), loc["timezone"]


PLACE, LATITUDE, LONGITUDE, TIMEZONE = _location()
MELBOURNE = TIMEZONE  # older name, kept for callers
UTC = timezone.utc
SYMBOLS = (
    ("ANT", "ANT"), ("^IXIC", "NASDAQ"), ("^GSPC", "S&P 500"), ("^SOX", "SOX"),
    ("IGV", "IGV"), ("^N225", "NIKKEI"), ("^KS11", "KOSPI"), ("^TWII", "TAIEX"),
)
WMO_TEXT = {
    0: "Clear", 1: "Mostly clear", 2: "Partly cloudy", 3: "Cloudy",
    45: "Fog", 48: "Fog", 51: "Drizzle", 53: "Drizzle", 55: "Drizzle",
    56: "Freezing drizzle", 57: "Freezing drizzle", 61: "Rain", 63: "Rain", 65: "Heavy rain",
    66: "Freezing rain", 67: "Freezing rain", 71: "Snow", 73: "Snow", 75: "Heavy snow",
    77: "Snow grains", 80: "Showers", 81: "Showers", 82: "Heavy showers",
    85: "Snow showers", 86: "Snow showers", 95: "Storm", 96: "Storm with hail", 99: "Storm with hail",
}
WEATHER_FIELDS = {
    "temp_c": "temperature_2m", "feels_c": "apparent_temperature",
    "code": "weather_code", "wind_kmh": "wind_speed_10m", "is_day": "is_day",
}
WEATHER_PARAMS = {
    "latitude": LATITUDE, "longitude": LONGITUDE, "timezone": MELBOURNE,
    "current": ",".join(WEATHER_FIELDS.values()), "daily": "temperature_2m_max,temperature_2m_min",
    "forecast_days": 1,
}
USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0.0.0 Safari/537.36"
LHM_OPENER = build_opener(ProxyHandler({}))
LOG = logging.getLogger(__name__)


def read_json(url, opener=urlopen, timeout=5):
    request = Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
    with opener(request, timeout=timeout) as response:
        return json.load(response)


def number(value):
    result = float(value)
    if not math.isfinite(result):
        raise ValueError(f"non-finite number {value!r}")
    return result


def weather():
    data = read_json("https://api.open-meteo.com/v1/forecast?" + urlencode(WEATHER_PARAMS))
    current = data["current"]
    result = {key: number(current[field]) for key, field in WEATHER_FIELDS.items()}
    result["code"] = int(result["code"])
    result["is_day"] = bool(result["is_day"])
    return dict(result, place=PLACE, text=WMO_TEXT.get(result["code"]),
                hi_c=number(data["daily"]["temperature_2m_max"][0]),
                lo_c=number(data["daily"]["temperature_2m_min"][0]), updated=time.time())


def stock(symbol, label):
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{quote(symbol, safe='')}?range=1d&interval=5m"
    chart = read_json(url)["chart"]
    if chart["error"]:
        raise ValueError(chart["error"])
    meta = chart["result"][0]["meta"]
    price = number(meta["regularMarketPrice"])
    prev = number(meta["chartPreviousClose"])
    regular = meta["currentTradingPeriod"]["regular"]
    now = time.time()
    return dict(sym=symbol, label=label, price=price, prev=prev, chg_pct=round((price / prev - 1) * 100, 2),
                ccy=meta["currency"], market_open=regular["start"] <= now < regular["end"], updated=now)


LL2 = "https://ll.thespacedevs.com/2.3.0/launches/"
LAUNCH_HOUR = 3600
LAUNCH_STATUS = {1: "Go", 2: "TBD", 3: "Success", 4: "Failure", 7: "Partial Failure", 8: "TBC"}
FINISHED = {"Success", "Failure", "Partial Failure"}
EMPTY_LAUNCHES = dict(upcoming=[], recent=[], updated=None)


def short_name(value, limit):
    value = " ".join(value.split())
    if len(value) <= limit:
        return value
    prefix = value[:limit - 1]
    word_end = prefix.rfind(" ")
    return (prefix[:word_end] if word_end >= limit * 0.7 else prefix.rstrip()) + "…"


def parse_launches(payload, *, finished=False, now=None):
    rows = payload["results"]
    if not isinstance(rows, list):
        raise ValueError("LL2 results is not a list")
    result = []
    for row in rows:
        status = LAUNCH_STATUS.get((row.get("status") or {}).get("id"), "TBD")
        if (status in FINISHED) != finished:
            continue
        net = datetime.fromisoformat(row["net"])
        if net.tzinfo is None:
            raise ValueError("LL2 NET is missing its UTC offset")
        webcast = row.get("webcast_live")
        if not finished and now is not None and net.timestamp() <= now and webcast is not True:
            continue
        rocket = (row.get("rocket") or {}).get("configuration") or {}
        provider = row.get("launch_service_provider") or {}
        pad = row.get("pad") or {}
        location = (pad.get("location") or {}).get("name") or pad.get("name") or ""
        location = re.sub(r" (?:Satellite Launch Cent(?:er|re)|Space Force (?:Base|Station))$",
                          "", location.split(",", 1)[0])
        name, separator, mission = (row.get("name") or "").partition(" | ")
        mission = (row.get("mission") or {}).get("name") or (mission if separator else name)
        result.append(dict(
            mission=short_name(mission, 34),
            rocket=short_name(rocket.get("name") or rocket.get("full_name") or name or "Rocket", 24),
            provider=short_name(provider.get("abbrev") or provider.get("name") or "", 16),
            location=short_name(location, 23),
            net=int(net.timestamp()), status=status,
            webcast_live=webcast if isinstance(webcast, bool) else None,
        ))
    return sorted(result, key=lambda launch: launch["net"], reverse=finished)[:4 if finished else 8]


def retry_after(error):
    value = error.headers.get("Retry-After") if error.headers else None
    if value:
        try:
            return int(value)
        except ValueError:
            try:
                return parsedate_to_datetime(value).timestamp() - time.time()
            except (ValueError, TypeError, OverflowError):
                pass
    return 0


class LaunchSource:
    def __init__(self):
        self.failures = 0
        self.delay = LAUNCH_HOUR

    def sample(self):
        try:
            now = time.time()
            lookback = datetime.fromtimestamp(now - LAUNCH_HOUR, UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
            query = urlencode(dict(limit=10, ordering="net", status__ids="1,2,5,6,8", net__gte=lookback))
            upcoming = parse_launches(read_json(LL2 + "upcoming/?" + query), now=now)
            recent = parse_launches(read_json(LL2 + "previous/?limit=4&ordering=-net&status__ids=3,4,7"),
                                    finished=True)
        except Exception as error:
            self.failures = min(self.failures + 1, 4)
            self.delay = LAUNCH_HOUR * 2 ** (self.failures - 1)
            if isinstance(error, HTTPError) and error.code == 429:
                self.delay = max(self.delay, 2 * LAUNCH_HOUR, retry_after(error))
            raise
        self.failures = 0
        self.delay = LAUNCH_HOUR
        return dict(upcoming=upcoming, recent=recent, updated=time.time())


try:
    MELBOURNE_ZONE = ZoneInfo(MELBOURNE)
except ZoneInfoNotFoundError:
    MELBOURNE_ZONE = None

DAY_SECONDS = 86400


def first_sunday(year, month):
    first = date(year, month, 1)
    return first + timedelta(days=(6 - first.weekday()) % 7)


def melbourne_time(timestamp):
    utc = datetime.fromtimestamp(timestamp, UTC)
    if MELBOURNE_ZONE is not None:
        return utc.astimezone(MELBOURNE_ZONE)
    # On Windows without IANA data, use Victoria's rules in effect since 2008.
    # Both transitions occur at 16:00 UTC on the preceding Saturday.
    end = datetime.combine(first_sunday(utc.year, 4), datetime.min.time(), UTC) - timedelta(hours=8)
    start = datetime.combine(first_sunday(utc.year, 10), datetime.min.time(), UTC) - timedelta(hours=8)
    return utc.astimezone(timezone(timedelta(hours=10 if end <= utc < start else 11)))


def melbourne_midnight(day):
    # A UTC probe at 14:00 on the preceding day is midnight or 01:00 locally.
    probe = datetime.combine(day, datetime.min.time(), UTC) - timedelta(hours=10)
    return melbourne_time(probe.timestamp()).replace(hour=0).timestamp()


def days_since_j2000(timestamp):
    return timestamp / DAY_SECONDS - 10957.5


def sin_deg(angle):
    return math.sin(math.radians(angle))


def cos_deg(angle):
    return math.cos(math.radians(angle))


def sun_coordinates(days):
    # NOAA solar mean longitude, equation of centre and apparent longitude.
    t = days / 36525
    mean = (280.46646 + t * (36000.76983 + 0.0003032 * t)) % 360
    anomaly = (357.52911 + t * (35999.05029 - 0.0001537 * t)) % 360
    centre = ((1.914602 - t * (0.004817 + 0.000014 * t)) * sin_deg(anomaly)
              + (0.019993 - 0.000101 * t) * sin_deg(2 * anomaly) + 0.000289 * sin_deg(3 * anomaly))
    node = 125.04 - 1934.136 * t
    obliquity = 23.439291 - t * (0.0130042 + t * (0.00000016 - 0.000000504 * t))
    return mean + centre - 0.00569 - 0.00478 * sin_deg(node), obliquity + 0.00256 * cos_deg(node)


def moon_coordinates(days):
    # Largest terms of Meeus chapter 47, sufficient for minute-scale rise/set
    # and calendar-day phase dates. Coordinates are geocentric; distance is km.
    t = days / 36525
    mean = (218.3164477 + 13.17639648 * days - 0.0015786 * t*t) % 360
    d = (297.8501921 + 12.19074912 * days - 0.0018819 * t*t) % 360
    m = (357.5291092 + 0.98560028 * days - 0.0001536 * t*t) % 360
    p = (134.9633964 + 13.06499295 * days + 0.0087414 * t*t) % 360
    f = (93.2720950 + 13.22935024 * days - 0.0036539 * t*t) % 360
    lon = (mean + 6.288774 * sin_deg(p) + 1.274027 * sin_deg(2*d - p)
           + 0.658314 * sin_deg(2*d) + 0.213618 * sin_deg(2*p)
           - 0.185116 * sin_deg(m) - 0.114332 * sin_deg(2*f)
           + 0.058793 * sin_deg(2*d - 2*p) + 0.057066 * sin_deg(2*d - m - p)
           + 0.053322 * sin_deg(2*d + p) + 0.045758 * sin_deg(2*d - m)
           - 0.040923 * sin_deg(m - p) - 0.034720 * sin_deg(d) - 0.030383 * sin_deg(m + p)
           + 0.015327 * sin_deg(2*d - 2*f) - 0.012528 * sin_deg(2*f + p)
           + 0.010980 * sin_deg(p - 2*f) + 0.010675 * sin_deg(4*d - p))
    lat = (5.128122 * sin_deg(f) + 0.280602 * sin_deg(p + f) + 0.277693 * sin_deg(p - f)
           + 0.173237 * sin_deg(2*d - f) + 0.055413 * sin_deg(2*d - p + f)
           + 0.046271 * sin_deg(2*d - p - f) + 0.032573 * sin_deg(2*d + f)
           + 0.017198 * sin_deg(2*p + f) + 0.009266 * sin_deg(2*d + p - f)
           + 0.008822 * sin_deg(2*p - f) + 0.008216 * sin_deg(2*d - m - f))
    distance = (385000.56 - 20905.36 * cos_deg(p) - 3699.11 * cos_deg(2*d - p)
                - 2955.97 * cos_deg(2*d) - 569.93 * cos_deg(2*p)
                + 246.16 * cos_deg(2*p - 2*d) - 204.59 * cos_deg(2*d - m)
                - 170.73 * cos_deg(2*d + p) - 152.14 * cos_deg(2*d - m - p))
    return lon, lat, distance


def horizontal(days, lon, lat, obliquity, latitude, longitude):
    x = cos_deg(lat) * cos_deg(lon)
    y = cos_deg(lat) * sin_deg(lon) * cos_deg(obliquity) - sin_deg(lat) * sin_deg(obliquity)
    z = cos_deg(lat) * sin_deg(lon) * sin_deg(obliquity) + sin_deg(lat) * cos_deg(obliquity)
    ra, dec = math.degrees(math.atan2(y, x)), math.degrees(math.asin(z))
    t = days / 36525
    sidereal = 280.46061837 + 360.98564736629 * days + 0.000387933 * t*t - t**3 / 38710000
    hour_angle = (sidereal + longitude - ra + 180) % 360 - 180
    altitude = math.asin(sin_deg(latitude) * sin_deg(dec)
                         + cos_deg(latitude) * cos_deg(dec) * cos_deg(hour_angle))
    return math.degrees(altitude), hour_angle


def zero_crossing(sample, lo, hi, rising):
    while hi - lo > 0.5:
        mid = (lo + hi) / 2
        if (sample(mid) >= 0) == rising:
            hi = mid
        else:
            lo = mid
    return (lo + hi) / 2


def daily_crossings(sample, start, end):
    above = sample(start) >= 0
    lo = start
    while lo < end:
        hi = min(lo + 600, end)
        next_above = sample(hi) >= 0
        if next_above != above:
            yield zero_crossing(sample, lo, hi, next_above), next_above
        lo, above = hi, next_above


def sky_clock(timestamp):
    if timestamp is None:
        return None
    local = melbourne_time(timestamp)
    rounded = melbourne_time(timestamp + 30)
    return (rounded if rounded.date() == local.date() else local).strftime("%H:%M")


@lru_cache(maxsize=4)
def daily_sky(day, latitude, longitude):
    start = melbourne_midnight(day)
    end = melbourne_midnight(day + timedelta(days=1))

    @lru_cache(maxsize=None)
    def sun_at(timestamp):
        days = days_since_j2000(timestamp)
        lon, obliquity = sun_coordinates(days)
        return horizontal(days, lon, 0, obliquity, latitude, longitude)

    def moon_horizon(timestamp):
        days = days_since_j2000(timestamp)
        lon, lat, distance = moon_coordinates(days)
        altitude, _ = horizontal(days, lon, lat, sun_coordinates(days)[1], latitude, longitude)
        parallax = math.degrees(math.asin(6378.14 / distance))
        # Geocentric altitude of the upper limb at an apparent level horizon.
        return altitude - (0.7275 * parallax - 0.5667)

    def event(sample, rising):
        return next((ts for ts, up in daily_crossings(sample, start, end) if up == rising), None)

    rise, setting = (event(lambda ts: sun_at(ts)[0] + 0.833, rising) for rising in (True, False))
    moon_events = {up: ts for ts, up in daily_crossings(moon_horizon, start, end)}
    return dict(
        sunrise=sky_clock(rise), sunset=sky_clock(setting),
        civil_dawn=sky_clock(event(lambda ts: sun_at(ts)[0] + 6, True)),
        civil_dusk=sky_clock(event(lambda ts: sun_at(ts)[0] + 6, False)),
        golden_hour=sky_clock(event(lambda ts: sun_at(ts)[0] - 6, False)),
        solar_noon=sky_clock(event(lambda ts: sin_deg(sun_at(ts)[1]), True)),
        day_length_min=round((setting - rise) / 60) if rise is not None and setting is not None else None,
        moonrise=sky_clock(moon_events.get(True)), moonset=sky_clock(moon_events.get(False)),
    )


def moon_elongation(timestamp):
    days = days_since_j2000(timestamp)
    return (moon_coordinates(days)[0] - sun_coordinates(days)[0]) % 360


def next_moon_date(timestamp, elongation, target):
    advance = (target - elongation) % 360 or 360
    # Bracket near the mean synodic estimate to avoid the signed angle's wrap
    # at the opposite phase.
    estimate = timestamp + advance / 360 * 29.53059 * DAY_SECONDS
    lo = max(timestamp, estimate - 4 * DAY_SECONDS)
    hi = estimate + 4 * DAY_SECONDS
    crossing = zero_crossing(lambda ts: (moon_elongation(ts) - target + 180) % 360 - 180,
                             lo, hi, True)
    return melbourne_time(crossing).date().isoformat()


def moon_phase(timestamp):
    days = days_since_j2000(timestamp)
    lon, lat, distance = moon_coordinates(days)
    elongation = (lon - sun_coordinates(days)[0]) % 360
    separation = math.acos(cos_deg(elongation) * cos_deg(lat))
    sun_distance = 149597870.7
    phase_angle = math.atan2(sun_distance * math.sin(separation),
                             distance - sun_distance * math.cos(separation))
    principal = round(elongation / 90)
    if abs(elongation - principal * 90) <= 6:
        phase = ("New Moon", "First Quarter", "Full Moon", "Last Quarter")[principal % 4]
    else:
        phase = ("Waxing Crescent", "Waxing Gibbous", "Waning Gibbous", "Waning Crescent")[int(elongation / 90)]
    return dict(moon_phase=phase, moon_illumination=round(50 * (1 + math.cos(phase_angle))),
                moon_waxing=elongation < 180, next_full_moon=next_moon_date(timestamp, elongation, 180),
                next_new_moon=next_moon_date(timestamp, elongation, 0))


class SkySource:
    def __init__(self, latitude=LATITUDE, longitude=LONGITUDE):
        self.latitude, self.longitude = latitude, longitude
        self.key = None
        self.value = None

    def sample(self, timestamp):
        day = melbourne_time(timestamp).date()
        key = (day, int(timestamp // 60))
        if self.key != key:
            self.value = dict(date=day.isoformat(), updated=timestamp,
                              **daily_sky(day, self.latitude, self.longitude), **moon_phase(timestamp))
            self.key = key
        return self.value


def sensor_nodes(node):
    if node.get("SensorId"):
        yield node
    for child in node.get("Children", []) or []:
        yield from sensor_nodes(child)


def lhm_cpu():
    tree = read_json("http://127.0.0.1:8085/data.json", LHM_OPENER.open, timeout=1)
    sensors = {"temperature": {}, "power": {}}
    for node in sensor_nodes(tree):
        path = node["SensorId"].lower().strip("/").split("/")
        if len(path) < 4 or path[0] not in {"intelcpu", "amdcpu", "cpu"} or path[2] not in sensors:
            continue
        match = re.match(r"\s*(-?\d+(?:[.,]\d+)?)", str(node.get("Value", "")))
        raw = node.get("RawValue")
        if isinstance(raw, (int, float)):
            value = number(raw)
        elif match:
            value = number(match[1].replace(",", "."))
        else:
            continue
        sensors[path[2]][node["Text"].strip().lower()] = value

    def pick(kind, names):
        return next((sensors[kind][name] for name in names if name in sensors[kind]), None)

    return {
        "temp_c": pick("temperature", ("cpu package", "core (tctl/tdie)", "core (tdie)", "core (tctl)", "cpu (tctl/tdie)")),
        "power_w": pick("power", ("cpu package", "package", "cpu package power")),
    }


def vram_percent(used, total):
    return round(100 * used / total, 2)


class GpuSource:
    def __init__(self):
        self.handle = None
        self.initialized = False
        self.next_nvml = 0.0
        self.next_smi = 0.0

    def close(self):
        self.handle = None
        if self.initialized:
            self.initialized = False
            try:
                nvml.nvmlShutdown()
            except nvml.NVMLError as error:
                LOG.warning("NVML shutdown: %s", error)

    def read_nvml(self):
        if self.handle is None:
            nvml.nvmlInit()
            self.initialized = True
            for index in range(nvml.nvmlDeviceGetCount()):
                handle = nvml.nvmlDeviceGetHandleByIndex(index)
                if "RTX 5090" in nvml.nvmlDeviceGetName(handle):
                    self.handle = handle
                    break
            if self.handle is None:
                raise ValueError("RTX 5090 not found")
        handle = self.handle
        memory = nvml.nvmlDeviceGetMemoryInfo(handle)
        return dict(name="RTX 5090", load=float(nvml.nvmlDeviceGetUtilizationRates(handle).gpu),
                    temp_c=float(nvml.nvmlDeviceGetTemperature(handle, nvml.NVML_TEMPERATURE_GPU)),
                    clock_mhz=nvml.nvmlDeviceGetClockInfo(handle, nvml.NVML_CLOCK_GRAPHICS),
                    power_w=nvml.nvmlDeviceGetPowerUsage(handle) / 1000,
                    vram_pct=vram_percent(memory.used, memory.total))

    def read_smi(self):
        query = "name,utilization.gpu,temperature.gpu,clocks.gr,power.draw,memory.used,memory.total"
        data = subprocess.run(["nvidia-smi", f"--query-gpu={query}", "--format=csv,noheader,nounits"],
                              check=True, capture_output=True, text=True, encoding="utf-8", timeout=5,
                              creationflags=subprocess.CREATE_NO_WINDOW)
        for name, load, temp, clock, power, used, total in csv.reader(data.stdout.splitlines(), skipinitialspace=True):
            if "RTX 5090" in name:
                values = {"name": "RTX 5090"}
                for key, raw in (("load", load), ("temp_c", temp), ("clock_mhz", clock), ("power_w", power),
                                 ("vram_pct", used)):
                    try:
                        value = number(raw)
                        if key == "vram_pct":
                            value = vram_percent(value, number(total))
                        values[key] = int(value) if key == "clock_mhz" else value
                    except (ValueError, ZeroDivisionError):
                        LOG.warning("nvidia-smi: %s unavailable", key)
                return values
        raise ValueError("RTX 5090 not found")

    def sample(self):
        now = time.monotonic()
        if now >= self.next_nvml:
            try:
                return self.read_nvml()
            except (nvml.NVMLError, ValueError, ZeroDivisionError) as error:
                LOG.warning("NVML: %s; using nvidia-smi", error)
                self.close()
                self.next_nvml = now + 30
        if now >= self.next_smi:
            self.next_smi = now + 10
            return self.read_smi()
        return {}
