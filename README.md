# BOE flight tracker

Tracks Boeing test callsigns BOE001–BOE004 (also matched if shown as BOE1 or BOE01) and emails the family when they
take off or land.

- **Map:** https://rostape1.github.io/BOE-flight-test-tracker/ (`index.html`, published by GitHub Pages)
- **Checks and emails:** a Google Apps Script in the owner's Google account (`google/Code.gs`, setup in
  `google/SETUP.md`). Every minute it reads adsb.lol (adsb.fi as backup), emails takeoffs and landings from Gmail,
  and publishes the latest positions, which the map reads.

The map shows a yellow "out of date" warning if the Google script stops updating.

## Alerts
- **took off**: on the ground, then airborne (or first seen airborne below 5,000 ft)
- **is flying**: first seen airborne at altitude (took off somewhere without receiver coverage)
- **landing soon** (Google script only): descending toward Boeing Field, Paine Field or Moses Lake, about 15 min out by straight-line estimate; at most one per hour per plane
- **landed**: airborne, then on the ground
- No email when a plane drops out of view: only confirmed events (seen taking off, seen on the ground) are emailed

## Running without Google
`monitor.py` does the same checks from any always-on computer (Python 3.8+, no packages); see the top of the file
for email / ntfy / Telegram settings. Run with `python3 monitor.py`.

## Flight history and replay
`replay.html` plays back past BOE001–BOE004 flights on a map. The **Fetch flight history** workflow
(`.github/workflows/fetch-flights.yml`, every 6 hours) streams adsb.lol's daily archive
(github.com/adsblol/globe_history_YYYY, published the day after), keeps only flights flown as
BOE001–BOE004, and saves each as a small gzip file in `flights/` (about 35 KB for a 5-hour flight).
Nothing else from the archive is stored. To redo a day, run the workflow by hand with that date.

## Speeds in the replay
- **GS** (ground speed) is measured: speed over the ground, wind included.
- **TAS** (true airspeed), **MACH**, **IAS** (indicated airspeed) and **WIND** are estimates, marked "est.". The daily job
  takes winds and temperatures at the plane's height from a weather model,
  [Open-Meteo's Historical Forecast API](https://open-meteo.com/en/docs/historical-forecast-api) (`scripts/add_winds.py`),
  and subtracts the wind from the ground speed. Model winds at cruise height are usually within 10-20 kt.

## Weather in the 3D replay
The clouds, haze, rain and snow follow the real weather of each flight (`scripts/add_weather.py`, run by the daily job;
the "Weather on/off" button hides them):
- **Observed:** near airports, the cloud heights and amounts, visibility and rain or snow come from the airport's own
  report (METAR). The readout's **WX** item names the airport and the time of the report.
- **Estimated ("est."):** away from airports, and for cloud tops and high cloud, they come from NOAA's HRRR weather model.
  Contrails appear where that model's temperature and humidity would allow them.
- **Satellite:** by day, where the cloud and the gaps are follows GOES pictures (about 3 km detail, a new one every 20
  minutes or 100 km). Snow on the ground can look like cloud to it.
- **Illustrative:** the shape of each single cloud is made up; near the plane, cloud is drawn thinner than real so the plane
  stays visible, and mean wind for the flight moves the clouds along.

Data: METAR archive and HRRR soundings from the [Iowa Environmental Mesonet](https://mesonet.agron.iastate.edu/) (Iowa
State University), HRRR by NOAA. Satellite: NOAA GOES GeoColor. We acknowledge the use of imagery provided by services from
NASA's Global Imagery Browse Services (GIBS), part of NASA's Earth Science Data and Information System (ESDIS).

## The look of the 3D replay
- **Ground:** USGS photos in the US (public domain), Sentinel-2 elsewhere (EOX, CC BY-NC-SA 4.0: non-commercial use only).
  Boeing Field has its own sharper tiles in `bfi/` (USGS NAIP; `scripts/make_airport_tiles.py`).
- **Buildings:** outlines from OpenStreetMap (ODbL). Around Boeing Field they get photo roofs and drawn-on windows or
  siding (`scripts/make_buildings.py`). Windows are illustrative; heights come from a laser survey where it
  could measure the roof (`scripts/make_trees.py`), else from the map, and heights nobody has mapped are guessed from the size.
- **Smooth motion** (`steady` in `replay3d.html`): recorded heights come in 25 ft steps and positions a little early or late, so the path takes its shape
  from the reported speed, heading and climb rate, and its place from the averaged positions. Touchdown is where the steady glide meets the runway;
  the flare in the last seconds is drawn, not recorded.
- **Trees around Boeing Field** (`trees.js`, `bfi/trees.bin`): about 31,000, each where the 2021 King County laser survey (USGS 3DEP, public domain)
  found one, with its height and width. Bare, green or turning with the month of the flight; which ones are conifers is guessed from the shape.
  Trees cut or planted since 2021 are not known. `python3 scripts/make_trees.py CACHE_DIR`, after `make_buildings.py`, makes them again.
- **Parked planes and vehicles** (`bfi/ramp.json`): about 100 planes and 650 vehicles where the same survey found them that day in 2021, as simple
  shapes with made-up colours. They are the same for every flight. `python3 scripts/make_ramp.py CACHE_DIR`, after `make_trees.py`, makes the list.
- **Plane:** built in code from published dimensions and matched to photos by eye. Existing AR dioramas keep the plane
  they were made with until they are rebuilt (`rebuild_ar` in the fetch-flights job).
- **Arrival scene:** plays when a recording ends with the plane standing on the ground, or with the Arrival button
  (`&arrive=1` in a link). Position, times and numbers are from the recording; stairs and door are an illustration.
- `badge.svg` was redrawn from a photo of a Boeing flight-test badge. This is an unofficial flight tracker.

## Cockpit, spotter and moving parts
- **Cockpit** (`cockpit.js`): looks out from the flight deck, drag to look around. The screens are drawn in the style of a 777X flight deck,
  not copied from one. Speed is an estimate unless broadcast; below 18,000 ft the height is the drawn one, matched to the runway, so it can
  differ from the broadcast height in the readout. There are no engine readings, because they are not in the data.
- **Spotter:** stands beside the runway (or under a low pass) and follows the plane with a zoom lens, at 1x and with sound, going from one
  takeoff, low pass or landing to the next.
- **Window seat:** a seat on the left behind the wing; drag to look around. The cabin wall is a simple frame.
- **Boeing Field up close** (`airfield.js`): sharp runway paint and fine grain over the aerial photo, runway, approach and taxiway lights,
  PAPI, windsocks and parked planes. The paint and the parking spots were measured on the photo; the photo still shows the old runway
  numbers (13R/31L), so 14R/32L are painted over them. Which planes are parked on a given day is not known, the exact lamp and windsock
  spots are typical ones, and the control tower is not marked because its position could not be confirmed.
- **Moving parts:** flaps, slats, spoilers, gear, lights, tyre smoke and vapour are not in the data. They are worked out from the plane's speed,
  height, turn and time (`movePlane`, `effects`), so they show what is typical, not what the crew did.

## Highlights film and vertical video
**✨ Highlights** in the 3D replay plays a film of about 30 to 70 seconds: takeoff, up to five of the flight's marked moments (the best turn also from
the cockpit), the approach from the cockpit, landing,
then the arrival scene. `&highlights=1` in a link starts it. Buildings standing between the camera and the plane are left out of
the film shots. Bank angles and G are estimates from the track, marked "est.", and can be too high where positions are rough.

