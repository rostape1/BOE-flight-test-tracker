#!/usr/bin/env python3
"""Add BOE001-BOE004 flights from adsb.lol's daily history archive to flights/ for the replay viewer.

The archive (github.com/adsblol/globe_history_YYYY) publishes one release per UTC day, a few GB
split into parts. This streams it (nothing big is written to disk), keeps only the stretches of
track flown under a BOE001-BOE004 callsign or by one of the four planes themselves (by their ICAO
address, whatever callsign they use), and saves each flight as a small gzip file.

  python3 scripts/fetch_flights.py            # every published day of the last week not yet done
  python3 scripts/fetch_flights.py 2026-12-12 # just that day (redo it)
  python3 scripts/fetch_flights.py --missed 2026-12-12   # only add flights of that day that are not saved yet
  python3 scripts/fetch_flights.py --tar FILE --date 2026-12-12   # test with a local archive
"""
import datetime as dt, gzip, io, json, os, re, sys, tarfile, time, urllib.error, urllib.request
from zoneinfo import ZoneInfo

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
FLIGHTS = os.path.join(ROOT, "flights")
INDEX = os.path.join(FLIGHTS, "index.json")
CALLSIGN = re.compile(r"^BOE0*([1-4])$")
# the planes behind the callsigns: a flight under any other callsign, or none, is kept under the plane's own number
PLANES = {"aa8c98": "BOE001", "aa8c99": "BOE002", "aa8c9a": "BOE003", "aa8c9b": "BOE004"}
MIN_AIR_S = 300       # without a BOE callsign: at least this long in the air at flying speed (not a taxi test)
TZ = ZoneInfo("America/Los_Angeles")
LOOKBACK_DAYS = 7
GAP_S = 1800          # no position for this long, seen on the ground at either side = a new flight
LONG_GAP_S = 3 * 3600  # or no position at all for this long
NAMES = {"B778": "777-8", "B779": "777-9", "B37M": "737 MAX 7", "B38M": "737 MAX 8", "B39M": "737 MAX 9",
         "B3XM": "737 MAX 10", "B788": "787-8", "B789": "787-9", "B78X": "787-10", "B748": "747-8"}


def log(*a):
    print(*a, flush=True)


# ---- archive access -------------------------------------------------------------------------
def api(url):
    req = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json", "User-Agent": "boe-replay"})
    tok = os.environ.get("GITHUB_TOKEN")
    if tok:
        req.add_header("Authorization", "Bearer " + tok)
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


def release_assets(day):
    """Download URLs of the day's prod archive parts, in order, or None if not published yet."""
    tag = "v%s-planes-readsb-prod-0" % day.strftime("%Y.%m.%d")
    try:
        rel = api("https://api.github.com/repos/adsblol/globe_history_%d/releases/tags/%s" % (day.year, tag))
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        raise
    assets = sorted(rel.get("assets", []), key=lambda a: a["name"])
    log("%s: %s" % (tag, ", ".join("%s (%.2f GB)" % (a["name"], a["size"] / 1e9) for a in assets)))
    return [a["browser_download_url"] for a in assets]


class Chain(io.RawIOBase):
    """Reads several URLs back to back as one stream (the archive is split into parts)."""
    def __init__(self, urls):
        self.urls, self.cur = list(urls), None

    def readable(self):
        return True

    def readinto(self, b):
        while True:
            if self.cur is None:
                if not self.urls:
                    return 0
                req = urllib.request.Request(self.urls.pop(0), headers={"User-Agent": "boe-replay"})
                self.cur = urllib.request.urlopen(req, timeout=300)
            n = self.cur.readinto(b)
            if n:
                return n
            self.cur.close()
            self.cur = None


def traces(fileobj):
    """Yields (hex, trace dict) for every aircraft in the archive that is one of ours or mentions a BOE callsign."""
    seen = 0
    with tarfile.open(fileobj=fileobj, mode="r|*") as tar:
        for m in tar:
            if not m.isfile() or "trace_full_" not in m.name:
                continue
            seen += 1
            if seen % 20000 == 0:
                log("  ...%d aircraft checked" % seen)
            hexid = m.name.rsplit("trace_full_", 1)[1].split(".")[0].lower()
            raw = tar.extractfile(m).read()
            if raw[:2] == b"\x1f\x8b":
                raw = gzip.decompress(raw)
            if hexid not in PLANES and b'"BOE' not in raw:
                continue
            yield hexid, json.loads(raw)
    log("  %d aircraft in the archive" % seen)


