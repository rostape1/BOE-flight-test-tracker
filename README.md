# BOE flight tracker

Tracks Boeing test callsigns BOE001–BOE004 (also matched if shown as BOE1 or BOE01) using free public ADS-B data
from adsb.lol (adsb.fi as backup). The map shows what the GitHub watcher saved: these sources do not allow web pages to read them directly.

## Hosting on GitHub (nothing runs on your computer)
1. Put these files in a **public** GitHub repository (Pages and unlimited Actions minutes are free for public repos).
2. **Map:** Settings → Pages → Source: *GitHub Actions*. The "Publish map" workflow puts it at
   `https://<your-user>.github.io/<repo>/`.
3. **Alerts:** Settings → Secrets and variables → Actions → *New repository secret*, add the ones for your channel(s)
   (names below). Secrets stay private even in a public repo.
4. Actions tab → "Watch BOE flights" → *Run workflow* with "Send test alert" ticked to check delivery.

The watcher then runs every 5 minutes. GitHub often starts scheduled runs a few minutes late, so an alert can
arrive 5–15 minutes after the event. GitHub pauses schedules in repos with no activity for 60 days; re-enable in the Actions tab.

| Channel | Secrets | Setup |
|---|---|---|
| Phone push (ntfy) | `NTFY_TOPIC` | Install the ntfy app, subscribe to a hard-to-guess topic |
| WhatsApp | `CALLMEBOT_PHONE`, `CALLMEBOT_APIKEY` | Get a free key at callmebot.com (WhatsApp section) |
| Facebook Messenger | `CALLMEBOT_FB_APIKEY` | Get a free key at callmebot.com (Facebook Messenger section) |
| Telegram | `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` | Create a bot with @BotFather |
| Discord | `DISCORD_WEBHOOK_URL` | Channel settings → Integrations → Webhooks |
| Email | `SMTP_HOST`, `SMTP_USER`, `SMTP_PASS`, `MAIL_TO` (optional `SMTP_PORT`, default 587) | Gmail: smtp.gmail.com + an App Password. `MAIL_TO` can list several addresses separated by commas |

## 1. Live map — `index.html`
Open it in a browser. For browser notifications, serve it from localhost instead of double-clicking:

    cd boe-tracker && python3 -m http.server 8000   # then open http://localhost:8000

Click a flight to zoom to it. Alerts fire only while the page is open.

## 2. Alerts when the page is closed — `monitor.py`
Run this on any always-on machine (PC, Raspberry Pi, small cloud VM). No packages needed.

Easiest: phone push with **ntfy** (free, no account):
1. Install the ntfy app (iOS/Android) and subscribe to a hard-to-guess topic, e.g. `boe-alerts-7f3k2`.
2. `NTFY_TOPIC=boe-alerts-7f3k2 python3 monitor.py --test` (sends a test message)
3. `NTFY_TOPIC=boe-alerts-7f3k2 nohup python3 monitor.py > boe.log 2>&1 &`

Other channels (can be combined):
- Telegram: `TELEGRAM_BOT_TOKEN=… TELEGRAM_CHAT_ID=…`
- Email: `SMTP_HOST=smtp.gmail.com SMTP_USER=you@gmail.com SMTP_PASS=<app password> MAIL_TO=you@gmail.com`

Options: `BOE_SOURCE=adsblol`, `BOE_INTERVAL=60` (seconds).

## Alerts
- **took off**: on the ground, then airborne (or first seen airborne below 5,000 ft)
- **is flying**: first seen airborne at altitude (it took off somewhere without receiver coverage)
- **landed**: airborne, then on the ground
- **probably landed / signal lost**: no signal for 5 min (below 3,000 ft means probably landed)

Nothing is sent for planes that are already flying when you start the tracker; they are only logged.
