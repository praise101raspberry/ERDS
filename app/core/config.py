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
