from datetime import datetime, timedelta, timezone

from jose import jwt

from app.auth.jwt_handler import create_access_token, verify_access_token
from app.core.config import SECRET_KEY


def make_token(key, expires_in):
    expires = datetime.now(timezone.utc) + timedelta(minutes=expires_in)
    return jwt.encode({"sub": "admin", "exp": expires}, key, algorithm="HS256")


def test_token_round_trip():
    assert verify_access_token(create_access_token({"sub": "admin"}))["sub"] == "admin"


def test_token_signed_with_the_old_hardcoded_key_is_rejected():
    assert verify_access_token(make_token("ERDS_SUPER_SECRET_KEY_CHANGE_ME", 5)) is None


def test_expired_token_is_rejected():
    assert verify_access_token(make_token(SECRET_KEY, 5)) is not None
    assert verify_access_token(make_token(SECRET_KEY, -5)) is None
