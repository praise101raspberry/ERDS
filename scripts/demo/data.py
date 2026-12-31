"""Made-up people, places and callouts for the demo."""

import random
from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from app.models.fleet import Assignment, Responder, Vehicle
from app.models.incident import Incident
from app.models.subscriber import Subscriber
from app.models.user import User

OPERATOR = "operator"

# Its status is left alone, so the person showing the demo can use its phone app
GUARD = "guard"
GUARD_VEHICLE = "BRAVO-2"

# Uses the subscriber app
CLIENT = "client"
PHONE_USERS = {GUARD, CLIENT}

# Everything stays within what the small map on the Dashboard shows
BASE = (-25.7500, 28.2330)
HISTORY_DAYS = 30

SECURITY, EMS = "Armed Response", "EMS"

# Call sign: service, crew, login, start position
UNITS = {
    "ALPHA-1": (SECURITY, ["Sample Guard A", "Sample Guard B"], "alpha1", (-25.7455, 28.2300)),
    "ALPHA-2": (SECURITY, ["Sample Guard C"], "alpha2", (-25.7620, 28.2180)),
    "ALPHA-3": (SECURITY, ["Sample Guard D"], "alpha3", (-25.7650, 28.2400)),
    "BRAVO-1": (SECURITY, ["Sample Guard E"], "bravo1", (-25.7360, 28.2330)),
    GUARD_VEHICLE: (SECURITY, ["Sample Guard F"], GUARD, (-25.7560, 28.2530)),
    "MEDIC-1": (EMS, ["Sample Medic A"], "medic1", (-25.7440, 28.2140)),
}

# Type, priority, caller, address, description, position
CALLOUTS = [
    ("Panic Button", "Critical", "Acacia Estate, unit 14", "14 Sample Close, Menlo Park",
     "Panic button pressed. No answer when called back.", (-25.7715, 28.2545)),
    ("Alarm Activation", "High", "Jacaranda Offices", "3 Sample Road, Hatfield",
     "Back door sensor, then movement in the storeroom.", (-25.7495, 28.2380)),
    ("Suspicious Activity", "Medium", "Marula Heights gate", "27 Sample Avenue, New Muckleneuk",
     "Two people trying car doors in the visitors' parking.", (-25.7670, 28.2290)),
    ("Medical", "High", "Baobab Retirement Village", "8 Sample Lane, Lynnwood",
     "Resident has fallen. Guard at the gate will show the way.", (-25.7620, 28.2620)),
    ("Alarm Activation", "Low", "Protea Primary School", "51 Sample Street, Hillcrest",
     "Low battery signal and a perimeter alarm. School is closed.", (-25.7600, 28.2420)),
    ("Crime", "Critical", "Karoo Filling Station", "2 Sample Drive, Rietondale",
     "Armed robbery in progress. Police have been called.", (-25.7320, 28.2170)),
    ("Suspicious Activity", "Medium", "Fynbos Shopping Centre", "90 Sample Way, Sunnyside",
     "Vehicle without number plates circling the parking area.", (-25.7570, 28.2110)),
    ("Panic Button", "Critical", "Private house", "6 Sample Crescent, Colbyn",
     "Client reports someone in the garden.", (-25.7400, 28.2450)),
]

# How the first callouts stand when the demo opens: their status and unit
OPENING = [("En Route", "ALPHA-3"), ("On Scene", "ALPHA-1"), ("New", None)]

# Average seconds until a unit is sent, and until it then arrives
SPEED = {"Critical": (35, 290), "High": (55, 410), "Medium": (100, 560), "Low": (160, 760)}


def add_incident(db: Session, callout: tuple, created_at: datetime, status: str):
    kind, priority, caller, address, description, (latitude, longitude) = callout

    incident = Incident(
        incident_number=f"DEMO-{db.query(Incident).count()}",
        incident_type=kind,
        priority=priority,
        caller_name=caller,
        caller_phone="",
        address=address,
        description=description,
        latitude=latitude,
        longitude=longitude,
        status=status,
        created_at=created_at,
    )
    db.add(incident)
    db.flush()
    incident.incident_number = f"INC-{created_at:%Y%m%d}-{incident.id:06d}"

    return incident


