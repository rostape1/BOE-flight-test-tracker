#!/usr/bin/env python3
"""Make an AR "flight diorama" (USDZ, opens in iPhone/iPad/Vision Pro AR Quick Look) from a flight file.

A flat map base (about 80 cm across) with the track as a see-through curtain, and the 777-9 flying the
whole flight in about a minute. Altitude is exaggerated so climbs and descents are visible.

  python3 scripts/make_ar.py flights/2026-12-11_BOE003_1011.json.gz plane.json
(plane.json: the 777-9 model's meshes, exported from replay3d.html; see scripts/export_plane.mjs)
Needs: pip install usd-core pillow
"""
import gzip, io, json, math, os, sys, urllib.request
from PIL import Image, ImageDraw
from pxr import Gf, Sdf, Usd, UsdGeom, UsdShade, UsdUtils, Vt

BASE_M = 0.8          # size of the longer side of the map base, metres
TOP_M = 0.12          # height of the highest point of the flight above the base, metres
PLANE_M = 0.06        # length of the model plane, metres
SECONDS = 120         # length of the animation
HIGHLIGHT_SHARE = 0.75  # share of it spent on takeoff, landing and the best turns (slow motion)
FPS = 30
TILE_PX = 2048        # map texture size (longer side)
DEG = math.pi / 180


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
    z = max(1, min(12, int(math.log2(TILE_PX / (span * 256)))))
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


def g_load(pts):
    """Estimated load factor from turn rate and speed (level-turn formula; not a measurement)."""
    out = []
    for i, p in enumerate(pts):
        a, b = max(0, i - 1), min(len(pts) - 1, i + 1)
        while a > 0 and p["t"] - pts[a]["t"] < 10: a -= 1
        while b < len(pts) - 1 and pts[b]["t"] - p["t"] < 10: b += 1
        dt = pts[b]["t"] - pts[a]["t"]
        if p["gnd"] or dt <= 0 or dt > 40:
            out.append(1.0); continue
        w = abs(((pts[b]["trk"] - pts[a]["trk"] + 540) % 360) - 180) * DEG / dt
        v = p["gs"] * 0.5144
        out.append(min(2.5, math.sqrt(1 + (v * w / 9.81) ** 2)))
    return out


def highlight_clock(pts):
    """Maps animation seconds to flight time: slow motion through takeoff, landing and the three most
    interesting stretches (sharpest turns, low passes), fast-forward through the rest. Never skips."""
    t0, t1 = pts[0]["t"], pts[-1]["t"]
    air = [p for p in pts if not p["gnd"]]
    wins = []
    if air:
        wins.append((air[0]["t"] - 60, air[0]["t"] + 360))      # takeoff
        wins.append((air[-1]["t"] - 360, air[-1]["t"] + 60))    # landing
    # interest: how fast the heading changes over 2 minutes, plus being low away from the airports
    score = []
    for i, p in enumerate(pts):
        j = i
        while j < len(pts) - 1 and pts[j]["t"] - p["t"] < 120:
            j += 1
        turn = abs(((pts[j]["trk"] - p["trk"] + 540) % 360) - 180) if j > i else 0
        low = 60 if (not p["gnd"] and p["alt"] < 3000) else 0
        score.append((turn + low, p["t"]))
    for sc, t in sorted(score, reverse=True):
        if len(wins) >= 5 or sc < 30:
            break
        w = (t - 60, t + 180)
        if all(w[1] < a or w[0] > b for a, b in wins):
            wins.append(w)
    wins = sorted((max(t0, a), min(t1, b)) for a, b in wins)
    merged = []
    for a, b in wins:
        if merged and a <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], b))
        else:
            merged.append((a, b))
    inside = sum(b - a for a, b in merged)
    outside = (t1 - t0) - inside
    share = HIGHLIGHT_SHARE if outside > 0 else 1.0
    slow = inside / (SECONDS * share) if inside else 1     # flight seconds per animation second
    fast = outside / (SECONDS * (1 - share)) if outside else 1
    print("highlights: %s" % ", ".join("%d min" % round((b - a) / 60) for a, b in merged))
    # piecewise-linear clock
    knots, ft, at = [(0.0, t0)], t0, 0.0
    for a, b in merged + [(t1, t1)]:
        if a > ft:
            at += (a - ft) / fast; knots.append((at, a))
        if b > a:
            at += (b - a) / slow; knots.append((at, b))
        ft = max(ft, b)
    def clock(sec):
        sec = sec * knots[-1][0] / SECONDS
        for (a0, f0), (a1, f1) in zip(knots, knots[1:]):
            if sec <= a1:
                return f0 + (f1 - f0) * ((sec - a0) / (a1 - a0) if a1 > a0 else 0)
        return knots[-1][1]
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
    work = os.path.dirname(os.path.abspath(out))
    img, zoom = map_texture(x0, y0, x1, y1, None)
    scale = BASE_M / max(x1 - x0, y1 - y0)                 # metres of diorama per mercator unit
    W, H = (x1 - x0) * scale, (y1 - y0) * scale
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    P = lambda x, y: ((x - cx) * scale, (y - cy) * scale)  # -> (x east, z south)
    # draw the ground track and the credits on the map
    dr = ImageDraw.Draw(img)
    sx, sy = img.size[0] / (x1 - x0), img.size[1] / (y1 - y0)
    dr.line([((x - x0) * sx, (y - y0) * sy) for x, y in zip(xs, ys)], fill=(14, 31, 61), width=max(2, img.size[0] // 700))
    dr.text((8, img.size[1] - 16), "Map (c) OpenStreetMap contributors. Track data adsb.lol (ODbL).", fill=(60, 70, 90))
    # key for the trail colours
    kx, ky = 10, 10
    dr.rectangle((kx - 4, ky - 4, kx + 300, ky + 30), fill=(255, 255, 255))
    dr.text((kx, ky), "Trail colour: estimated G in turns", fill=(14, 31, 61))
    for j, (lo, hi, rgb) in enumerate(G_BANDS):
        c = tuple(int(v * 255) for v in rgb)
        dr.rectangle((kx + j * 58, ky + 14, kx + j * 58 + 14, ky + 24), fill=c)
        dr.text((kx + j * 58 + 17, ky + 14), ("%.2g+" % lo) if hi > 9 else ("%.2g" % max(lo, 1.0)), fill=(14, 31, 61))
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

    flight_time = highlight_clock(pts)
    prev_yaw = None
    for k in range(0, SECONDS * FPS + 1, 2):
        tt = flight_time(k / FPS)
        s = at(tt)
        x, z = P(*merc(s["lat"], s["lon"]))
        y = 0.001 + s["alt"] * vz
        p0, p1 = at(tt - 8), at(tt + 8)
        turn = (((p1["trk"] - p0["trk"]) + 540) % 360 - 180) / 16 * DEG
        v = max(30, s["gs"] * 0.5144)
        bank = -max(-35, min(35, math.degrees(math.atan(v * turn / 9.81))))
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
    ok = UsdUtils.CreateNewARKitUsdzPackage(usdc, out)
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
