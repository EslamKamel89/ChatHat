from pydantic import BaseModel, EmailStr, Field, SecretStr, field_validator


class Credentials(BaseModel):
    email: EmailStr
    password: SecretStr

    @field_validator("password")
    @classmethod
    def check_password_size(cls, value: SecretStr):
        if not 1 <= len(value.get_secret_value()) <= 256:
            raise ValueError("Invalid password length")
        return value


class Registration(Credentials):
    organization_name: str = Field(min_length=1, max_length=200)

    @field_validator("organization_name", mode="before")
    @classmethod
    def trim_name(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value

    @field_validator("password")
    @classmethod
    def check_new_password(cls, value: SecretStr):
        if len(value.get_secret_value()) < 6:
            raise ValueError("Use at least 6 characters")
        return value


class SignedIn(BaseModel):
    user_id: int
    organization_id: int
    email: EmailStr
    is_owner: bool
    csrf_token: str
