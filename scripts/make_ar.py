#!/usr/bin/env python3
"""Make an AR "flight diorama" (USDZ, opens in iPhone/iPad/Vision Pro AR Quick Look) from a flight file.

A flat map base (about 80 cm across) with the track as a see-through curtain, and the 777-9 flying the
whole flight in about a minute. Altitude is exaggerated so climbs and descents are visible.

  python3 scripts/make_ar.py flights/2026-12-11_BOE003_1011.json.gz plane.json
(plane.json: the 777-9 model's meshes, exported from replay3d.html; see scripts/export_plane.mjs)
Needs: pip install usd-core pillow
"""
import gzip, io, json, math, os, shutil, sys, tempfile, urllib.request
from PIL import Image, ImageDraw, ImageFont
from pxr import Gf, Sdf, Usd, UsdGeom, UsdShade, UsdUtils, Vt

BASE_M = 0.8          # size of the longer side of the map base, metres
TOP_M = 0.12          # height of the highest point of the flight above the base, metres
PLANE_M = 0.045       # length of the model plane, metres
HOLD_S = 1.0          # pause at the start of each highlight, seconds
SECONDS = 120         # length of the animation
HIGHLIGHT_SHARE = 0.75  # share of it spent on takeoff, landing and the best turns (slow motion)
FPS = 30
TILE_PX = 4096        # max map texture size (longer side)
DEG = math.pi / 180


def dt_local(ts):
    import datetime as _dt
    from zoneinfo import ZoneInfo
    return _dt.datetime.fromtimestamp(ts, ZoneInfo("America/Los_Angeles")).strftime("%-I:%M %p")


def merc(lat, lon):
    x = (lon + 180) / 360
    y = (1 - math.log(math.tan(lat * DEG) + 1 / math.cos(lat * DEG)) / math.pi) / 2
    return x, y


def load(path):
    with gzip.open(path, "rt") as f:
        d = json.load(f)
    pts = []
    for e in d["trace"]:
        if e[1] is None:
            continue
        gnd = e[3] == "ground"
        alt = 0 if gnd else (e[3] if isinstance(e[3], (int, float)) else (pts[-1]["alt"] if pts else 0))
        pts.append({"t": d["timestamp"] + e[0], "lat": e[1], "lon": e[2], "alt": alt, "gnd": gnd,
                    "gs": e[4] or 0, "trk": e[5] if e[5] is not None else (pts[-1]["trk"] if pts else 0), "vr": e[7] or 0})
    return d, pts


def map_texture(x0, y0, x1, y1, out_path):
    """Stitches OpenStreetMap tiles covering the mercator box into one image."""
    span = max(x1 - x0, y1 - y0)
    z = max(1, min(12, int(math.floor(math.log2(TILE_PX / (span * 256))))))
    n = 2 ** z
    tx0, ty0, tx1, ty1 = int(x0 * n), int(y0 * n), int(x1 * n), int(y1 * n)
    img = Image.new("RGB", ((tx1 - tx0 + 1) * 256, (ty1 - ty0 + 1) * 256), "white")
    for tx in range(tx0, tx1 + 1):
        for ty in range(ty0, ty1 + 1):
            req = urllib.request.Request("https://tile.openstreetmap.org/%d/%d/%d.png" % (z, tx, ty),
                                         headers={"User-Agent": "flight-diorama-maker/1.0"})
            with urllib.request.urlopen(req, timeout=30) as r:
                img.paste(Image.open(io.BytesIO(r.read())).convert("RGB"), ((tx - tx0) * 256, (ty - ty0) * 256))
    px = lambda x, y: ((x * n - tx0) * 256, (y * n - ty0) * 256)
    a, b = px(x0, y0), px(x1, y1)
    img = img.crop((int(a[0]), int(a[1]), int(b[0]), int(b[1])))
    # soften the map a little, as on the web page
    img = Image.blend(img, Image.new("RGB", img.size, (238, 242, 247)), 0.25)
    return img, z


