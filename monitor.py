#!/usr/bin/env python3
"""Watch Boeing test callsigns BOE001-BOE004 and send a message on takeoff / landing.

No packages needed (Python 3.8+ standard library only). Configure with environment variables:

  NTFY_TOPIC          ntfy.sh topic to push to (install the ntfy app and subscribe to it)
  TELEGRAM_BOT_TOKEN  + TELEGRAM_CHAT_ID   send via a Telegram bot instead / as well
  SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASS, MAIL_TO   send by email (e.g. Gmail app password);
                      MAIL_TO can list several addresses separated by commas
  BOE_SOURCE          source to try first: adsblol (default) or adsbfi
  CALLMEBOT_PHONE + CALLMEBOT_APIKEY        WhatsApp via callmebot.com
  CALLMEBOT_FB_APIKEY                       Facebook Messenger via callmebot.com
  DISCORD_WEBHOOK_URL                       post to a Discord channel
  BOE_INTERVAL        seconds between checks (default 60)
  STATE_FILE          where --once keeps flight state between runs (default boe_state.json)

Run:  NTFY_TOPIC=my-secret-topic python3 monitor.py
      python3 monitor.py --once      # check one time and exit (used by GitHub Actions)
"""
import json, os, re, smtplib, sys, time, urllib.parse, urllib.request
from email.message import EmailMessage

SOURCES = {"adsblol": "https://api.adsb.lol/v2/callsign/",
           "adsbfi": "https://opendata.adsb.fi/api/v2/callsign/"}
# Try the chosen source first, then the other. (airplanes.live now needs an API key, so it is not used.)
ORDER = [os.environ.get("BOE_SOURCE") or "adsblol"] + [k for k in SOURCES if k != (os.environ.get("BOE_SOURCE") or "adsblol")]
INTERVAL = int(os.environ.get("BOE_INTERVAL", "60"))
LOST_S = 300      # unseen this long while airborne -> counted as out of view (logged, no alert)
GAP_S = 1.1       # stay under 1 request per second
UA = {"User-Agent": "boe-tracker/1.0"}

FLIGHTS = [{"n": n, "name": f"BOE{n:03d}", "variants": [f"BOE{n}", f"BOE0{n}", f"BOE00{n}"],
            "state": "unknown", "ac": None, "seen_at": 0.0, "trail": []} for n in range(1, 5)]


def log(msg):
    print(time.strftime("%Y-%m-%d %H:%M:%S"), msg, flush=True)


def fetch(callsign):
    """Return aircraft for a callsign from the first source that answers; that source is tried first next time."""
    errors = []
    for name in list(ORDER):
        req = urllib.request.Request(SOURCES[name] + urllib.parse.quote(callsign), headers=UA)
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                data = json.load(r)
            if ORDER[0] != name:
                log(f"using {name}")
                ORDER.remove(name)
                ORDER.insert(0, name)
            return data.get("ac") or data.get("aircraft") or []
        except Exception as e:
            errors.append(f"{name}: {e}")
            time.sleep(GAP_S)
    raise RuntimeError("; ".join(errors))


def pos(ac):
    if not ac:
        return None
    if ac.get("lat") is not None:
        return ac["lat"], ac["lon"]
    lp = ac.get("lastPosition")
    return (lp["lat"], lp["lon"]) if lp else None


def fmt_alt(a):
    return "–" if a is None else "ground" if a == "ground" else f"{round(a):,} ft"


def where(ac):
    p = pos(ac)
    return f"near {p[0]:.3f}, {p[1]:.3f} (https://www.google.com/maps?q={p[0]},{p[1]})" if p else "position unknown"


def track_link(ac):
    return f"https://globe.adsb.lol/?icao={ac['hex']}" if ac and ac.get("hex") else ""


def send(title, body, url=""):
    log(f"ALERT {title}: {body}")
    full = f"{body}\n{url}".strip()
    if repo := os.environ.get("GITHUB_REPOSITORY"):
        owner, name = repo.split("/")
        full += f"\n\nLive map: https://{owner.lower()}.github.io/{name}/"
    if topic := os.environ.get("NTFY_TOPIC"):
        try:
            h = {"Title": title, "Tags": "airplane", **UA, **({"Click": url} if url else {})}
            urllib.request.urlopen(urllib.request.Request(
                "https://ntfy.sh/" + urllib.parse.quote(topic), data=body.encode(), headers=h), timeout=20)
        except Exception as e:
            log(f"ntfy failed: {e}")
    if (tok := os.environ.get("TELEGRAM_BOT_TOKEN")) and (chat := os.environ.get("TELEGRAM_CHAT_ID")):
        try:
            data = urllib.parse.urlencode({"chat_id": chat, "text": f"{title}\n{full}"}).encode()
            urllib.request.urlopen(f"https://api.telegram.org/bot{tok}/sendMessage", data=data, timeout=20)
        except Exception as e:
            log(f"telegram failed: {e}")
    text = f"{title}\n{full}"
    if (key := os.environ.get("CALLMEBOT_APIKEY")) and (phone := os.environ.get("CALLMEBOT_PHONE")):
        try:
            q = urllib.parse.urlencode({"phone": phone, "apikey": key, "text": text})
            urllib.request.urlopen(urllib.request.Request(f"https://api.callmebot.com/whatsapp.php?{q}", headers=UA), timeout=30)
        except Exception as e:
            log(f"whatsapp failed: {e}")
    if key := os.environ.get("CALLMEBOT_FB_APIKEY"):
        try:
            q = urllib.parse.urlencode({"apikey": key, "text": text})
            urllib.request.urlopen(urllib.request.Request(f"https://api.callmebot.com/facebook/send.php?{q}", headers=UA), timeout=30)
        except Exception as e:
            log(f"messenger failed: {e}")
    if hook := os.environ.get("DISCORD_WEBHOOK_URL"):
        try:
            urllib.request.urlopen(urllib.request.Request(hook, data=json.dumps({"content": text}).encode(),
                                   headers={**UA, "Content-Type": "application/json"}), timeout=20)
        except Exception as e:
            log(f"discord failed: {e}")
    if os.environ.get("SMTP_HOST") and os.environ.get("MAIL_TO"):
        try:
            m = EmailMessage()
            m["Subject"], m["To"] = title, os.environ["MAIL_TO"]
            m["From"] = f"BOE flight alerts <{os.environ.get('SMTP_USER') or os.environ['MAIL_TO']}>"
            m.set_content(full)
            with smtplib.SMTP(os.environ["SMTP_HOST"], int(os.environ.get("SMTP_PORT") or "587"), timeout=30) as s:
                s.starttls()
                if os.environ.get("SMTP_USER"):
                    s.login(os.environ["SMTP_USER"], os.environ["SMTP_PASS"])
                s.send_message(m)
        except Exception as e:
            log(f"email failed: {e}")


