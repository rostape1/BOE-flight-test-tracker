# Ideas / to do

## Low priority
- **Estimated G in the replay.** Full-detail tracks (a position every few seconds) now arrive daily
  in `flights/` (see README). Estimate turn G from turn rate and speed and show it in the replay
  readout, plus max climb/descent per flight. It is an estimate from the track, not measured G.
- **ATC audio in the 3D replay, kept private.** The user downloads the LiveATC KBFI Ground/Tower archive
  file themselves (the replay pages already say which half-hour file and minute). An "Add ATC audio"
  button on replay3d.html loads it from the device (never uploaded or published) and plays it in sync
  at 1x around takeoff/landing, using the file's half-hour slot as its start time. Do not download or
  publish LiveATC recordings automatically: their terms allow personal listening only.

## Parked (later)
- **Live 3D view** of a plane flying now. Live data is thin: one position a minute from the Google
  script, trail is position only (no heights). Option: have google/Code.gs store altitude in each
  trail point so the live path climbs/descends. adsb.lol / adsb.fi don't allow direct browser calls (no CORS).
- **Test manoeuvre finder**: auto-mark low passes, steep turns, steep descents, racetrack patterns.
- **Cockpit view**: camera at the nose looking forward (no cockpit interior needed).
