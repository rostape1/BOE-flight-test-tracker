"""Adds the real weather of the day (cloud layers, visibility, rain or snow, contrail conditions) to saved flights.

Sources, all free and without keys:
- Observed near airports: METAR reports from the Iowa Environmental Mesonet archive (mesonet.agron.iastate.edu).
  Cloud bases there are feet above the field; they are turned into heights above sea level here.
- Everywhere else, and for cloud tops and high cloud: hourly NOAA HRRR model soundings (cloud fraction, temperature,
  humidity by height) from the same archive. These are ESTIMATES.
- Where the cloud and the gaps were: GOES-West / GOES-East GeoColor pictures from NASA GIBS (daylight only), cut to a
  small window around the plane and saved as one little picture per flight, flights/wx/<flight>.webp (needs pillow;
  skipped without it).

For each flight in flights/ without a "wx" list (all of them with --force; or only the files named), this stores
    "wx":     [[t, visibility_km, precip, contrail, obs, [[base_m, top_m, cover_pct], ...]], ...]
    "wx_obs": [[station, t, "clouds as reported", distance_km], ...]
    "wx_wind": [east, north, east, north] mean wind in m/s near 1500 m and near 9000 m, for the drift of the clouds
    "wx_sat": [[t, west, south, east, north, satellite_lon], ...]   one frame of the .webp each, in reading order, 8 across
where t is seconds after the file's "timestamp"; visibility 0 = 10 miles or more, or not observed;
precip 1..3 = light..heavy rain, -1..-3 = snow; contrail 0 none, 1 short, 2 lasting; obs = row of wx_obs, or -1 when
the layers are only from the model. Heights match how the replay draws the plane: true height below 10,000 ft, fading to
pressure altitude (what the trackers report) at 18,000 ft.

Usage: python3 scripts/add_weather.py [--force] [file ...]
"""
import calendar, csv, glob, gzip, io, json, math, os, re, sys, time, urllib.error, urllib.parse, urllib.request
try:
    from PIL import Image
except ImportError:
    Image = None

IEM = "https://mesonet.agron.iastate.edu"
GIBS = "https://gibs.earthdata.nasa.gov/wmts/epsg3857/best"
FLIGHTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "flights")
FT = 0.3048
PREFER = {"BFI": 12, "PAE": 10, "MWH": 10, "SEA": 4}     # km of head start for the airports these flights use
COVER = {"FEW": 20, "SCT": 45, "BKN": 75, "OVC": 100, "VV": 100}
THICK = {20: 250, 45: 350, 75: 450, 100: 600}            # m, when the model shows no matching cloud to take a top from
OBS_KM = 40                                              # a METAR speaks for the sky this far around it
# lower-48 states as west, south, east, north, only to know which station lists to ask for
STATES = {"WA": (-125, 45.5, -116.9, 49.1), "OR": (-124.7, 41.9, -116.4, 46.3), "CA": (-124.5, 32.5, -114.1, 42.1), "ID": (-117.3, 41.9, -111, 49.1),
    "NV": (-120.1, 35, -114, 42.1), "MT": (-116.1, 44.3, -104, 49.1), "WY": (-111.1, 40.9, -104, 45.1), "UT": (-114.1, 36.9, -109, 42.1),
    "AZ": (-114.9, 31.3, -109, 37.1), "CO": (-109.1, 36.9, -102, 41.1), "NM": (-109.1, 31.3, -103, 37.1), "TX": (-106.7, 25.8, -93.5, 36.6),
    "OK": (-103.1, 33.6, -94.4, 37.1), "KS": (-102.1, 36.9, -94.5, 40.1), "NE": (-104.1, 39.9, -95.3, 43.1), "SD": (-104.1, 42.4, -96.4, 46),
    "ND": (-104.1, 45.9, -96.5, 49.1), "MN": (-97.3, 43.4, -89.4, 49.4), "IA": (-96.7, 40.3, -90.1, 43.6), "MO": (-95.8, 35.9, -89, 40.7),
    "AR": (-94.7, 32.9, -89.6, 36.6), "LA": (-94.1, 28.9, -88.7, 33.1), "MS": (-91.7, 30.1, -88, 35.1), "AL": (-88.5, 30.1, -84.8, 35.1),
    "GA": (-85.7, 30.3, -80.8, 35.1), "FL": (-87.7, 24.4, -80, 31.1), "SC": (-83.4, 32, -78.5, 35.3), "NC": (-84.4, 33.8, -75.4, 36.6),
    "TN": (-90.4, 34.9, -81.6, 36.7), "KY": (-89.6, 36.4, -81.9, 39.2), "VA": (-83.7, 36.5, -75.2, 39.5), "WI": (-93, 42.4, -86.7, 47.1),
    "IL": (-91.6, 36.9, -87, 42.6), "IN": (-88.1, 37.7, -84.7, 41.8), "OH": (-84.9, 38.4, -80.5, 42), "MI": (-90.5, 41.6, -82.3, 48.3)}


