# ERDS – Emergency Response and Dispatch System

## Overview

ERDS is a Computer-Aided Dispatch (CAD) system designed to support emergency response services such as Police, Emergency Medical Services (EMS), and Fire Departments.

The system enables emergency call handling, incident management, vehicle dispatch, responder tracking, and real-time monitoring.

This project is being developed as both a portfolio project and a large-scale software engineering project using Agile (Scrum) principles.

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
- Database Migrations (Alembic)
- REST API Foundation
- PyQt6 Dispatcher Console
- Swagger Documentation
- Git & GitHub Integration

### Planned Features

- Mobile Responder Application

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

Future
- Docker

---

## Getting Started

Run these from the `backend` folder, with the virtual environment active.

1. Install the dependencies: `pip install -r requirements.txt`
2. Create a `.env` file with your PostgreSQL address and a random secret key:

   ```
   DATABASE_URL=postgresql://user:password@localhost:5432/erds
   SECRET_KEY=<output of: python -c "import secrets; print(secrets.token_hex(32))">
   ```

3. Create or update the database tables: `alembic upgrade head`
4. Create the admin account: `python -m scripts.create_admin`
5. Start the server: `uvicorn app.main:app --reload`
6. In a second terminal, start the dispatcher console: `python desktop/dispatcher.py`

If your database was created before migrations were added, run `alembic stamp 0001` once before step 3.

Admins manage the other accounts on the Settings page of the dispatcher console.

Run the tests with `python -m pytest`. They use a temporary database, never the one in `.env`.

### Roles

| Role | Access |
|---|---|
| admin | Everything, including managing accounts |
| dispatcher | Dispatcher console, incidents, vehicles, responders, dispatching, map and tracker |
| responder | Can log in and send the location of their vehicle |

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
- A vehicle's position comes from a responder who is on duty in it. Enter their username under "Login account" on the Responders page, and have their phone post to `/tracker/location`.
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
├── migrations/     Database migrations
├── scripts/
├── tests/
├── requirements.txt
└── README.md

---

## Author

Dev Praise

Electrical Engineering Student

Emergency Response & Dispatch System Developer