**⏩ Flight story** plays the whole flight in about three minutes (`storyShots` and `route` in `replay3d.html`): it rushes along the route from high up
and swoops down, slowing, for up to seven moments. Link: `?f=FLIGHT&story=1`. Flights without a recorded takeoff, landing or moment have no story.
Between film scenes the last picture stays on screen while the next one loads.

The film and the arrival scene have sound (`sound.js`): jet, wind, touchdown and door noises made in the browser from noise and tones,
following the plane's real distance and speed. They are not recordings of the 777X. The music is written and
played by the same file, growing with the film. Browsers allow sound only after a tap. The MP4s stay
silent, so that music can be added when posting.

`node scripts/make_video.mjs 2026-12-18_BOE003_1059 out.mp4` draws a 15-30 second vertical version (1080x1920, 30 fps, H.264 with a
silent sound track) frame by frame; it needs Playwright and ffmpeg. The **Make highlights video** action does the same on GitHub: by
itself for new flights with at least one flagged moment, or by hand for any flight. It keeps the MP4 with the `videos` release, at
`https://github.com/rostape1/BOE-flight-test-tracker/releases/download/videos/<flight>.mp4`. The live map, both replays and the
arrival card then show a download link (`videos.js`). The satellite pictures are for non-commercial use only, and the credits in the video must stay.

## Sounds

`sounds/bank-angle.mp3` (the 3D replay's "Bank angle, bank angle" alert) was made by the site owner
with text-to-speech. Other spoken alerts use the browser's built-in voice.

## Moses Lake up close
`mwh/` holds aerial photo tiles (USGS NAIP, public domain) cut to the shape of runway 14L/32R and its approach; `airfield.js` paints the runway markings
and lights over them, as at Boeing Field. Grass at Boeing Field is turned green in the wet months, because the photo is from a dry summer.

## Flight list
The home page lists every saved flight once, newest first; the buttons above it (or a tap on a plane) narrow it down. Links: `#BOE003`, `#video`, `#flights`.
The few words about each flight come from `scripts/add_moments.mjs`, which runs the 3D replay's own code after each fetch and writes `best` and `film` into
`flights/index.json`. Run it with `--force` after changing how the replay finds moments.

## Which flights are kept
`scripts/fetch_flights.py` keeps every flight under the call signs BOE001-BOE004, and every flight of the four planes themselves (matched by ICAO address), whatever call sign they use.
In that case the entry in `flights/index.json` has `as`, the call sign used. `--missed 2026-12-12` looks through a day again and only adds what is not saved yet.