class Limited(Exception):
    pass


last = {}
def get(url, gap=1.0):
    """Bytes of a page, None if there is nothing there. At most one request per `gap` seconds to each service."""
    host = urllib.parse.urlsplit(url).netloc
    for attempt in range(3):
        time.sleep(max(0, last.get(host, 0) + gap - time.time()))
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "flight-replay-weather/1.0"}), timeout=60) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code in (400, 404, 422): return None
            if e.code in (403, 429) and attempt == 2: raise Limited(f"{host} says {e.code}")
            time.sleep(20 * (attempt + 1))
        except OSError as e:
            print("  request failed:", e); time.sleep(5 * (attempt + 1))
        finally:
            last[host] = time.time()
    return None


def dist_km(a, b, c, d):
    return math.hypot(a - c, (b - d) * math.cos(math.radians((a + c) / 2))) * 111.2


def pressure_hpa(ft):
    return 1013.25 * (1 - 6.8756e-6 * ft) ** 5.2559 if ft <= 36089 else 226.32 * math.exp(-(ft - 36089) / 20806)


def pressure_alt_ft(p):
    return (1 - (p / 1013.25) ** (1 / 5.2559)) / 6.8756e-6 if p >= 226.32 else 36089 + 20806 * math.log(226.32 / p)


# ---- model soundings -----------------------------------------------------------------------------
soundings = {}
def sounding(lat, lon, t):
    """Nearest HRRR sounding: dict with lat, lon, elev and levels [height m, pressure, T, dewpoint, cloud %, wind e, n]."""
    la, lo, hour = round(lat / .75) * .75, round(lon), round(t / 3600) * 3600
    key = (la, lo, hour)
    if key not in soundings:
        soundings[key] = None
        for h in (hour, hour - 3600):                                  # a missing hour: try the one before
            b = get(IEM + "/api/1/nws/bufkit.json?" + urllib.parse.urlencode(
                {"lat": la, "lon": lo, "model": "HRRR", "time": time.strftime("%Y-%m-%dT%H:%M", time.gmtime(h))}))
            d = json.loads(b) if b else {}
            if d.get("profiles") and dist_km(lat, lon, d["lat"], d["lon"]) < 300:
                lv = []
                for l in d["profiles"][0]["levels"]:
                    if None in (l["HGHT"], l["PRES"], l["TMPC"]): continue
                    s, a = (l["SKNT"] or 0) * .5144, math.radians(l["DRCT"] or 0)
                    lv.append((l["HGHT"], l["PRES"], l["TMPC"], l["DWPC"], l["CFRL"] or 0, -s * math.sin(a), -s * math.cos(a)))
                if len(lv) > 10:
                    soundings[key] = {"lat": d["lat"], "lon": d["lon"], "lv": lv}
                    break
    return soundings[key]


