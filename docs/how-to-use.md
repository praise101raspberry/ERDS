# How to use Siyeza

- [Clients: asking for help](#clients-asking-for-help)
- [Guards: answering a callout](#guards-answering-a-callout)
- [Operators: running the control room](#operators-running-the-control-room)
- [Admins: adding people](#admins-adding-people)
- [Trying it out with the demo](#trying-it-out-with-the-demo)

## Clients: asking for help

**Set it up before you need it**

1. Open the address your security company gave you. It ends in `/help/`.
2. Log in with the username and password they gave you. You stay logged in.
3. Check that the address at the top is right. If not, tell your security company.
4. Tap **Allow location**, so guards can find you when you are not at home.
5. Add the page to your home screen:
   - **Android (Chrome):** menu ⋮, then **Add to Home screen**.
   - **iPhone (Safari):** the Share button, then **Add to Home Screen**.

**In an emergency**

1. Open Siyeza and **hold HELP for 2 seconds**. For something specific, hold **Medical**, **Fire** or **Suspicious activity** instead.
2. Wait for **"The control room has your alert"**. If you see **NOT SENT YET**, the app keeps trying, but phone if you can.
3. Keep the app open. It tells you when a vehicle is on its way, how far it is, and when it arrives.

**If it was a mistake**, tap **I am safe: cancel the alert**. The control room may still phone you or send someone, to be sure you are safe.

**It does not work** without internet, or while your phone is locked. If nobody answers, phone the control room or 112.

## Guards: answering a callout

1. Open the address that ends in `/app/` and log in at the start of your shift.
2. Tap **Share my location**, and keep the screen on.
3. When you are sent somewhere, your phone sounds and shows the address, notes and a navigation button.
4. Tap **En Route** when you leave and **On Scene** when you arrive.
5. Tap **Clear from incident** when you are finished.

## Operators: running the control room

1. **Listen for the alarm.** When a critical incident is waiting for a unit, a red banner appears on every page and the alarm sounds until somebody responds.
   - **Dispatch now** opens the incident that has waited longest.
   - **Silence** stops the sound, but the banner stays until a unit is sent. A new critical incident sounds the alarm again.
   - At the start of every shift, press **Test the alarm sound** on the Settings page.
2. **Double-click an incident** on the Dashboard to open it for dispatching.
3. **Choose one or more free vehicles**, then press **Dispatch selected units**.
4. **Follow it on the map.** Guards update their own status. If one cannot, set it for them on the Dispatch page.
5. **Close the incident** on the Incidents page once the guards have left: double-click it and set the status to Closed.

For a phone call, press **New Incident** on the Incidents page.

**Alerts from clients** are marked:

| You see | What to do |
|---|---|
| Panic Button **(app)** | Send a vehicle. Open the incident to read the access notes, and how certain the position is |
| Panic Button **(cancelled in app)** | Phone the client before you close it. Someone could be forced to cancel |

## Admins: adding people

**A client**

1. **Settings > New account:** choose the role **subscriber**.
2. **Subscribers > New Subscriber:** fill in their details, set their home on the map, add access notes such as a gate code, and choose their login account.
3. Give them the address ending in `/help/`, their username and their password.

**A guard**

1. **Settings > New account:** choose the role **responder**.
2. **Responders > New Responder:** choose their vehicle and login account.

**A lost phone:** reset that person's password in Settings. This logs them out everywhere.

**A client who leaves:** double-click them on the Subscribers page and untick **Can send alerts**.

## Trying it out with the demo

Everything in the demo is made up, and nothing touches your real data.

1. Connect your computer and phone to the same Wi-Fi.
2. In a terminal, from the `backend` folder: `venv/bin/python -m scripts.demo --phone`
3. On your phone, open the **Client's phone** address that the terminal shows, including `https://`. The phone warns that the connection is not private, because your computer made the certificate itself. For this demo, continue: **Advanced > Proceed** on Android, or **Show Details > visit this website** on an iPhone.
4. Log in with the username and password shown, and tap **Allow location**.
5. Hold **HELP** for 2 seconds. The alert appears in the console, marked **(app)**.
6. In the console, double-click it, choose a vehicle and dispatch it. Watch your phone.

Your phone's real position goes to your own computer only, and is deleted when you close the demo. The map in the console zooms out by itself if you are outside Pretoria.

**Never** tell clients to continue past such a warning. A real server has a proper certificate, so there it would mean that something is wrong.

If the page does not open, a firewall may be blocking it. On Ubuntu, check with `sudo ufw status`.
