<img src="desktop/images/logo.svg" alt="" width="96">

# Siyeza – Emergency Response and Dispatch System

*Siyeza* means "we are coming" in isiZulu. The code still uses the project's first name, ERDS, in places.

## Overview

Siyeza is a Computer-Aided Dispatch (CAD) system designed to support emergency response services such as Police, Emergency Medical Services (EMS), and Fire Departments.

The system enables emergency call handling, incident management, vehicle dispatch, responder tracking, and real-time monitoring.

Siyeza is in active development, using Agile (Scrum) principles.

---

## Screenshots

All people, addresses and incidents shown are made up.

**Dashboard:** what needs attention now, with a live map. Double-click an incident to dispatch units.

![Dashboard with incident counts, the most urgent incidents and a live map](docs/screenshots/dashboard.png)

**Dispatching:** the most urgent incidents come first, next to the units that are free.

![Dispatch page with open incidents, available units and active units](docs/screenshots/dispatch.png)

**Live map:** incidents are coloured by priority, and vehicles move as their crews share their location.

![Map of Pretoria with incidents and vehicles](docs/screenshots/map.png)

**Response time reports:** by priority, type and vehicle, with CSV export.

![Reports page with average response times by priority](docs/screenshots/reports.png)

**Responder app:** runs in the browser of the crew's phone.

<img src="docs/screenshots/phone.png" alt="Phone app showing an assigned incident with status buttons" width="300">

---

## Current Status

🚧 In Development

### Completed

- FastAPI Backend
- PostgreSQL Database
- SQLAlchemy ORM
- User Model with Roles (admin, dispatcher, responder)
- User Authentication (JWT)
- Incident Management
- Vehicles and Responders
- Dispatch Engine
- OpenStreetMap Integration
- Vehicle Tracking with Live Updates (WebSockets)
- Dashboard, Response Time Reports and CSV Export
- Account Management
- Responder Web App for Phones
- Subscriber Web App with a Panic Button
- Docker Setup with HTTPS
- Database Migrations (Alembic)
- REST API Foundation
- PyQt6 Dispatcher Console
- Swagger Documentation
- Git & GitHub Integration

### Planned Features

- Native Responder App, to share locations while the phone is locked

---

## Technology Stack

Backend
- Python
- FastAPI
- SQLAlchemy
- PostgreSQL
- Pydantic
- WebSockets

Desktop
- PyQt6
- Leaflet and OpenStreetMap

Development
- Git
- GitHub
- Jira
- VS Code

Deployment
- Docker
- Caddy

---

## Getting Started

Run these from the `backend` folder, with the virtual environment active.

1. Install the dependencies: `pip install -r requirements.txt`
2. Copy `.env.example` to `.env`, then fill in `DATABASE_URL` and `SECRET_KEY`

3. Create or update the database tables: `alembic upgrade head`
4. Create the admin account: `python -m scripts.create_admin`
5. Start the server: `uvicorn app.main:app --reload`
6. In a second terminal, start the dispatcher console: `python desktop/dispatcher.py`

If your database was created before migrations were added, run `alembic stamp 0001` once before step 3.

Admins manage the other accounts on the Settings page of the dispatcher console.

Run the tests with `python -m pytest`. They use a temporary database, never the one in `.env`.

### How to use it

[How to use Siyeza](docs/how-to-use.md) explains the app for clients, guards, operators and admins.

### Demo

`python -m scripts.demo` opens the console with a made-up security company: a month of history, vehicles that move, and new callouts to dispatch. It uses its own temporary database, which is deleted when you close the window, and never the one in `.env`. Add `--phone` to try the guard's and client's apps on a phone on the same Wi-Fi.

### Roles

| Role | Access |
|---|---|
| admin | Everything, including managing accounts |
| dispatcher | Dispatcher console, incidents, vehicles, responders, dispatching, map and tracker |
| responder | Responder app: their own incident, its status, and the location of their vehicle |
| subscriber | Subscriber app: sending an alert, and following their own alert |

### Responder app