def at(lv, col, x, val):
    """Value of column val where column col equals x (columns 0 height and 1 pressure are monotonic)."""
    up = lv[-1][col] > lv[0][col]
    for a, b in zip(lv, lv[1:]):
        if (a[col] <= x <= b[col]) if up else (b[col] <= x <= a[col]):
            if a[val] is None or b[val] is None: return a[val] if b[val] is None else b[val]
            f = (x - a[col]) / (b[col] - a[col] or 1)
            return a[val] + (b[val] - a[val]) * f
    return lv[0][val] if (x < lv[0][col]) == up else lv[-1][val]


def drawn(lv, z):
    """True height above sea level -> the height at which the replay draws a plane that is there."""
    pa = pressure_alt_ft(at(lv, 0, z, 1)) if z > lv[0][0] else pressure_alt_ft(lv[0][1]) + (z - lv[0][0]) / FT
    f = max(0, min(1, (18000 - pa) / 8000))
    return pa * FT + (z - pa * FT) * f


def model_layers(lv):
    """[[base, top, cover], ...] true metres: runs of levels with at least 15 % cloud."""
    out, cur = [], None
    for i, l in enumerate(lv):
        if l[4] >= 15:
            lo = (l[0] + lv[i - 1][0]) / 2 if i else l[0]
            hi = (l[0] + lv[min(i + 1, len(lv) - 1)][0]) / 2
            if cur: cur[1] = hi; cur[2] = max(cur[2], l[4])
            else: cur = [lo, hi, l[4]]; out.append(cur)
        else: cur = None
    return out


def contrail(lv, ft):
    """Schmidt-Appleman estimate at the plane: 0 none, 1 short, 2 lasting (air close to ice saturation)."""
    p = pressure_hpa(ft); T, Td = at(lv, 1, p, 2), at(lv, 1, p, 3)
    if T > -30: return 0
    liq = lambda c: 6.1094 * math.exp(17.625 * c / (243.04 + c))
    ice = lambda c: 6.1115 * math.exp(22.452 * c / (272.55 + c))
    rh = min(1, liq(Td) / liq(T)) if Td is not None else .03               # the file leaves very dry air empty
    G = 1004 * p * 1.25 / (.622 * 43.2e6 * (1 - .36))                       # hPa per degree, kerosene, 36 % efficient engine
    if G * 100 <= .053: return 0
    g = math.log(G * 100 - .053); TL = -46.46 + 9.43 * g + .72 * g * g
    Tc = TL                                                                 # threshold: TL at 100 % humidity, colder when dry
    for _ in range(30): Tc = TL - (liq(TL) - rh * liq(Tc)) / G
    if T > Tc: return 0
    return 2 if rh * liq(T) / ice(T) >= .95 else 1


# ---- observations --------------------------------------------------------------------------------
nets = {}
def stations(points):
    out = {}
    for st, (w, s, e, n) in STATES.items():
        if not any(w - .4 < lo < e + .4 and s - .3 < la < n + .3 for la, lo in points): continue
        if st not in nets:
            b = get(f"{IEM}/geojson/network.py?network={st}_ASOS")
            nets[st] = [(f["id"], f["geometry"]["coordinates"][1], f["geometry"]["coordinates"][0], f["properties"]["elevation"] or 0)
                        for f in json.loads(b)["features"] if f["properties"].get("online")] if b else []
        for sid, la, lo, el in nets[st]: out[sid] = (la, lo, el)
    return out