def add_history(db: Session, vehicles: dict, now: datetime) -> None:
    """A month of finished callouts, so the reports have something to show."""

    # The same numbers every time, so they can be prepared for
    chance = random.Random(7)
    created_at = now - timedelta(days=HISTORY_DAYS - 1)

    while created_at < now - timedelta(hours=4):
        callout = chance.choice(CALLOUTS)
        sent_after, arrived_after = SPEED[callout[1]]
        incident = add_incident(db, callout, created_at, "Closed")

        assigned_at = created_at + timedelta(seconds=sent_after * chance.uniform(0.5, 1.6))
        on_scene_at = assigned_at + timedelta(
            seconds=arrived_after * chance.uniform(0.6, 1.5)
        )
        call_sign = (
            "MEDIC-1" if callout[0] == "Medical"
            else chance.choice([c for c in UNITS if c != "MEDIC-1"])
        )
        db.add(Assignment(
            incident_id=incident.id,
            vehicle_id=vehicles[call_sign].id,
            status="Cleared",
            assigned_by=OPERATOR,
            assigned_at=assigned_at,
            en_route_at=assigned_at + timedelta(seconds=20),
            on_scene_at=on_scene_at,
            cleared_at=on_scene_at + timedelta(minutes=chance.randint(8, 35)),
        ))
        created_at += timedelta(hours=chance.uniform(1.5, 6))


def seed(
    db: Session, now: datetime, password_hash: str, phone_password_hash: str
) -> None:
    def add_user(username, role):
        user = User(
            username=username,
            email=f"{username}@example.com",
            hashed_password=(
                phone_password_hash if username in PHONE_USERS else password_hash
            ),
            role=role,
        )
        db.add(user)
        db.flush()
        return user

    # An admin, so that the Settings page can be shown too
    add_user(OPERATOR, "admin")
    vehicles = {}

    for call_sign, (service, crew, login, position) in UNITS.items():
        vehicle = vehicles[call_sign] = Vehicle(
            call_sign=call_sign,
            service=service,
            latitude=position[0],
            longitude=position[1],
            located_at=now,
        )
        db.add(vehicle)
        db.flush()

        for number, name in enumerate(crew):
            db.add(Responder(
                full_name=name,
                phone="",
                service=service,
                vehicle_id=vehicle.id,
                user_id=add_user(login, "responder").id if number == 0 else None,
            ))

    db.add(Subscriber(
        full_name="Sample Client",
        phone="Demo",
        address="40 Sample Street, Hillcrest",
        latitude=-25.7575,
        longitude=28.2430,
        notes="Gate code 1234. Friendly dog.",
        user_id=add_user(CLIENT, "subscriber").id,
    ))
    db.add(Vehicle(call_sign="ALPHA-4", service=SECURITY, in_service=False))
    add_history(db, vehicles, now)

    for number, (status, call_sign) in enumerate(OPENING):
        created_at = now - timedelta(minutes=9 - 3 * number)
        incident = add_incident(db, CALLOUTS[number], created_at, status)

        if call_sign is None:
            continue

        vehicle = vehicles[call_sign]
        assignment = Assignment(
            incident_id=incident.id,
            vehicle_id=vehicle.id,
            status=status,
            assigned_by=OPERATOR,
            assigned_at=created_at + timedelta(seconds=40),
            en_route_at=created_at + timedelta(seconds=60),
        )
        db.add(assignment)

        if status == "On Scene":
            assignment.on_scene_at = created_at + timedelta(minutes=5)
            vehicle.latitude = incident.latitude
            vehicle.longitude = incident.longitude

    db.commit()
