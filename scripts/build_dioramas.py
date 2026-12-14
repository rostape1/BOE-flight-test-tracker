"""Builds an AR diorama (flights/ar/<flight>.usdz) for every finished flight in flights/index.json
that does not have one yet, and removes dioramas whose flight is gone (e.g. after a day was redone).

Usage: python3 scripts/build_dioramas.py plane.json [max_new] [--rebuild]   (--rebuild: redo existing ones too)
plane.json comes from scripts/export_plane.mjs (the same 3D plane as the 3D replay)."""
import json, os, sys, traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make_ar

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "flights")
AR = os.path.join(ROOT, "ar")


def main(plane, max_new=10, rebuild=False):
    idx = json.load(open(os.path.join(ROOT, "index.json")))
    flights = idx["flights"] if isinstance(idx, dict) else idx
    os.makedirs(AR, exist_ok=True)
    want = {f["file"][:-len(".json.gz")]: f for f in flights
            if f["file"].endswith(".json.gz") and not f.get("open")}
    for name in os.listdir(AR):
        if name.endswith(".usdz") and name[:-5] not in want:
            os.remove(os.path.join(AR, name))
            print("removed", name)
    made = 0
    for name in sorted(want, reverse=True):              # newest first
        out = os.path.join(AR, name + ".usdz")
        if os.path.exists(out) and not rebuild:
            continue
        if made >= max_new:
            print("stopping after", max_new, "new dioramas; the rest come next run")
            break
        try:
            tmp = os.path.join(AR, name + ".new.usdz")       # an existing diorama is only replaced once the new one is built
            make_ar.main(os.path.join(ROOT, want[name]["file"]), plane, tmp)
            os.replace(tmp, out)
            made += 1
        except Exception:
            traceback.print_exc()
            print("could not build", name, "- skipped")
            if os.path.exists(tmp):
                os.remove(tmp)
    print(made, "new dioramas")


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a != "--rebuild"]
    main(args[0], int(args[1]) if len(args) > 1 else 10, "--rebuild" in sys.argv)