def metars(ids, t0, t1):
    """{station: [(time, visibility miles, weather, [(cover %, base ft)], text), ...]}"""
    out = {}
    ids = sorted(ids)
    for i in range(0, len(ids), 40):
        q = [("station", s) for s in ids[i:i + 40]] + [("data", v) for v in ("vsby", "wxcodes", "metar")]
        f = lambda t: time.strftime("%Y-%m-%dT%H:%MZ", time.gmtime(t))
        q += [("sts", f(t0 - 4500)), ("ets", f(t1 + 4500)), ("tz", "UTC"), ("format", "onlycomma"), ("missing", "empty"),
              ("direct", "no"), ("report_type", "3"), ("report_type", "4")]
        b = get(IEM + "/cgi-bin/request/asos.py?" + urllib.parse.urlencode(q), 3)
        for r in csv.DictReader(io.StringIO((b or b"").decode())):
            m = (r["metar"] or "").split(" RMK")[0]
            sky = re.findall(r"\b(FEW|SCT|BKN|OVC|VV)(\d{3})", m)
            clear = re.search(r"\b(CLR|SKC|NSC|NCD|CAVOK)\b", m)
            if not sky and not clear: continue                               # ceilometer out: says nothing about cloud
            text = " ".join(a + b for a, b in sky) or "clear below 12,000 ft"
            ts = time.strptime(r["valid"] + " UTC", "%Y-%m-%d %H:%M %Z")
            out.setdefault(r["station"], []).append((calendar.timegm(ts), float(r["vsby"]) if r["vsby"] else None,
                                                     r["wxcodes"] or "", [(COVER[a], int(b) * 100) for a, b in sky], text))
    for v in out.values(): v.sort(key=lambda m: m[0])
    return out


def merge(ob, elev, model):
    """Observed layers (feet above the field) with tops from the model, and the model's cloud where the report cannot see."""
    sky = sorted(((elev + ft * FT, c) for c, ft in ob[3]), key=lambda x: x[0])
    if any(a == 100 and "VV" in ob[4] for _, a in sky): sky = [(elev, 100)]   # sky obscured: cloud or fog down to the ground
    out = []
    for i, (base, c) in enumerate(sky):
        hit = [m for m in model if m[1] > base + 80 and m[0] < base + 900]
        top = max(m[1] for m in hit[:1]) if hit else base + THICK[c]
        top = min(max(top, base + THICK[c] * .6), base + {20: 700, 45: 1000, 75: 2000}.get(c, 9e9))   # separate clouds are no towers
        if base - elev > 5400: top = min(top, base + 900)
        if i + 1 < len(sky): top = min(top, max(base + 120, sky[i + 1][0] - 80))
        out.append([base, top, c])
    seen = elev + 12000 * FT                                                 # automatic stations look no higher
    if out and out[-1][2] >= 75: over = lambda m: m[0] > out[-1][1] + 150
    else: over = lambda m: m[0] > max(seen, out[-1][1] if out else 0)
    return out + [m for m in model if over(m)]


# ---- satellite pictures ----------------------------------------------------------------------------
tiles = {}
def tile(sat, t, x, y):
    k = (sat, t, x, y)
    if k not in tiles:
        if len(tiles) > 60: tiles.clear()
        b = get(f"{GIBS}/{sat}_ABI_GeoColor/default/{time.strftime('%Y-%m-%dT%H:%M:00Z', time.gmtime(t))}/GoogleMapsCompatible_Level7/6/{y}/{x}.png", .4)
        try: tiles[k] = Image.open(io.BytesIO(b)).convert("RGBA") if b else None
        except OSError: tiles[k] = None
    return tiles[k]


