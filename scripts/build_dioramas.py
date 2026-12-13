"""Builds an AR diorama (flights/ar/<flight>.usdz) for every finished flight in flights/index.json
that does not have one yet, and removes dioramas whose flight is gone (e.g. after a day was redone).

Usage: python3 scripts/build_dioramas.py plane.json [max_new]
plane.json comes from scripts/export_plane.mjs (the same 3D plane as the 3D replay)."""
import json, os, sys, traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make_ar

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "flights")
AR = os.path.join(ROOT, "ar")


def main(plane, max_new=10):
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
        if os.path.exists(out):
            continue
        if made >= max_new:
            print("stopping after", max_new, "new dioramas; the rest come next run")
            break
        try:
            make_ar.main(os.path.join(ROOT, want[name]["file"]), plane, out)
            made += 1
        except Exception:
            traceback.print_exc()
            print("could not build", name, "- skipped")
            if os.path.exists(out):
                os.remove(out)
    print(made, "new dioramas")


if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 10)
