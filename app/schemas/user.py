from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, EmailStr, Field

from app.models.user import Role


def check_password_bytes(password: str) -> str:
    # bcrypt ignores everything after 72 bytes
    if len(password.encode("utf-8")) > 72:
        raise ValueError("Password must be at most 72 bytes")

    return password


Password = Annotated[str, Field(min_length=8), AfterValidator(check_password_bytes)]


class UserCreate(BaseModel):
    username: str = Field(min_length=1, max_length=50)
    email: EmailStr = Field(max_length=255)
    password: Password
    role: Role = Role.RESPONDER


class PasswordReset(BaseModel):
    password: Password


class PasswordChange(BaseModel):
    current_password: str
    new_password: Password


class RoleChange(BaseModel):
    role: Role


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    # Plain str: stored addresses such as admin@erds.local fail EmailStr
    email: str
    role: str
