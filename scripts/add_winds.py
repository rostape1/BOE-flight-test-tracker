"""Adds estimated winds aloft, true airspeed, Mach and indicated airspeed to saved flights.

The trackers only report ground speed (speed over the ground). Speed through the air is ground speed
minus the wind, and the wind comes from a weather model: Open-Meteo's Historical Forecast API
(https://open-meteo.com/en/docs/historical-forecast-api, "best match" model, pressure levels).
Everything added here is an ESTIMATE: model winds at cruise height are usually within 10-20 kt.

For each flight in flights/ without an "air" list (all of them with --force), this samples the
airborne track about once a minute and stores
    "air": [[t, wind_from_deg, wind_kt, tas_kt, mach, ias_kt], ...]
where t is in seconds after the file's "timestamp".

Usage: python3 scripts/add_winds.py [--force]
"""
import glob, gzip, json, math, os, sys, time, urllib.parse, urllib.request

API = "https://historical-forecast-api.open-meteo.com/v1/forecast"
LEVELS = [1000, 975, 950, 925, 900, 850, 800, 700, 600, 500, 400, 300, 250, 200, 150]   # hPa
SAMPLE_S = 60
GRID = 0.5          # degrees: positions are grouped to this grid so one request covers a flight


def pressure_hpa(ft):
    """Pressure at a pressure altitude (what the trackers' barometric altitude is), standard atmosphere."""
    if ft <= 36089:
        return 1013.25 * (1 - 6.8756e-6 * ft) ** 5.2559
    return 226.32 * math.exp(-(ft - 36089) / 20806)


def ias_from_mach(mach, p):
    """Calibrated airspeed (what the speed tape shows, ~IAS) from Mach and static pressure, subsonic."""
    qc = p * ((1 + 0.2 * mach * mach) ** 3.5 - 1)
    return 661.47 * math.sqrt(5 * ((qc / 1013.25 + 1) ** (2 / 7) - 1))


def fetch(locs, d0, d1):
    hourly = [f"{v}_{l}hPa" for l in LEVELS for v in ("wind_speed", "wind_direction", "temperature")]
    q = {"latitude": ",".join(f"{a:.2f}" for a, _ in locs), "longitude": ",".join(f"{b:.2f}" for _, b in locs),
         "hourly": ",".join(hourly), "start_date": d0, "end_date": d1, "wind_speed_unit": "kn",
         "timeformat": "unixtime", "timezone": "GMT"}
    url = API + "?" + urllib.parse.urlencode(q)
    for attempt in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "boe-flight-history"}), timeout=60) as r:
                out = json.load(r)
            return out if isinstance(out, list) else [out]
        except Exception as e:
            print("  weather request failed:", e)
            time.sleep((60 if "429" in str(e) else 5) * (attempt + 1))     # 429: free-tier rate limit, wait it out
    return None


def at_level(h, k, p):
    """Wind (east, north components toward which it blows, kt) and temperature (C) at pressure p, hour index k."""
    def get(l):
        s, d, t = h[f"wind_speed_{l}hPa"][k], h[f"wind_direction_{l}hPa"][k], h[f"temperature_{l}hPa"][k]
        if s is None or d is None or t is None: return None
        return (-s * math.sin(math.radians(d)), -s * math.cos(math.radians(d)), t)
    p = max(LEVELS[-1], min(LEVELS[0], p))
    for hi, lo in zip(LEVELS, LEVELS[1:]):          # hi = higher pressure (lower down)
        if lo <= p <= hi:
            a, b = get(hi), get(lo)
            if a is None or b is None: return a or b
            f = math.log(hi / p) / math.log(hi / lo)
            return tuple(x + (y - x) * f for x, y in zip(a, b))
    return None


def process(path, force):
    with gzip.open(path, "rt") as f:
        d = json.load(f)
    if "air" in d and not force:
        return False
    T0, tr = d["timestamp"], d["trace"]
    samples, last_t, prev_t = [], -1e9, None
    for e in tr:
        ok = e[1] is not None and isinstance(e[3], (int, float)) and e[4] and e[5] is not None
        gap = prev_t is not None and e[0] - prev_t > 60
        prev_t = e[0]
        if not ok or e[0] - last_t < SAMPLE_S:
            continue
        if gap:              # heading right after a coverage gap is often stale: wait for the next point
            continue
        samples.append(e); last_t = e[0]
    if not samples:
        d["air"] = []
    else:
        cells = sorted({(round(e[1] / GRID) * GRID, round(e[2] / GRID) * GRID) for e in samples})
        t0, t1 = T0 + samples[0][0], T0 + samples[-1][0]
        d0, d1 = time.strftime("%Y-%m-%d", time.gmtime(t0)), time.strftime("%Y-%m-%d", time.gmtime(t1))
        data = []
        for i in range(0, len(cells), 50):                 # keep each request a sensible size
            part = fetch(cells[i:i + 50], d0, d1)
            if part is None:
                print("  no weather data for", os.path.basename(path)); return False
            data += part
        by_cell = dict(zip(cells, data))
        air = []
        for e in samples:
            h = by_cell[(round(e[1] / GRID) * GRID, round(e[2] / GRID) * GRID)]["hourly"]
            ts, t = h["time"], T0 + e[0]
            k = max(0, min(len(ts) - 2, int((t - ts[0]) // 3600)))
            p = pressure_hpa(e[3])
            a, b = at_level(h, k, p), at_level(h, k + 1, p)
            if a is None or b is None: continue
            f = max(0, min(1, (t - ts[k]) / 3600))
            we, wn, tc = (x + (y - x) * f for x, y in zip(a, b))
            ge, gn = e[4] * math.sin(math.radians(e[5])), e[4] * math.cos(math.radians(e[5]))
            tas = math.hypot(ge - we, gn - wn)
            mach = tas / (38.967854 * math.sqrt(tc + 273.15))
            air.append([round(e[0], 1), round((math.degrees(math.atan2(-we, -wn)) + 360) % 360), round(math.hypot(we, wn)),
                        round(tas), round(mach, 3), round(ias_from_mach(mach, p)) if mach < 1 else None])
        d["air"] = air
    d["air_source"] = "Open-Meteo Historical Forecast API (best match), estimate"
    with open(path, "wb") as raw, gzip.GzipFile(fileobj=raw, mode="wb", mtime=0) as f:
        f.write(json.dumps(d, separators=(",", ":")).encode())
    print(" ", os.path.basename(path), len(d["air"]), "wind samples")
    return True


def main(argv):
    force = "--force" in argv
    n = 0
    for path in sorted(glob.glob(os.path.join(os.path.dirname(__file__), "..", "flights", "*.json.gz"))):
        try:
            if process(path, force):
                n += 1
                time.sleep(10)                       # stay well inside the free tier's per-minute limit
        except Exception as e:                       # one bad flight must not stop the rest
            print("  skipped", os.path.basename(path), e)
    print("winds added to", n, "flights")


if __name__ == "__main__":
    main(sys.argv[1:])
