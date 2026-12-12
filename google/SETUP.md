# Google Apps Script setup (about 10 minutes, easiest on a computer)

This runs the flight checks every minute in your own Google account and emails the family from your Gmail.

1. Go to https://script.google.com and click **New project**. Rename it (top left) to `BOE flight alerts`.
2. Delete everything in the editor. Open
   https://raw.githubusercontent.com/rostape1/BOE-flight-test-tracker/main/google/Code.gs ,
   select all, copy, and paste it into the editor.
3. Near the top, replace `'you@example.com'` with the family's emails, each in quotes, separated by commas:
   `MAIL_TO: ['mum@yahoo.com', 'dad@hotmail.com', 'me@gmail.com'],`
4. Click the **Save** icon.
5. In the function dropdown next to **Run**, choose **setup**, then click **Run**.
   - Google asks for permission: **Review permissions** → choose your account.
   - It warns "Google hasn't verified this app". This is your own script, so click **Advanced** →
     **Go to BOE flight alerts (unsafe)** → **Allow**. It asks to: connect to external services
     (flight data), send email as you, and run on a timer.
   - The log at the bottom should end with "Set up: checking every minute", and everyone gets a test email.
6. Publish the positions for the map: **Deploy** → **New deployment** → gear icon → **Web app**.
   Set **Execute as: Me** and **Who has access: Anyone**, then **Deploy**.
   Copy the **Web app URL** (ends in `/exec`) and send it to Claude, who will connect the map to it.
   (It only shares flight positions, never emails.)

To pause alerts: choose **stop** in the dropdown and click **Run**. Run **setup** again to restart.
