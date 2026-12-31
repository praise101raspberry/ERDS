import hashlib

from passlib.context import CryptContext
from passlib.exc import UnknownHashError

# Configure password hashing
pwd_context = CryptContext(
    schemes=["bcrypt"],
    deprecated="auto"
)


def hash_password(password: str) -> str:
    """Hash a plain text password."""
    return pwd_context.hash(password)


def password_mark(hashed_password: str) -> str:
    """Goes in each token. Changes with the password, which ends older logins."""
    return hashlib.sha256(hashed_password.encode()).hexdigest()[:16]


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a plain password against its hash."""
    try:
        return pwd_context.verify(plain_password, hashed_password)
    except UnknownHashError:
        # Not a valid hash, e.g. an account disabled until its password is reset
        return False