G_BANDS = [(0.0, 1.08, (0.16, 0.65, 0.30)), (1.08, 1.15, (0.55, 0.75, 0.15)), (1.15, 1.25, (0.95, 0.78, 0.10)),
           (1.25, 1.4, (0.95, 0.45, 0.08)), (1.4, 99, (0.85, 0.10, 0.10))]


def turn_rates(pts, W=8):
    """Turn rate (rad/s, + = right) at each point, or None, from the direction the plane actually moved
    between positions. The broadcast heading is not used: around coverage gaps it goes stale and then
    jumps 50-70 degrees in a second, which reads as an impossible snap turn. Same method as replay3d.html."""
    legs = []
    for a, b in zip(pts, pts[1:]):
        dt = b["t"] - a["t"]
        if a["gnd"] or b["gnd"] or dt < 0.5 or dt > 120: continue
        dx, dy = (b["lon"] - a["lon"]) * math.cos(a["lat"] * DEG), b["lat"] - a["lat"]
        if math.hypot(dx, dy) < 2e-4: continue
        legs.append(((a["t"] + b["t"]) / 2, math.degrees(math.atan2(dx, dy))))
    out, lo, hi = [], 0, 0
    for p in pts:
        if p["gnd"] or not legs:
            out.append(None); continue
        while lo < len(legs) - 1 and legs[lo][0] < p["t"] - W: lo += 1
        while hi < len(legs) - 1 and legs[hi + 1][0] <= p["t"] + W: hi += 1
        span = legs[hi][0] - legs[lo][0]
        if hi - lo < 1 or span < 6:
            out.append(None); continue
        dh = sum(((legs[k + 1][1] - legs[k][1] + 540) % 360) - 180 for k in range(lo, hi))
        out.append(dh * DEG / span)
    return out


def g_load(pts):
    """Estimated load factor (not a measurement): the turning part from turn rate and speed, plus the
    pull-up part from how fast the climb angle changes, over about 16 s.
    n = sqrt((cos(gamma) + V*dgamma/dt / g)^2 + (V*dpsi/dt*cos(gamma) / g)^2)"""
    out, ws = [], turn_rates(pts)
    gam = lambda q: math.atan((q["vr"] * 0.3048 / 60) / max(30, q["gs"] * 0.5144))
    for i, p in enumerate(pts):
        a, b = i, i
        while a > 0 and p["t"] - pts[a]["t"] < 8 and not pts[a - 1]["gnd"]: a -= 1
        while b < len(pts) - 1 and pts[b]["t"] - p["t"] < 8 and not pts[b + 1]["gnd"]: b += 1
        dt = pts[b]["t"] - pts[a]["t"]
        if p["gnd"] or ws[i] is None or dt <= 0:
            out.append(1.0); continue
        v = max(30, p["gs"] * 0.5144)
        gdot = (gam(pts[b]) - gam(pts[a])) / dt
        out.append(min(3.0, math.hypot(math.cos(gam(p)) + v * gdot / 9.81, v * ws[i] * math.cos(gam(p)) / 9.81)))
    return out


def bank_est(pts):
    """Estimated bank in degrees (+ = right) from the turn rate: tan(bank) = V*turn rate/g."""
    return [0.0 if w is None else max(-85, min(85, math.degrees(math.atan(max(30, p["gs"] * 0.5144) * w / 9.81))))
            for p, w in zip(pts, turn_rates(pts))]


