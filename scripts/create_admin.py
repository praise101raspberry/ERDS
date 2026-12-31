"""Create the admin account, or reset its password if it already exists.

Run from the backend folder: python -m scripts.create_admin
"""

import sys
from getpass import getpass

from pydantic import TypeAdapter, ValidationError

from app.auth.security import hash_password
from app.database.database import SessionLocal
from app.models.user import Role, User
from app.schemas.user import Password


def main():
    username = input("Admin username [admin]: ").strip() or "admin"

    with SessionLocal() as db:
        user = db.query(User).filter(User.username == username).first()

        if user:
            print(f"'{username}' exists: this resets its password and makes it an admin.")
            if input("Continue? [y/N]: ").strip().lower() != "y":
                sys.exit("Nothing changed.")

        password = getpass("New password (at least 8 characters): ")

        try:
            TypeAdapter(Password).validate_python(password)
        except ValidationError as error:
            sys.exit(error.errors()[0]["msg"])

        if getpass("Repeat password: ") != password:
            sys.exit("Passwords do not match.")

        if user is None:
            user = User(username=username, email=f"{username}@erds.local")
            db.add(user)

        user.hashed_password = hash_password(password)
        user.role = Role.ADMIN.value
        db.commit()

    print(f"Admin '{username}' is ready.")


if __name__ == "__main__":
    main()
