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
- **probably landed**: no signal for 5 min while below 3,000 ft. A plane that drops out of coverage higher up sends no email (and none when it reappears within 2 hours)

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

## Sounds

`sounds/bank-angle.mp3` (the 3D replay's "Bank angle, bank angle" alert) was made by the site owner
with text-to-speech. Other spoken alerts use the browser's built-in voice.