def highlight_clock(pts):
    """Maps animation seconds to flight time: slow motion through takeoff, landing and the three most
    interesting stretches (sharpest turns, low passes), fast-forward through the rest. Never skips."""
    t0, t1 = pts[0]["t"], pts[-1]["t"]
    air = [p for p in pts if not p["gnd"]]
    wins = []
    if air:
        wins.append((air[0]["t"] - 60, air[0]["t"] + 360, "Takeoff"))
        wins.append((air[-1]["t"] - 360, air[-1]["t"] + 60, "Landing"))
    # the steepest estimated bank and the highest estimated G each get a slow-motion window
    bk, gl = bank_est(pts), g_load(pts)
    ib = max(range(len(pts)), key=lambda i: abs(bk[i]))
    ig = max(range(len(pts)), key=lambda i: gl[i])
    if abs(bk[ib]) >= 30:
        wins.append((pts[ib]["t"] - 60, pts[ib]["t"] + 120, "Steepest bank %d° %s" % (round(abs(bk[ib])), "L" if bk[ib] < 0 else "R")))
    if gl[ig] >= 1.2:
        w = (pts[ig]["t"] - 60, pts[ig]["t"] + 120, "Top G %.1f" % gl[ig])
        for n, (a, b, k) in enumerate(wins):
            if k.startswith("Steepest") and not (w[1] < a or w[0] > b):
                wins[n] = (min(a, w[0]), max(b, w[1]), k + ", top G %.1f" % gl[ig]); break
        else:
            wins.append(w)
    # then: how fast the heading changes over 2 minutes, plus being low away from the airports
    score = []
    for i, p in enumerate(pts):
        j = i
        while j < len(pts) - 1 and pts[j]["t"] - p["t"] < 120:
            j += 1
        turn = abs(((pts[j]["trk"] - p["trk"] + 540) % 360) - 180) if j > i else 0
        low = 60 if (not p["gnd"] and p["alt"] < 3000) else 0
        score.append((turn + low, p["t"], "Low pass" if low and turn < 60 else "Turn"))
    for sc, t, kind in sorted(score, reverse=True):
        if len(wins) >= 5 or sc < 30:
            break
        w = (t - 60, t + 180, kind)
        if all(w[1] < a or w[0] > b for a, b, _ in wins):
            wins.append(w)
    wins = sorted((max(t0, a), min(t1, b), k) for a, b, k in wins)
    merged = []
    for a, b, k in wins:
        if merged and a <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], b), merged[-1][2])
        else:
            merged.append((a, b, k))
    inside = sum(b - a for a, b, _ in merged)
    outside = (t1 - t0) - inside
    play = SECONDS - HOLD_S * len(merged)
    share = HIGHLIGHT_SHARE if outside > 0 else 1.0
    slow = inside / (play * share) if inside else 1        # flight seconds per animation second
    fast = outside / (play * (1 - share)) if outside else 1
    print("highlights: %s" % ", ".join("%s %d min" % (k, round((b - a) / 60)) for a, b, k in merged))
    # piecewise-linear clock, with a short pause as each highlight starts
    knots, ft, at = [(0.0, t0)], t0, 0.0
    for a, b, _ in merged + [(t1, t1, None)]:
        if a > ft:
            at += (a - ft) / fast; knots.append((at, a))
        if b > a:
            at += HOLD_S; knots.append((at, a))
            at += (b - a) / slow; knots.append((at, b))
        ft = max(ft, b)
    def clock(sec):
        sec = sec * knots[-1][0] / SECONDS
        for (a0, f0), (a1, f1) in zip(knots, knots[1:]):
            if sec <= a1:
                return f0 + (f1 - f0) * ((sec - a0) / (a1 - a0) if a1 > a0 else 0)
        return knots[-1][1]
    clock.highlights = merged
    return clock


