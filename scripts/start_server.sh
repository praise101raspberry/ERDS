#!/bin/sh
# Starts the server in Docker, after bringing the database up to date.
set -e

alembic upgrade head

# One worker: live connections and failed logins are kept in memory.
# Only Caddy can reach this port from outside, so its forwarded headers are trusted.
exec uvicorn app.main:app --host 0.0.0.0 --port 8000 \
    --workers 1 --proxy-headers --forwarded-allow-ips "*"
