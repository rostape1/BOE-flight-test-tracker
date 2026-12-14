/**
 * BOE flight alerts: Google Apps Script version.
 *
 * Checks Boeing test callsigns BOE001-BOE004 every minute, emails the family on takeoff and
 * landing (from your own Gmail), and publishes the latest positions for the map page.
 *
 * Setup: see google/SETUP.md. In short: paste this file into a new Apps Script project,
 * put the family's emails in MAIL_TO, run `setup`, then deploy as a web app.
 */

const CONFIG = {
  // Who gets the alerts. They are sent as BCC, so family members don't see each other's addresses.
  MAIL_TO: ['you@example.com'],
  MAP_URL: 'https://rostape1.github.io/BOE-flight-test-tracker/',
};

const SOURCES = ['https://api.adsb.lol/v2/callsign/', 'https://opendata.adsb.fi/api/v2/callsign/'];
const LOST_S = 300;      // unseen this long while airborne -> "probably landed" email if it was low
const TRAIL_MAX = 150;   // positions kept per flight (Script Properties hold ~9 KB per flight)
// "Landing soon" alert: one email when a plane is descending toward one of these ~15 min out.
const AIRPORTS = [
  { name: 'Boeing Field', lat: 47.5300, lon: -122.3019 },   // KBFI, Seattle
  { name: 'Paine Field', lat: 47.9063, lon: -122.2816 },    // KPAE, Everett
  { name: 'Moses Lake', lat: 47.2077, lon: -119.3202 },     // KMWH, Grant County International
];
const SOON_MIN = 15;        // alert when the estimated time to landing drops to this many minutes
const SOON_REPEAT_S = 3600; // after an alert, stay quiet this long (practice approaches, go-arounds)
const FLIGHTS = [1, 2, 3, 4].map(n => ({
  n,
  name: 'BOE' + String(n).padStart(3, '0'),
  variants: ['BOE00' + n, 'BOE' + n],      // broadcast as BOE001; some trackers show BOE1
  re: new RegExp('^BOE0*' + n + '$'),
}));

/** Run once by hand: starts the 1-minute timer, does a first check and sends a test email. */
function setup() {
  if (CONFIG.MAIL_TO.includes('you@example.com')) throw new Error('First put the family emails in MAIL_TO at the top.');
  ScriptApp.getProjectTriggers()
    .filter(t => t.getHandlerFunction() === 'checkFlights')
    .forEach(t => ScriptApp.deleteTrigger(t));
  ScriptApp.newTrigger('checkFlights').timeBased().everyMinutes(1).create();
  checkFlights();
  sendTestEmail();
  console.log('Set up: checking every minute. Current state: ' + JSON.stringify(summary_()));
}

/** Sends a test alert to everyone in MAIL_TO. */
function sendTestEmail() {
  send_('BOE tracker test', 'Alerts are working. You will get an email like this when BOE001-BOE004 take off or land.', '');
}

/** Stops the timer (alerts stop until you run setup again). */
function stop() {
  ScriptApp.getProjectTriggers().forEach(t => ScriptApp.deleteTrigger(t));
}

/** Called by the timer every minute. */
function checkFlights() {
  const lock = LockService.getScriptLock();
  if (!lock.tryLock(5000)) return;
  try {
    const props = PropertiesService.getScriptProperties();
    const results = fetchAllFlights_(props);
    if (!results) { console.warn('No flight data this round (sources unreachable).'); return; }
    const now = Date.now() / 1000;
    FLIGHTS.forEach((f, i) => {
      const st = JSON.parse(props.getProperty(f.name) || '{"state":"unknown","ac":null,"seen_at":0,"trail":[]}');
      update_(f, st, results[i], now);
      props.setProperty(f.name, JSON.stringify(st));
    });
    props.setProperty('_updated', String(now));
  } finally {
    lock.releaseLock();
  }
}

/** Web app endpoint: the map page reads the latest positions from here. */
function doGet() {
  return ContentService.createTextOutput(JSON.stringify(snapshot_()))
    .setMimeType(ContentService.MimeType.JSON);
}

// ---------------------------------------------------------------------------------------------

function snapshot_() {
  const props = PropertiesService.getScriptProperties();
  const out = { _updated: Number(props.getProperty('_updated') || 0), _source: 'google' };
  FLIGHTS.forEach(f => {
    const st = JSON.parse(props.getProperty(f.name) || 'null');
    if (st) out[f.name] = st;
  });
  return out;
}