# ---- flights --------------------------------------------------------------------------------
def flew(leg):
    """Really in the air: off the ground at flying speed for a few minutes."""
    up = [e[0] for e in leg if e[3] != "ground" and isinstance(e[4], (int, float)) and e[4] >= 90]
    return len(up) > 5 and up[-1] - up[0] >= MIN_AIR_S


def boe_flights(d, hexid=None):
    """Splits one aircraft's day into flights: (BOE number, other callsign used or None, points) for each
    one flown under a BOE001-BOE004 callsign or by one of the four planes."""
    ts = d["timestamp"]
    gnd = lambda e: e[3] == "ground"
    legs, cur, last_t = [], [], None
    for e in d["trace"]:
        t = ts + e[0]
        # gaps are usually stretches out of receiver range (low passes at Moses Lake, say): one outing
        # is only split where the plane is seen on the ground at the gap, or after a very long gap
        gap = t - last_t if cur else 0
        if cur and (((len(e) > 6 and e[6] & 2) or gap > GAP_S) and (gnd(cur[-1]) or gnd(e)) or gap > LONG_GAP_S):
            legs.append(cur)
            cur = []
        cur.append(e)
        last_t = t
    if cur:
        legs.append(cur)
    out = []
    for leg in legs:
        cs = other = None
        for e in leg:
            x = e[8] if len(e) > 8 and isinstance(e[8], dict) else None
            name = (x.get("flight") or "").strip() if x else ""
            m = CALLSIGN.match(name)
            if m:
                cs, other = "BOE%03d" % int(m.group(1)), None
                break
            other = other or name or None
        if not cs and hexid in PLANES and flew(leg):
            cs = PLANES[hexid]
        if cs and any(e[3] != "ground" for e in leg):
            out.append((cs, other, [[ts + e[0]] + e[1:] for e in leg]))
    return out


def slim(points):
    """Keeps what the viewer uses: time, position, altitude, speed, track, flags, climb rate, IAS, bank."""
    out = []
    for p in points:
        if p[1] is None:
            continue
        x = p[8] if len(p) > 8 and isinstance(p[8], dict) else {}
        extra = {"flight": x["flight"]} if x.get("flight") else None
        ias = p[12] if len(p) > 12 else x.get("ias")
        roll = p[13] if len(p) > 13 else x.get("roll")
        out.append([round(p[0], 1), round(p[1], 5), round(p[2], 5), p[3], p[4] if p[4] is None else round(p[4]),
                    p[5] if p[5] is None else round(p[5], 1), (p[6] or 0) & 2, p[7], extra, None, None, None,
                    ias, roll if roll is None else round(roll, 1)])
    return out


def load_index():
    try:
        with open(INDEX) as f:
            idx = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        idx = {}
    if isinstance(idx, list):            # first version of the index was a plain list
        idx = {"flights": idx}
    idx.setdefault("days", [])
    idx.setdefault("flights", [])
    idx["flights"] = [f for f in idx["flights"] if f.get("file") != "demo.json"]
    return idx