SIZE, HALF = 128, 185.0        # frame: pixels and half width in km
def sat_frame(lat, lon, t):
    """Cloudiness (0..255) around a place: how white the daylight picture is. Snow looks like cloud here."""
    sat, slon = ("GOES-West", -137.0) if lon < -105 else ("GOES-East", -75.2)
    n = 64
    X = lambda lo: (lo + 180) / 360 * n
    Y = lambda la: (1 - math.asinh(math.tan(math.radians(la))) / math.pi) / 2 * n
    dla, dlo = HALF / 111.2, HALF / 111.2 / math.cos(math.radians(lat))
    w, e, s, nn = lon - dlo, lon + dlo, lat - dla, lat + dla
    x0, x1, y0, y1 = X(w), X(e), Y(nn), Y(s)
    for tt in (t, t - 600, t + 600):                                         # some 10-minute pictures are missing
        parts = {(x, y): tile(sat, tt, x, y) for x in range(int(x0), int(x1) + 1) for y in range(int(y0), int(y1) + 1)}
        if all(parts.values()): break
    else: return None
    W = Image.new("RGBA", ((int(x1) - int(x0) + 1) * 256, (int(y1) - int(y0) + 1) * 256))
    for (x, y), im in parts.items(): W.paste(im, ((x - int(x0)) * 256, (y - int(y0)) * 256))
    # (the window is 3 degrees tall: Mercator rows are close enough to evenly spaced latitude)
    im = W.crop([round(v) for v in ((x0 - int(x0)) * 256, (y0 - int(y0)) * 256, (x1 - int(x0)) * 256, (y1 - int(y0)) * 256)])
    if im.getextrema()[3][0] < 255: return None                               # a gap in the picture
    im = im.resize((SIZE, SIZE), Image.LANCZOS)
    g = Image.new("L", im.size)
    px = im.tobytes()
    g.putdata([max(0, min(255, int((min(px[i:i + 3]) - 95) * 255 / 95))) for i in range(0, len(px), 4)])
    return g, [round(w, 3), round(s, 3), round(e, 3), round(nn, 3), slon]


def sun_el(ts, lat, lon):
    n = ts / 86400 + 2440587.5 - 2451545; r = math.pi / 180
    g = (357.528 + .9856003 * n) * r; lam = (280.46 + .9856474 * n + 1.915 * math.sin(g) + .02 * math.sin(2 * g)) * r
    ep = 23.439 * r; dec = math.asin(math.sin(ep) * math.sin(lam)); ra = math.atan2(math.cos(ep) * math.sin(lam), math.cos(lam))
    H = ((18.697374558 + 24.06570982441908 * n) % 24 * 15 + lon) * r - ra
    return math.asin(math.sin(lat * r) * math.sin(dec) + math.cos(lat * r) * math.cos(dec) * math.cos(H)) / r