function summary_() {
  const s = snapshot_();
  return FLIGHTS.map(f => f.name + ': ' + (s[f.name] ? s[f.name].state : 'unknown')).join(', ');
}

/** One aircraft (or null) per flight; null overall if no source answered. */
function fetchAllFlights_(props) {
  const first = Number(props.getProperty('_source_idx') || 0);
  const order = [first, 1 - first];
  for (const idx of order) {
    const reqs = [];
    FLIGHTS.forEach(f => f.variants.forEach(v =>
      reqs.push({ url: SOURCES[idx] + encodeURIComponent(v), muteHttpExceptions: true })));
    let resps;
    try { resps = UrlFetchApp.fetchAll(reqs); } catch (e) { console.warn(SOURCES[idx] + ': ' + e); continue; }
    const ok = resps.filter(r => r.getResponseCode() === 200).length;
    if (ok < reqs.length / 2) { console.warn(SOURCES[idx] + ': only ' + ok + '/' + reqs.length + ' answered'); continue; }
    if (idx !== first) props.setProperty('_source_idx', String(idx));
    let k = 0;
    return FLIGHTS.map(f => {
      let best = null;
      f.variants.forEach(() => {
        const r = resps[k++];
        if (r.getResponseCode() !== 200) return;
        let data;
        try { data = JSON.parse(r.getContentText()); } catch (e) { return; }
        (data.ac || data.aircraft || []).forEach(ac => {
          if (f.re.test(String(ac.flight || '').trim()) && (!best || (ac.seen || 0) < (best.seen || 0))) best = ac;
        });
      });
      return best && slim_(best);
    });
  }
  return null;
}

function slim_(ac) {
  const keep = ['hex', 'flight', 'r', 't', 'alt_baro', 'gs', 'track', 'lat', 'lon', 'seen', 'baro_rate', 'geom_rate'];
  const o = {};
  keep.forEach(k => { if (ac[k] !== undefined) o[k] = ac[k]; });
  if (o.lat === undefined && ac.lastPosition) { o.lat = ac.lastPosition.lat; o.lon = ac.lastPosition.lon; }
  return o;
}

function pos_(ac) { return ac && ac.lat != null ? [ac.lat, ac.lon] : null; }
function fmtAlt_(a) { return a == null ? '–' : a === 'ground' ? 'ground' : Math.round(a).toLocaleString('en-US') + ' ft'; }
function where_(ac) {
  const p = pos_(ac);
  return p ? 'near ' + p[0].toFixed(3) + ', ' + p[1].toFixed(3) + ' (https://www.google.com/maps?q=' + p[0].toFixed(5) + ',' + p[1].toFixed(5) + ')'
           : 'position unknown';
}
function trackLink_(ac) { return ac && ac.hex ? 'https://globe.adsb.lol/?icao=' + ac.hex : ''; }

function update_(f, st, ac, now) {
  const cur = !ac ? 'absent' : ac.alt_baro === 'ground' ? 'ground' : 'air';
  const prev = st.state;
  const prevAc = st.ac;
  const prevSeen = st.seen_at;
  if (ac) { st.ac = ac; st.seen_at = now - Number(ac.seen || 0); }
  const p = pos_(ac);
  if (cur === 'air' && p) {
    if (prev === 'ground' || prev === 'absent') st.trail = [];
    const pt = [Math.round(p[0] * 1e4) / 1e4, Math.round(p[1] * 1e4) / 1e4];
    const last = st.trail[st.trail.length - 1];
    if (!last || last[0] !== pt[0] || last[1] !== pt[1]) st.trail = st.trail.concat([pt]).slice(-TRAIL_MAX);
  }
  if (cur === 'air' && prev === 'air') landingSoon_(f, st, ac, prevAc, now);
  if (prev === 'unknown') { st.state = cur; return; }
  if (cur === prev || (cur === 'absent' && prev === 'air' && now - st.seen_at < LOST_S)) return;
  const last = st.ac || {};
  const tag = f.name + (last.r ? ' (' + last.r + ')' : '');
  // back in view after vanishing high up (a coverage gap, no email was sent then): stay quiet unless
  // it has been gone over 2 hours, which more likely means a new flight
  const gap = st.lostHigh && now - prevSeen < 7200;
  st.lostHigh = false;
  if (cur === 'air' && prev === 'absent' && gap) { st.state = cur; return; }
  if (cur === 'air') {
    const low = typeof ac.alt_baro === 'number' && ac.alt_baro < 5000;
    send_(prev === 'ground' || low ? tag + ' took off' : tag + ' is flying',
          (prev === 'ground' ? 'Departed' : 'Now airborne') + ' at ' + fmtAlt_(ac.alt_baro) + ', ' + where_(ac), trackLink_(ac));
  } else if (cur === 'ground' && prev === 'air') {
    send_(tag + ' landed', 'On the ground ' + where_(ac), trackLink_(ac));
  } else if (cur === 'absent' && prev === 'air') {
    // No "signal lost" emails: planes drop out of receiver coverage all the time, so they only cause worry.
    // Email only when it vanished low down, which almost always means it landed somewhere.
    const a = last.alt_baro, low = typeof a === 'number' && a < 3000;
    st.lostHigh = !low;
    if (low) send_(tag + ' probably landed', 'Last seen at ' + fmtAlt_(a) + ', ' + where_(last), trackLink_(last));
  }
  st.state = cur;
}