def save_flight(idx, hexid, d, cs, points, other=None):
    t0, t1 = points[0][0], points[-1][0]
    start = dt.datetime.fromtimestamp(t0, TZ)
    air = [p for p in points if p[3] != "ground"]
    # a flight still airborne at midnight UTC continues in the next day's file: join them
    prev = next((f for f in idx["flights"] if f.get("hex") == hexid and f.get("open")
                 and 0 <= t0 - f["end"] <= GAP_S), None)
    if prev:
        with gzip.open(os.path.join(FLIGHTS, prev["file"]), "rt") as f:
            old = json.load(f)
        points = [[old["timestamp"] + e[0]] + e[1:] for e in old["trace"]] + points
        t0 = points[0][0]
        start = dt.datetime.fromtimestamp(t0, TZ)
        os.remove(os.path.join(FLIGHTS, prev["file"]))
        idx["flights"].remove(prev)
        # one flight, one name: the BOE callsign may only show on one side of midnight
        if other is None or not prev.get("as"):
            cs, other = (prev["cs"] if other else cs), None
        air = [p for p in points if p[3] != "ground"]
    name = "%s_%s_%s.json.gz" % (start.strftime("%Y-%m-%d"), cs, start.strftime("%H%M"))
    trace = slim([[p[0] - t0] + p[1:] for p in points])
    data = {"icao": hexid, "r": d.get("r"), "t": d.get("t"), "desc": d.get("desc"), "timestamp": t0, "trace": trace}
    with gzip.open(os.path.join(FLIGHTS, name), "wt", compresslevel=9) as f:
        json.dump(data, f, separators=(",", ":"))
    end_t = points[-1][0]
    still_up = points[-1][3] != "ground" and dt.datetime.fromtimestamp(end_t, dt.timezone.utc).strftime("%H:%M") >= "23:45"
    entry = {"file": name, "cs": cs, "reg": d.get("r"), "type": d.get("t"), "hex": hexid,
             "aircraft": NAMES.get(d.get("t"), d.get("t")), "start": round(t0), "end": round(end_t),
             "max_alt": max((p[3] for p in air if isinstance(p[3], (int, float))), default=None),
             "date": start.strftime("%Y-%m-%d")}
    if other and other != cs:
        entry["as"] = other              # the callsign it really used
    if still_up:
        entry["open"] = True
    idx["flights"] = [f for f in idx["flights"] if f["file"] != name] + [entry]
    log("  saved %s (%s, %s, %d points, %.0f KB)" % (name, cs, d.get("r"), len(trace),
                                                     os.path.getsize(os.path.join(FLIGHTS, name)) / 1e3))


def process_day(idx, day, fileobj, missed=False):
    found = 0
    # redoing a day: drop what was saved from it before
    lo = dt.datetime.combine(day, dt.time(), dt.timezone.utc).timestamp()
    for f in [f for f in idx["flights"] if not missed and f.get("start") and lo <= f["start"] < lo + 86400]:
        try:
            os.remove(os.path.join(FLIGHTS, f["file"]))
        except FileNotFoundError:
            pass
        idx["flights"].remove(f)
    for hexid, d in traces(fileobj):
        for cs, other, pts in boe_flights(d, hexid):
            if missed and any(f.get("hex") == hexid and f["start"] < pts[-1][0] and f["end"] > pts[0][0] for f in idx["flights"]):
                continue                 # saved already
            save_flight(idx, hexid, d, cs, pts, other)
            found += 1
    log("%s: %d BOE flight(s)" % (day, found))
    if day.isoformat() not in idx["days"]:
        idx["days"].append(day.isoformat())


def write_index(idx):
    idx["days"] = sorted(set(idx["days"]))[-60:]
    idx["flights"].sort(key=lambda f: f["start"], reverse=True)
    if not idx["flights"] and os.path.exists(os.path.join(FLIGHTS, "demo.json")):
        idx["flights"] = [{"file": "demo.json", "label": "Demo flight (made up)"}]
    elif idx["flights"] and os.path.exists(os.path.join(FLIGHTS, "demo.json")):
        os.remove(os.path.join(FLIGHTS, "demo.json"))
    with open(INDEX, "w") as f:
        json.dump(idx, f, indent=1)


def main(argv):
    os.makedirs(FLIGHTS, exist_ok=True)
    idx = load_index()
    if "--tar" in argv:
        day = dt.date.fromisoformat(argv[argv.index("--date") + 1])
        with open(argv[argv.index("--tar") + 1], "rb") as f:
            process_day(idx, day, f, "--missed" in argv)
        write_index(idx)
        return 0
    asked = [dt.date.fromisoformat(a) for a in argv if re.match(r"^\d{4}-\d{2}-\d{2}$", a)]
    today = dt.datetime.now(dt.timezone.utc).date()
    days = asked or [today - dt.timedelta(days=k) for k in range(LOOKBACK_DAYS, 0, -1)
                     if (today - dt.timedelta(days=k)).isoformat() not in idx["days"]]
    for day in sorted(days):
        urls = release_assets(day)
        if not urls:
            log("%s: not published yet" % day)
            continue
        started = time.time()
        process_day(idx, day, io.BufferedReader(Chain(urls), buffer_size=1 << 20), "--missed" in argv)
        log("  took %.0f s" % (time.time() - started))
        write_index(idx)          # save progress after each day
    write_index(idx)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