def mesh(stage, path, points, normals, indices, mat, uvs=None):
    m = UsdGeom.Mesh.Define(stage, path)
    m.CreatePointsAttr(Vt.Vec3fArray([Gf.Vec3f(*p) for p in points]))
    m.CreateFaceVertexCountsAttr(Vt.IntArray([3] * (len(indices) // 3)))
    m.CreateFaceVertexIndicesAttr(Vt.IntArray(indices))
    if normals:
        m.CreateNormalsAttr(Vt.Vec3fArray([Gf.Vec3f(*v) for v in normals]))
        m.SetNormalsInterpolation(UsdGeom.Tokens.vertex)
    m.CreateDoubleSidedAttr(True)
    if uvs:
        pv = UsdGeom.PrimvarsAPI(m).CreatePrimvar("st", Sdf.ValueTypeNames.TexCoord2fArray, UsdGeom.Tokens.vertex)
        pv.Set(Vt.Vec2fArray([Gf.Vec2f(*u) for u in uvs]))
    UsdShade.MaterialBindingAPI.Apply(m.GetPrim()).Bind(mat)
    return m


def material(stage, path, color=None, opacity=1.0, texture=None, rough=0.6):
    mat = UsdShade.Material.Define(stage, path)
    sh = UsdShade.Shader.Define(stage, path + "/PBR")
    sh.CreateIdAttr("UsdPreviewSurface")
    sh.CreateInput("roughness", Sdf.ValueTypeNames.Float).Set(rough)
    sh.CreateInput("metallic", Sdf.ValueTypeNames.Float).Set(0.0)
    if opacity < 1:
        sh.CreateInput("opacity", Sdf.ValueTypeNames.Float).Set(opacity)
    if texture:
        st = UsdShade.Shader.Define(stage, path + "/st")
        st.CreateIdAttr("UsdPrimvarReader_float2")
        st.CreateInput("varname", Sdf.ValueTypeNames.String).Set("st")
        st.CreateOutput("result", Sdf.ValueTypeNames.Float2)
        tx = UsdShade.Shader.Define(stage, path + "/tex")
        tx.CreateIdAttr("UsdUVTexture")
        tx.CreateInput("file", Sdf.ValueTypeNames.Asset).Set(texture)
        tx.CreateInput("st", Sdf.ValueTypeNames.Float2).ConnectToSource(st.ConnectableAPI(), "result")
        tx.CreateOutput("rgb", Sdf.ValueTypeNames.Float3)
        sh.CreateInput("diffuseColor", Sdf.ValueTypeNames.Color3f).ConnectToSource(tx.ConnectableAPI(), "rgb")
    else:
        sh.CreateInput("diffuseColor", Sdf.ValueTypeNames.Color3f).Set(Gf.Vec3f(*color))
    sh.CreateOutput("surface", Sdf.ValueTypeNames.Token)
    mat.CreateSurfaceOutput().ConnectToSource(sh.ConnectableAPI(), "surface")
    return mat


def main(flight, plane_json, out):
    d, pts = load(flight)
    xs, ys = zip(*[merc(p["lat"], p["lon"]) for p in pts])
    pad = 0.08 * max(max(xs) - min(xs), max(ys) - min(ys))
    x0, x1, y0, y1 = min(xs) - pad, max(xs) + pad, min(ys) - pad, max(ys) + pad
    work = tempfile.mkdtemp(prefix="diorama-")          # map.jpg and diorama.usdc live here until packaged
    img, zoom = map_texture(x0, y0, x1, y1, None)
    scale = BASE_M / max(x1 - x0, y1 - y0)                 # metres of diorama per mercator unit
    W, H = (x1 - x0) * scale, (y1 - y0) * scale
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    P = lambda x, y: ((x - cx) * scale, (y - cy) * scale)  # -> (x east, z south)
    # draw the ground track and the credits on the map
    dr = ImageDraw.Draw(img)
    fs = max(12, img.size[0] // 90)                         # text size that reads at arm's length
    font = ImageFont.load_default(size=fs)
    sx, sy = img.size[0] / (x1 - x0), img.size[1] / (y1 - y0)
    # ground track: smoothed (Chaikin), drawn at 4x and scaled down so it is anti-aliased
    line = [((x - x0) * sx, (y - y0) * sy) for x, y in zip(xs, ys)]
    for _ in range(2):
        line = [line[0]] + [q for a, b in zip(line, line[1:]) for q in ((.75 * a[0] + .25 * b[0], .75 * a[1] + .25 * b[1]),
                                                                       (.25 * a[0] + .75 * b[0], .25 * a[1] + .75 * b[1]))] + [line[-1]]
    S = 4
    over = Image.new("L", (img.size[0] * S, img.size[1] * S), 0)
    ImageDraw.Draw(over).line([(u * S, v * S) for u, v in line], fill=255, width=max(2, img.size[0] // 700) * S, joint="curve")
    over = over.resize(img.size, Image.LANCZOS)
    img.paste(Image.new("RGB", img.size, (14, 31, 61)), (0, 0), over)
    dr = ImageDraw.Draw(img)
    dr.text((8, img.size[1] - 16), "Map (c) OpenStreetMap contributors. Track data adsb.lol (ODbL).", fill=(60, 70, 90), font=font)
    # key for the trail colours
    col = int(fs * 4.2)
    # put the keys in the corner the flight path crosses least
    bw, bh = col * 5 + fs * 4, fs * 15
    track_px = [((x - x0) * sx, (y - y0) * sy) for x, y in zip(xs, ys)]
    corners = [(fs, fs), (img.size[0] - bw, fs), (fs, img.size[1] - bh), (img.size[0] - bw, img.size[1] - bh - fs * 2)]
    kx, ky = min(corners, key=lambda c: sum(c[0] - fs <= u <= c[0] + bw and c[1] - fs <= v <= c[1] + bh for u, v in track_px))
    dr.rectangle((kx - fs // 2, ky - fs // 2, kx + col * 5 + fs, ky + fs * 3), fill=(255, 255, 255))
    dr.text((kx, ky), "Trail colour: estimated G", fill=(14, 31, 61), font=font)
    for j, (lo, hi, rgb) in enumerate(G_BANDS):
        c = tuple(int(v * 255) for v in rgb)
        dr.rectangle((kx + j * col, ky + int(fs * 1.4), kx + j * col + fs, ky + int(fs * 2.4)), fill=c)
        dr.text((kx + j * col + int(fs * 1.3), ky + int(fs * 1.3)), ("%.2g+" % lo) if hi > 9 else ("%.3g" % max(lo, 1.0)), fill=(14, 31, 61), font=font)
    flight_time = highlight_clock(pts)
    hl = flight_time.highlights
    times_ = [p["t"] for p in pts]
    import bisect
    r = int(fs * 0.9)
    for n, (a, b, k) in enumerate(hl, 1):
        p = pts[min(len(pts) - 1, bisect.bisect_left(times_, (a + b) / 2))]
        x, y = merc(p["lat"], p["lon"])
        cx_, cy_ = (x - x0) * sx, (y - y0) * sy
        dr.ellipse((cx_ - r, cy_ - r, cx_ + r, cy_ + r), fill=(196, 80, 27), outline=(255, 255, 255), width=2)
        dr.text((cx_, cy_), str(n), fill=(255, 255, 255), font=font, anchor="mm")
    ky2 = ky + fs * 4
    air = [p for p in pts if not p["gnd"]] or pts
    mins = round((air[-1]["t"] - air[0]["t"]) / 60)
    import datetime as _dt
    from zoneinfo import ZoneInfo
    day = _dt.datetime.fromtimestamp(air[0]["t"], ZoneInfo("America/Los_Angeles")).strftime("%a %b %-d")
    cs = next((x["flight"].strip() for e in d["trace"] if len(e) > 8 and isinstance(e[8], dict) for x in [e[8]] if x.get("flight")), "")
    title = ["%s  %s  %s" % (cs, d.get("r") or "", {"B779": "777-9", "B778": "777-8"}.get(d.get("t"), d.get("t") or "")),
             "%s, %s to %s · %d h %02d min flying" % (day, dt_local(air[0]["t"]), dt_local(air[-1]["t"]), mins // 60, mins % 60)]
    lines = title + [""] + ["%d  %s, %s (slow motion)" % (n, k, dt_local(a)) for n, (a, b, k) in enumerate(hl, 1)]
    lh = int(fs * 1.3)
    wmax = max([col * 5] + [dr.textlength(t, font=font) * 1.15 for t in lines])
    dr.rectangle((kx - fs // 2, ky2 - fs // 2, kx + wmax + fs // 2, ky2 + lh * len(lines) + fs // 2), fill=(255, 255, 255))
    for n, t in enumerate(lines):
        dr.text((kx, ky2 + lh * n), t, fill=(14, 31, 61), font=ImageFont.load_default(size=int(fs * 1.15)) if n == 0 else font)
    tex = os.path.join(work, "map.jpg")
    img.save(tex, quality=88)

    max_alt = max(p["alt"] for p in pts) or 1
    vz = TOP_M / max_alt                                    # metres of diorama per foot of altitude

    usdc = os.path.join(work, "diorama.usdc")
    stage = Usd.Stage.CreateNew(usdc)
    UsdGeom.SetStageUpAxis(stage, UsdGeom.Tokens.y)
    UsdGeom.SetStageMetersPerUnit(stage, 1.0)
    root = UsdGeom.Xform.Define(stage, "/Root")
    stage.SetDefaultPrim(root.GetPrim())
    stage.SetStartTimeCode(0)
    stage.SetEndTimeCode(SECONDS * FPS)
    stage.SetTimeCodesPerSecond(FPS)

    # map base
    m_map = material(stage, "/Root/Looks/Map", texture="map.jpg", rough=0.9)
    hw, hh = W / 2, H / 2
    mesh(stage, "/Root/Map", [(-hw, 0, -hh), (hw, 0, -hh), (hw, 0, hh), (-hw, 0, hh)], None, [0, 2, 1, 0, 3, 2], m_map,
         uvs=[(0, 1), (1, 1), (1, 0), (0, 0)])
    # base edge, so it reads as a board
    m_edge = material(stage, "/Root/Looks/Edge", color=(0.0, 0.22, 0.65))
    t = 0.012
    eb = [(-hw, -t, -hh), (hw, -t, -hh), (hw, -t, hh), (-hw, -t, hh), (-hw, 0, -hh), (hw, 0, -hh), (hw, 0, hh), (-hw, 0, hh)]
    mesh(stage, "/Root/Edge", eb, None, [0, 1, 5, 0, 5, 4, 1, 2, 6, 1, 6, 5, 2, 3, 7, 2, 7, 6, 3, 0, 4, 3, 4, 7, 0, 2, 1, 0, 3, 2], m_edge)

    # track curtain: from the ground up to the flight path (thinned to keep the file small)
    step = max(1, len(pts) // 1500)
    tp = pts[::step] + [pts[-1]]
    cv, ci = [], []
    for i, p in enumerate(tp):
        x, z = P(*merc(p["lat"], p["lon"]))
        cv += [(x, 0.001, z), (x, 0.001 + p["alt"] * vz, z)]
        if i:
            a = 2 * (i - 1)
            ci += [a, a + 1, a + 2, a + 1, a + 3, a + 2]
    mesh(stage, "/Root/Curtain", cv, None, ci, material(stage, "/Root/Looks/Curtain", color=(0.0, 0.22, 0.65), opacity=0.22))
    # the flight path itself, coloured by estimated G (one mesh per colour band)
    gs_ = g_load(tp)
    print("estimated G: max %.2f" % max(gs_))
    for band, (lo, hi, rgb) in enumerate(G_BANDS):
        ev, ei = [], []
        for i in range(1, len(tp)):
            g = max(gs_[i - 1], gs_[i])
            if not (lo <= g < hi):
                continue
            for p in (tp[i - 1], tp[i]):
                x, z = P(*merc(p["lat"], p["lon"]))
                y = 0.001 + p["alt"] * vz
                ev += [(x, y - 0.0018, z), (x, y + 0.0018, z)]
            a = len(ev) - 4
            ei += [a, a + 1, a + 2, a + 1, a + 3, a + 2]
        if ei:
            mesh(stage, "/Root/Path%d" % band, ev, None, ei, material(stage, "/Root/Looks/G%d" % band, color=rgb, rough=0.5))

    # the plane: keyframed position and attitude
    plane = UsdGeom.Xform.Define(stage, "/Root/Plane")
    op_t = plane.AddTranslateOp()
    op_yaw = plane.AddRotateYOp(opSuffix="yaw")
    op_pitch = plane.AddRotateXOp(opSuffix="pitch")
    op_roll = plane.AddRotateZOp(opSuffix="roll")
    t0, t1 = pts[0]["t"], pts[-1]["t"]
    times = [p["t"] for p in pts]

    def at(tt):
        import bisect
        i = max(0, min(len(pts) - 2, bisect.bisect_right(times, tt) - 1))
        a, b = pts[i], pts[i + 1]
        f = 0 if b["t"] == a["t"] else max(0.0, min(1.0, (tt - a["t"]) / (b["t"] - a["t"])))
        dtr = ((b["trk"] - a["trk"] + 540) % 360) - 180
        return {"lat": a["lat"] + (b["lat"] - a["lat"]) * f, "lon": a["lon"] + (b["lon"] - a["lon"]) * f,
                "alt": a["alt"] + (b["alt"] - a["alt"]) * f, "trk": (a["trk"] + dtr * f) % 360,
                "gs": a["gs"] + (b["gs"] - a["gs"]) * f, "vr": a["vr"] if f < .5 else b["vr"], "gnd": a["gnd"] and b["gnd"]}

    prev_yaw = None
    for k in range(0, SECONDS * FPS + 1, 2):
        tt = flight_time(k / FPS)
        s = at(tt)
        x, z = P(*merc(s["lat"], s["lon"]))
        y = 0.001 + s["alt"] * vz
        p0, p1 = at(tt - 8), at(tt + 8)
        turn = (((p1["trk"] - p0["trk"]) + 540) % 360 - 180) / 16 * DEG
        v = max(30, s["gs"] * 0.5144)
        bank = -max(-85, min(85, math.degrees(math.atan(v * turn / 9.81))))
        pitch = 0 if s["gnd"] else max(-12, min(18, math.degrees(math.atan((s["vr"] * 0.3048 / 60) / v)) + 2))
        yaw = -s["trk"]
        if prev_yaw is not None:                  # keep the angle continuous so it never spins the long way round
            while yaw - prev_yaw > 180: yaw -= 360
            while yaw - prev_yaw < -180: yaw += 360
        prev_yaw = yaw
        op_t.Set(Gf.Vec3d(x, y, z), k)
        op_yaw.Set(yaw, k)
        op_pitch.Set(pitch, k)
        op_roll.Set(bank, k)

    model = UsdGeom.Xform.Define(stage, "/Root/Plane/Model")
    model.AddScaleOp().Set(Gf.Vec3f(PLANE_M / 77.0))
    with open(plane_json) as f:
        parts = json.load(f)
    for i, (hexc, g) in enumerate(parts.items()):
        rgb = tuple(int(hexc[j:j + 2], 16) / 255 for j in (1, 3, 5))
        pos = [tuple(g["pos"][j:j + 3]) for j in range(0, len(g["pos"]), 3)]
        nrm = [tuple(g["nrm"][j:j + 3]) for j in range(0, len(g["nrm"]), 3)]
        mesh(stage, "/Root/Plane/Model/Part%d" % i, pos, nrm, g["idx"], material(stage, "/Root/Looks/Plane%d" % i, color=rgb, rough=0.45))

    stage.GetRootLayer().Save()
    ok = UsdUtils.CreateNewARKitUsdzPackage(usdc, os.path.abspath(out))
    shutil.rmtree(work, ignore_errors=True)
    if not ok:
        raise RuntimeError("could not package " + out)
    print("map zoom %d, %d points, %s: %s (%.0f KB)" % (zoom, len(pts), "ok" if ok else "FAILED", out, os.path.getsize(out) / 1e3))
    try:
        from pxr.UsdUtils.complianceChecker import ComplianceChecker
    except ImportError:
        return
    checker = ComplianceChecker(arkit=True, skipARKitRootLayerCheck=False)
    checker.CheckCompliance(out)
    for msg in checker.GetErrors() + checker.GetFailedChecks():
        print("  check:", msg)


if __name__ == "__main__":
    main(*sys.argv[1:4])