Responders open `/app/` on the server in their phone's browser, and can add it to their home screen. It shows the incident their vehicle is assigned to, lets them update its status, and shares their location.

- First give the responder a login on the Settings page, then choose it under "Login account" on the Responders page.
- Phones only allow location sharing over HTTPS, so use the Docker setup below. `http://localhost:8000/app/` also works, but only on the same computer as the server.
- Sharing stops when the phone is locked or the app is in the background. The app keeps the screen on while sharing.
- The navigation button opens Google Maps, which then receives the incident's position.
- A login lasts up to 12 hours while the app is open.
- If a phone is lost, reset the responder's password on the Settings page. This ends their logins on every device.

### Subscriber app

Clients open `/help/` on the server, log in once, and hold a button to send an alert. It becomes an ordinary incident, marked "(app)", with their details filled in.

- Give the client a login with the role subscriber on the Settings page, then add them on the Subscribers page.
- Set `CONTROL_ROOM_PHONE` in `.env` to your control room's number. The app shows it as a call button.
- Phones only share their location over HTTPS. Without it, the alert uses the saved address and says so.
- A cancelled alert stays open until a dispatcher closes it, because someone could be forced to cancel.
- It is a web app: it needs internet, and cannot work while the phone is locked.

### Running with Docker

This starts PostgreSQL, the server, and Caddy for HTTPS. Its database is separate from the one in `DATABASE_URL`.

1. In `.env`, fill in `SECRET_KEY` and `POSTGRES_PASSWORD`, and set `ERDS_ADDRESS` to your domain name.
2. Point the domain at the server, and open ports 80 and 443. Caddy then gets a certificate by itself.
3. Start everything: `docker compose up --build --detach --wait`
4. Create the admin account: `docker compose exec api python -m scripts.create_admin`
5. Log in to the dispatcher console with the server address `https://<your domain>`. On the server itself, `http://localhost:8000` works too.

Without a domain, leave `ERDS_ADDRESS` as `localhost` to try it on one computer. The browser will warn about the certificate, because Caddy signs it itself.

A computer that only runs the dispatcher console needs just `pip install -r desktop/requirements.txt`.

The `backup` service backs up the database every day into `backups/`, and test restores each one. `sudo scripts/server/restore.sh backups/<file>` goes back to a backup.

To put Siyeza on a server, follow [Going live](docs/go-live.md). `scripts/server/setup.sh` does most of the work.

### How dispatching works

- A unit moves forward through Assigned, En Route, On Scene and Cleared. Steps can be skipped, but not reversed.
- A vehicle can only be at one incident at a time.
- While units are active, the incident takes the status of the most advanced one.
- If every unit is called off before arriving, the incident goes back to New.
- After the last unit leaves the scene, a dispatcher closes the incident. Closing it clears any remaining units.

### Map and live tracking

- Dispatchers set an incident's location by clicking the map, or with "Find address".
- "Find address" sends the address, and nothing else, to OpenStreetMap's public lookup service. Set `GEOCODER_URL` in `.env` to use your own Nominatim server, or set it to nothing to switch the lookup off. `GEOCODER_COUNTRY` limits results to a country (default `za`).
- The map only shows open incidents that have a location.
- A vehicle's position comes from a responder who is on duty in it. Choose their login under "Login account" on the Responders page, and have their phone post to `/tracker/location`.
- To try tracking without a phone, run `python -m scripts.simulate_gps <responder username>`.
- Changes reach every open console through a WebSocket. Run the server with a single worker, as connections are kept in memory.

### Reports

- Times start when the call is logged. Time to dispatch ends when the first unit is assigned, and response time ends when the first unit arrives.
- Incidents without a recorded time are left out of the averages.
- The CSV export leaves out the caller's name and phone number.

---

## Project Structure

backend/
├── app/            API
├── desktop/        PyQt6 dispatcher console
├── mobile/         Responder web app
├── subscriber/     Subscriber web app
├── migrations/     Database migrations
├── scripts/
├── tests/
├── requirements.txt
└── README.md

---

## Author

**Dev Praise**, Founder and Developer of Siyeza
