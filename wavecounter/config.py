from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum
from os import environ
from pathlib import Path
from typing import Self
from urllib.parse import urlsplit


class LogLevel(StrEnum):
    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"


@dataclass(frozen=True, slots=True)
class Settings:
    log_level: LogLevel = LogLevel.INFO
    expose_openapi: bool = False
    database_path: Path = Path("private/wavecounter.sqlite3")
    database_busy_timeout_ms: int = 1000
    auth_origin: str = "http://127.0.0.1:8000"
    user_session_seconds: int = 8 * 3600
    device_session_seconds: int = 30 * 86400
    enrollment_seconds: int = 10 * 60

    def __post_init__(self) -> None:
        if not 1 <= self.database_busy_timeout_ms <= 5000:
            raise ValueError("WAVECOUNTER_DATABASE_BUSY_TIMEOUT_MS must be between 1 and 5000.")
        try:
            origin = urlsplit(self.auth_origin)
            port = origin.port
        except ValueError:
            raise ValueError("WAVECOUNTER_AUTH_ORIGIN is invalid.") from None
        if (
            self.auth_origin != f"{origin.scheme}://{origin.netloc}"
            or origin.username is not None
            or origin.hostname is None
            or origin.netloc.endswith(":")
            or port == {"http": 80, "https": 443}.get(origin.scheme, -1)
            or origin.netloc != origin.netloc.lower()
            or not self.auth_origin.isascii()
            or any(char.isspace() for char in self.auth_origin)
            or (
                origin.scheme != "https"
                and not (origin.scheme == "http" and origin.hostname == "127.0.0.1")
            )
        ):
            raise ValueError(
                "WAVECOUNTER_AUTH_ORIGIN must be a canonical HTTPS origin or local loopback."
            )
        for name, value, maximum in (
            ("USER_SESSION_SECONDS", self.user_session_seconds, 86400),
            ("DEVICE_SESSION_SECONDS", self.device_session_seconds, 90 * 86400),
            ("ENROLLMENT_SECONDS", self.enrollment_seconds, 3600),
        ):
            if not 1 <= value <= maximum:
                raise ValueError(f"WAVECOUNTER_{name} must be between 1 and {maximum}.")

    @classmethod
    def from_env(cls, environment: Mapping[str, str] | None = None) -> Self:
        values = environ if environment is None else environment
        try:
            level = LogLevel(values.get("WAVECOUNTER_LOG_LEVEL", "INFO").strip().upper())
        except ValueError:
            raise ValueError("WAVECOUNTER_LOG_LEVEL must be INFO, WARNING or ERROR.") from None

        openapi = values.get("WAVECOUNTER_EXPOSE_OPENAPI", "false").strip().lower()
        if openapi not in {"true", "false"}:
            raise ValueError("WAVECOUNTER_EXPOSE_OPENAPI must be true or false.")
        path = values.get("WAVECOUNTER_DATABASE_PATH", "private/wavecounter.sqlite3").strip()
        if not path or "\0" in path or path == ":memory:" or path.lower().startswith("file:"):
            raise ValueError(
                "WAVECOUNTER_DATABASE_PATH must name a persistent local database file."
            )

        try:
            timeout = int(values.get("WAVECOUNTER_DATABASE_BUSY_TIMEOUT_MS", "1000"))
        except ValueError:
            raise ValueError("WAVECOUNTER_DATABASE_BUSY_TIMEOUT_MS must be an integer.") from None

        def lifetime(name: str, default: int) -> int:
            try:
                return int(values.get(f"WAVECOUNTER_{name}", str(default)))
            except ValueError:
                raise ValueError(f"WAVECOUNTER_{name} must be an integer.") from None

        return cls(
            log_level=level,
            expose_openapi=openapi == "true",
            database_path=Path(path),
            database_busy_timeout_ms=timeout,
            auth_origin=values.get("WAVECOUNTER_AUTH_ORIGIN", "http://127.0.0.1:8000"),
            user_session_seconds=lifetime("USER_SESSION_SECONDS", 8 * 3600),
            device_session_seconds=lifetime("DEVICE_SESSION_SECONDS", 30 * 86400),
            enrollment_seconds=lifetime("ENROLLMENT_SECONDS", 600),
        )
