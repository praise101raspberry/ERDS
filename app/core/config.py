import os
from pathlib import Path

from dotenv import load_dotenv

# backend directory
BASE_DIR = Path(__file__).resolve().parents[2]

# Real environment variables take precedence over .env
load_dotenv(BASE_DIR / ".env")

MIN_SECRET_KEY_LENGTH = 32

DATABASE_URL = os.getenv("DATABASE_URL")

if not DATABASE_URL:
    raise RuntimeError("DATABASE_URL not found in .env")

SECRET_KEY = os.getenv("SECRET_KEY", "")

if len(SECRET_KEY) < MIN_SECRET_KEY_LENGTH:
    raise RuntimeError(
        f"SECRET_KEY in .env must be at least {MIN_SECRET_KEY_LENGTH} characters. "
        'Generate one with: python -c "import secrets; print(secrets.token_hex(32))"'
    )

# Address lookup. Only used when a dispatcher presses "Find address", and only the
# address is sent. Set GEOCODER_URL to your own Nominatim server to keep addresses
# in house, or to nothing to switch the lookup off.
GEOCODER_URL = os.getenv(
    "GEOCODER_URL", "https://nominatim.openstreetmap.org/search"
)
GEOCODER_COUNTRY = os.getenv("GEOCODER_COUNTRY", "za")

# The number subscribers can call from their app. 112 works on every cellphone in
# South Africa. Set it to nothing to leave the button out.
CONTROL_ROOM_PHONE = os.getenv("CONTROL_ROOM_PHONE", "112")
