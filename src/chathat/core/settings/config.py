import re
from typing import Literal, Self
from urllib.parse import urlsplit

from pydantic import AnyHttpUrl, Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import make_url
from sqlalchemy.exc import ArgumentError


class Config(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="CHATHAT_",
        # prevents Pydantic from automatically loading a .env file. Compose supplies the container environment explicitly
        env_file=None,
        frozen=True,
        hide_input_in_errors=True,
    )
    environment: Literal["development", "test", "production"]
    public_origin: str = "http://127.0.0.1:8000"
    debug: bool = False
    """
    print(secret)                # **********
    secret.get_secret_value()    # "my-secret"
    """
    secret_key: SecretStr | None = Field(default=None, exclude=True)
    database_url: SecretStr | None = Field(default=None, exclude=True)

    # Google OAuth Settings
    google_client_id: str = ""
    google_client_secret: SecretStr = Field(default=SecretStr(""), exclude=True)
    google_redirect_uri: str = ""
    google_oauth_cookie_key: SecretStr = Field(default=SecretStr(""), exclude=True)

    @field_validator("public_origin")
    @classmethod
    def check_public_origin(cls, value: str) -> str:
        url = AnyHttpUrl(value)
        host = url.host or ""
        valid_host = re.fullmatch(
            r"[a-z0-9-]+(?:\.[a-z0-9-]+)*\.?|\[[0-9a-f:]+\]", host
        )

        # Browsers omit the default port and never include a path in Origin.
        default_port = 443 if url.scheme == "https" else 80
        origin = f"{url.scheme}://{host}"
        if url.port != default_port:
            origin += f":{url.port}"
        if not valid_host or not url.port or value != origin:
            raise ValueError("CHATHAT_PUBLIC_ORIGIN must be a single browser origin")
        return value

    @model_validator(mode="after")
    def check_environment(self) -> Self:
        if self.environment == "production":
            if self.debug:
                raise ValueError("Production must disable debug mode")

            if self.secret_key is None:
                raise ValueError("Production requires CHATHAT_SECRET_KEY")

            if len(self.secret_key.get_secret_value()) < 32:
                raise ValueError(
                    "Production requires a secret key of at least 32 characters"
                )
            if not self.public_origin.startswith("https://"):
                raise ValueError("Production requires HTTPS for CHATHAT_PUBLIC_ORIGIN")
        google_settings = (
            self.google_client_id,
            self.google_client_secret.get_secret_value(),
            self.google_redirect_uri,
            self.google_oauth_cookie_key.get_secret_value(),
        )
        if any(google_settings):
            if not all(google_settings):
                raise ValueError("Google sign-in requires all four settings")
            if len(self.google_oauth_cookie_key.get_secret_value()) < 32:
                raise ValueError(
                    "Google OAuth cookie key must have at least 32 characters"
                )
            uri = urlsplit(self.google_redirect_uri)
            local_http = (
                self.environment == "development"
                and uri.scheme == "http"
                and uri.hostname in {"localhost", "127.0.0.1", "::1"}
            )
            if (
                not uri.hostname
                or (uri.scheme != "https" and not local_http)
                or uri.username is not None
                or uri.password is not None
                or uri.query
                or uri.fragment
                or uri.path != "/auth/google/callback"
            ):
                raise ValueError("Google redirect URI must point to the OAuth callback")
        return self

    @field_validator("database_url")
    @classmethod
    def check_database_url(cls, value: SecretStr | None) -> SecretStr | None:
        if value is None:
            return None
        try:
            url = make_url(value.get_secret_value())
        except ArgumentError:
            raise ValueError("Database URL must be a valid PostgreSQL URL") from None
        if url.drivername != "postgresql+asyncpg" or not url.host or not url.database:
            raise ValueError(
                "Database URL requires postgresql+asyncpg, a host, and a database"
            )

        return value