# ---- one flight ------------------------------------------------------------------------------------
def process(path, force):
    with gzip.open(path, "rt") as f:
        d = json.load(f)
    if "wx" in d and not force: return False
    T0 = d["timestamp"]
    tr = [e for e in d["trace"] if e[1] is not None and e[2] is not None and e[3] is not None]
    # sample every 5 minutes, every 2 minutes below 12,000 ft
    S, lt = [], -1e9
    for e in tr:
        if e[0] - lt >= (120 if e[3] == "ground" or e[3] < 12000 else 300): S.append(e); lt = e[0]
    if not S: return False
    if tr[-1][0] - lt > 30: S.append(tr[-1])
    pts = [(e[1], e[2]) for e in S]
    ST = stations(pts)
    near = {}
    for sid, (la, lo, el) in ST.items():
        if any(dist_km(a, b, la, lo) < OBS_KM for a, b in pts): near[sid] = (la, lo, el)
    M = metars(near, T0 + S[0][0], T0 + S[-1][0]) if near else {}
    wx, obs, obi, winds = [], [], {}, []
    for e in S:
        t, la, lo = T0 + e[0], e[1], e[2]
        ft = 0 if e[3] == "ground" else e[3]
        sd = sounding(la, lo, t)
        if not sd: continue
        lv = sd["lv"]; winds.append([at(lv, 0, 1500, 5), at(lv, 0, 1500, 6), at(lv, 0, 9000, 5), at(lv, 0, 9000, 6)])
        layers = model_layers(lv); vis = pr = 0; oi = -1; best = None
        for sid, (a, b, el) in near.items():
            dk = dist_km(la, lo, a, b)
            if dk > (OBS_KM if ft < 12000 else OBS_KM * .6) or sid not in M: continue
            m = min(M[sid], key=lambda m: abs(m[0] - t))
            if abs(m[0] - t) > 2700: continue
            score = dk - PREFER.get(sid, 0)
            if best is None or score < best[0]: best = (score, dk, sid, m, el)
        if best:
            _, dk, sid, m, el = best
            layers = merge(m, el, layers)
            if m[1] is not None and m[1] < 9.5: vis = round(max(.1, m[1] * 1.609), 1)
            for w in m[2].split():
                k = -1 if "SN" in w else 1 if re.search("RA|DZ", w) else 0
                if k and not w.startswith("VC"): pr = k * (1 if w[0] == "-" else 3 if w[0] == "+" else 2); break
            key = (sid, m[0])
            if key not in obi: obi[key] = len(obs); obs.append([sid, round(m[0] - T0), m[4], round(dk)])
            oi = obi[key]
        L = [[round(drawn(lv, a)), round(drawn(lv, b)), round(c)] for a, b, c in layers]
        wx.append([round(e[0]), vis, pr, contrail(lv, ft) if ft > 20000 else 0, oi, L])
    if not wx:
        print("  no weather for", os.path.basename(path)); return False
    # a sample that says the same as both its neighbours is not needed
    wx = [r for i, r in enumerate(wx) if i in (0, len(wx) - 1) or not (r[1:] == wx[i - 1][1:] == wx[i + 1][1:])]
    d["wx"], d["wx_obs"] = wx, obs
    d["wx_wind"] = [round(sum(w[k] for w in winds) / len(winds), 1) for k in range(4)]
    d["wx_source"] = "METAR reports and NOAA HRRR soundings from the Iowa Environmental Mesonet; GOES GeoColor from NASA GIBS"
    d.pop("wx_sat", None)
    name = os.path.basename(path).replace(".json.gz", ".webp")
    frames = []
    if Image:
        try:
            lt, lp = -1e9, None
            for e in tr:
                # a new picture every 20 minutes or 100 km
                if lp and e[0] - lt < 1200 and dist_km(e[1], e[2], *lp) < 100: continue
                lt, lp = e[0], (e[1], e[2]); t = round((T0 + e[0]) / 600) * 600
                if sun_el(t, e[1], e[2]) < 5: continue
                fr = sat_frame(e[1], e[2], t)
                if fr: frames.append((fr[0], [round(e[0])] + fr[1]))
        except Limited as x: print("  satellite:", x)
    if frames:
        sheet = Image.new("L", (SIZE * 8, SIZE * ((len(frames) + 7) // 8)))
        for i, (g, _) in enumerate(frames): sheet.paste(g, (i % 8 * SIZE, i // 8 * SIZE))
        os.makedirs(os.path.join(FLIGHTS, "wx"), exist_ok=True)
        sheet.save(os.path.join(FLIGHTS, "wx", name), quality=45, method=6)
        d["wx_sat"] = [m for _, m in frames]
    with open(path, "wb") as raw, gzip.GzipFile(fileobj=raw, mode="wb", mtime=0) as f:
        f.write(json.dumps(d, separators=(",", ":")).encode())
    print(" ", os.path.basename(path), len(wx), "samples,", len(obs), "METARs,", len(frames), "satellite frames")
    return True


def main(argv):
    force = "--force" in argv
    named = [a for a in argv if not a.startswith("-")]
    n = 0
    for path in named or sorted(glob.glob(os.path.join(FLIGHTS, "*.json.gz")), reverse=True):       # newest first
        try:
            n += process(path, force)
        except Limited as e:                         # told to slow down: stop, the next run carries on
            print("  stopping:", e); break
        except Exception as e:                       # one bad flight must not stop the rest
            print("  skipped", os.path.basename(path), repr(e))
    print("weather added to", n, "flights")


if __name__ == "__main__":
    main(sys.argv[1:])