def update(f, ac, now):
    cur = "absent" if not ac else "ground" if ac.get("alt_baro") == "ground" else "air"
    prev = f["state"]
    if ac:
        f["ac"], f["seen_at"] = ac, now - float(ac.get("seen") or 0)
    p = pos(ac)
    if cur == "air" and p:
        if prev in ("ground", "absent"):
            f["trail"] = []          # new flight: start a fresh path
        if not f["trail"] or f["trail"][-1] != [p[0], p[1]]:
            f["trail"] = (f["trail"] + [[p[0], p[1]]])[-500:]
    if prev == "unknown":
        f["state"] = cur
        if cur != "absent":
            log(f"{f['name']} is {'flying' if cur == 'air' else 'on the ground'} {where(ac)}")
        return
    if cur == prev or (cur == "absent" and prev == "air" and now - f["seen_at"] < LOST_S):
        return
    last = f["ac"] or {}
    tag = f["name"] + (f" ({last['r']})" if last.get("r") else "")
    if cur == "air":
        alt = ac.get("alt_baro")
        low = isinstance(alt, (int, float)) and alt < 5000
        send(f"{tag} took off" if prev == "ground" or low else f"{tag} is flying",
             f"{'Departed' if prev == 'ground' else 'Now airborne'} at {fmt_alt(alt)}, {where(ac)}", track_link(ac))
    elif cur == "ground" and prev == "air":
        send(f"{tag} landed", f"On the ground {where(ac)}", track_link(ac))
    elif cur == "absent" and prev == "air":
        alt = last.get("alt_baro")
        low = isinstance(alt, (int, float)) and alt < 3000
        # out of view: no alert, only confirmed events (seen taking off, seen on the ground) are sent
        log(f"{f['name']} out of view, last seen at {fmt_alt(alt)}" + (" (low)" if low else ""))
    elif cur == "ground":
        log(f"{f['name']} seen on the ground {where(ac)}")
    f["state"] = cur


def poll_once():
    ok = 0
    for f in FLIGHTS:
        pat = re.compile(rf"^BOE0*{f['n']}$")
        best = None
        for v in f["variants"]:
            try:
                for ac in fetch(v):
                    if pat.match((ac.get("flight") or "").strip()) and (best is None or (ac.get("seen") or 0) < (best.get("seen") or 0)):
                        best = ac
                ok += 1
            except Exception as e:
                log(f"fetch {v} failed: {e}")
            time.sleep(GAP_S)
        if ok:
            update(f, best, time.time())
    return ok


STATE_FILE = os.environ.get("STATE_FILE", "boe_state.json")
KEEP = ("state", "ac", "seen_at", "trail")


def load_state():
    try:
        with open(STATE_FILE) as fh:
            saved = json.load(fh)
        for f in FLIGHTS:
            rec = saved.get(f["name"]) or saved.get(f"BOE{f['n']:02d}", {})  # older runs used BOE01-style names
            f.update({k: v for k, v in rec.items() if k in KEEP})
    except (OSError, ValueError):
        pass


def save_state():
    with open(STATE_FILE, "w") as fh:
        json.dump({"_updated": time.time(), **{f["name"]: {k: f[k] for k in KEEP} for f in FLIGHTS}}, fh)


def main():
    if not any(os.environ.get(k) for k in ("NTFY_TOPIC", "TELEGRAM_BOT_TOKEN", "SMTP_HOST", "CALLMEBOT_APIKEY",
                                           "CALLMEBOT_FB_APIKEY", "DISCORD_WEBHOOK_URL")):
        log("No alert channel configured: alerts will only be printed here.")
    if "--test" in sys.argv:
        send("BOE tracker test", "Alerts are working.")
        return
    if "--once" in sys.argv:
        load_state()
        if not poll_once():
            log("No data this round (source unreachable).")
        save_state()
        return
    log(f"Watching BOE001-BOE004 via {', '.join(ORDER)} every {INTERVAL}s")
    while True:
        if not poll_once():
            log("No data this round (source unreachable); retrying.")
        time.sleep(INTERVAL)


if __name__ == "__main__":
    main()
