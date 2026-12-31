import re

from pydantic import BaseModel, EmailStr, Field, field_validator


class UserCreate(BaseModel):
    name: str = Field(min_length=1, max_length=50)
    email: EmailStr
    password: str = Field(min_length=1, max_length=10)


class UserUpdate(BaseModel):
    name: str | None = Field(default=None, max_length=50)
    email: EmailStr | None = None
    password: str | None = Field(default=None, min_length=1, max_length=10)


class ProfileUpdate(BaseModel):
    name: str | None = Field(default=None, max_length=50)
    email: str | None = None

    @field_validator("name")
    @classmethod
    def validate_name(cls, value):
        if value is not None and not re.fullmatch(
            r"[A-Za-z]+(?: [A-Za-z]+)*", value
        ):
            raise ValueError("Name must contain alphabets only")

        return value


class ChangePassword(BaseModel):
    old_password: str
    new_password: str = Field(min_length=1, max_length=10)


class PostCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: str = Field(min_length=1, max_length=2000)
