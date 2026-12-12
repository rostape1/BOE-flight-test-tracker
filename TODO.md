# Ideas / to do

## Low priority
- **Next-day flight report with estimated G.** Live checks are once a minute, too coarse to see turns
  or pull-ups. adsb.lol publishes each day's full-detail history (positions every few seconds) as
  GitHub releases (adsblol/globe_history_YYYY; see https://www.adsb.lol/docs/open-data/historical/).
  Pull the BOE001-BOE004 traces from it and estimate turn G from turn rate and speed, plus max
  climb/descent. Notes: next day only; downloads are gigabytes, so it needs a computer or cloud job,
  not the Google script; the result is an estimate, not measured G. First check that the 2026
  releases are still published.