/** Distance in nautical miles and bearing in degrees from point a to point b. */
function distBearing_(a, b) {
  const r = Math.PI / 180, la1 = a[0] * r, la2 = b[0] * r, dl = (b[1] - a[1]) * r;
  const d = 2 * Math.asin(Math.sqrt(Math.sin((la2 - la1) / 2) ** 2 + Math.cos(la1) * Math.cos(la2) * Math.sin(dl / 2) ** 2));
  const brg = Math.atan2(Math.sin(dl) * Math.cos(la2), Math.cos(la1) * Math.sin(la2) - Math.sin(la1) * Math.cos(la2) * Math.cos(dl));
  return { nm: d * 3440.065, deg: (brg / r + 360) % 360 };
}

/**
 * Estimate only: test flights file no arrival time. Fires when the plane is descending, below
 * 18,000 ft, pointed roughly at an airport (or already within 15 NM of it and low), and the
 * straight-line time at its current speed, plus a few minutes for the approach, is about 15 minutes
 * or less. Boeing Field and Paine Field are close, so a plane from the north can fit both: then the
 * email names both, nearest first.
 */
function landingSoon_(f, st, ac, prevAc, now) {
  const p = pos_(ac), alt = ac.alt_baro;
  if (!p || typeof alt !== 'number' || alt > 18000) return;
  if (st.soon_at && now - st.soon_at < SOON_REPEAT_S) return;
  const rate = ac.baro_rate != null ? ac.baro_rate : ac.geom_rate;
  const prevAlt = prevAc && typeof prevAc.alt_baro === 'number' ? prevAc.alt_baro : null;
  const descending = rate != null ? rate < -300 : prevAlt != null && alt < prevAlt - 200;
  if (!descending) return;
  const gs = Math.max(Number(ac.gs) || 0, 140);
  const hits = AIRPORTS.map(apt => {
    const db = distBearing_(p, [apt.lat, apt.lon]);
    const off = Math.abs(((Number(ac.track) - db.deg) + 540) % 360 - 180);
    return { apt, nm: db.nm, toward: off <= 30 || (db.nm <= 15 && alt < 5000), eta: db.nm / gs * 60 + 3 };
  }).filter(h => h.toward && h.eta <= SOON_MIN).sort((a, b) => a.nm - b.nm);
  if (!hits.length) return;
  st.soon_at = now;
  const h = hits[0], mins = Math.max(1, Math.round(h.eta));
  const at = Utilities.formatDate(new Date((now + mins * 60) * 1000), 'America/Los_Angeles', 'h:mm a');
  const names = hits.map(x => x.apt.name).join(' or ');
  const tag = f.name + (ac.r ? ' (' + ac.r + ')' : '');
  send_(tag + ' landing soon at ' + names,
        'Estimated landing in about ' + mins + ' min (around ' + at + '). Now ' + Math.round(h.nm * 1.15078) +
        ' miles from ' + h.apt.name + ' at ' + fmtAlt_(alt) + ', descending.' +
        (hits.length > 1 ? ' It is lined up for both airports, so it could be either.' : '') +
        ' This is an estimate: test flights sometimes do practice approaches.',
        trackLink_(ac));
}

function send_(title, body, url) {
  const text = body + (url ? '\nLive track: ' + url : '') + '\n\nMap: ' + CONFIG.MAP_URL;
  console.log('ALERT ' + title + ': ' + body);
  MailApp.sendEmail({
    to: Session.getEffectiveUser().getEmail(),
    bcc: CONFIG.MAIL_TO.join(','),
    name: 'BOE flight alerts',
    subject: title,
    body: text,
  });
}
