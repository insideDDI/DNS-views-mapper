"""Load the local Infoblox connection file.

The file is flat YAML. A key that is present and empty counts as missing.
Unknown keys are ignored. The password is kept on the returned object and is
not included in its representation.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

DEFAULT_DATABASE_URL = "sqlite:///database.db"
DEFAULT_WAPI_VERSION = "2.15"
_TRUE = {"true", "yes", "1"}
_FALSE = {"false", "no", "0"}


class ConfigError(Exception):
    """The connection file is missing or incomplete.

    The message names the problem and does not include the password.
    """


@dataclass
class Connection:
    """One grid connection read from the operator's file.

    Attributes
    ----------
    host : str
        Grid address without a scheme or path.
    username : str
        Grid account.
    password : str
        Grid account secret.
    wapi_version : str
        Path segment under ``/wapi/``.
    verify_ssl : bool
        Whether TLS certificates are checked for this load.
    database_url : str
        SQLAlchemy URL for the resolution chart.
    """

    host: str
    username: str
    password: str
    wapi_version: str = DEFAULT_WAPI_VERSION
    verify_ssl: bool = True
    database_url: str = DEFAULT_DATABASE_URL

    def __repr__(self) -> str:
        """Return a representation that omits the password."""
        return (
            f"Connection(host={self.host!r}, username={self.username!r}, "
            f"wapi_version={self.wapi_version!r}, "
            f"verify_ssl={self.verify_ssl!r}, "
            f"database_url={self.database_url!r})"
        )


def load_connection(path: str) -> Connection:
    """Load and validate a connection file.

    Parameters
    ----------
    path : str
        Filesystem path of the YAML file.

    Returns
    -------
    Connection
        Host, account, secret, and optional settings.

    Raises
    ------
    ConfigError
        The file is missing, unreadable, or a required value is empty.
    """
    file_path = Path(path)
    if not file_path.is_file():
        raise ConfigError(f"connection file not found: {path}")
    try:
        text = file_path.read_text(encoding="utf-8")
    except OSError as exc:
        raise ConfigError(f"connection file could not be read: {path}") from exc
    try:
        data = _parse_flat_yaml(text)
    except ConfigError:
        raise
    except Exception as exc:
        raise ConfigError("connection file is not valid YAML") from exc

    host = _required(data, "host")
    if "://" in host or "/" in host:
        raise ConfigError(
            "connection file host must not include a scheme or path"
        )
    username = _required(data, "username")
    password = _required(data, "password")
    wapi_version = _optional(data, "wapi_version") or DEFAULT_WAPI_VERSION
    database_url = _optional(data, "database_url") or DEFAULT_DATABASE_URL
    verify_ssl = _bool_value(data.get("verify_ssl", "true"), "verify_ssl")
    return Connection(
        host=host,
        username=username,
        password=password,
        wapi_version=wapi_version,
        verify_ssl=verify_ssl,
        database_url=database_url,
    )


def open_chart_session(database_url: str):
    """Open a chart session for a SQLAlchemy URL.

    Parameters
    ----------
    database_url : str
        SQLAlchemy URL. ``sqlite:///database.db`` is the mapper default.
        A relative SQLite path is relative to the process working directory.

    Returns
    -------
    sqlalchemy.orm.Session
        Session bound to a new engine. New files receive the current tables,
        including ``zone.zone_format``.
    """
    from sqlalchemy import create_engine
    from sqlalchemy.orm import Session

    from models import Base

    engine = create_engine(database_url)
    Base.metadata.create_all(engine)
    return Session(engine)


def _required(data: dict, key: str) -> str:
    """Return a non-empty string value or raise ConfigError."""
    text = _optional(data, key)
    if text is None:
        raise ConfigError(f"connection file is missing {key}")
    return text


def _optional(data: dict, key: str) -> str | None:
    """Return a stripped value, or None when the key is absent or empty."""
    if key not in data:
        return None
    value = data[key]
    if value is None:
        return None
    text = str(value).strip()
    if text == "" or text.lower() in {"null", "~"}:
        return None
    return text


def _bool_value(value, key: str) -> bool:
    """Parse a boolean connection setting.

    Parameters
    ----------
    value : object
        Raw YAML value.
    key : str
        Setting name used in the error.

    Returns
    -------
    bool
        Parsed flag.

    Raises
    ------
    ConfigError
        The value is not a boolean word.
    """
    if isinstance(value, bool):
        return value
    text = "" if value is None else str(value).strip().lower()
    if text == "":
        return True
    if text in _TRUE:
        return True
    if text in _FALSE:
        return False
    raise ConfigError(f"connection file {key} must be true or false")


def _parse_flat_yaml(text: str) -> dict:
    """Parse a flat ``key: value`` document.

    Parameters
    ----------
    text : str
        File contents.

    Returns
    -------
    dict
        Keys and raw string values. Quoted strings lose their quotes.

    Raises
    ------
    ConfigError
        A line is not a key and value.
    """
    data: dict[str, str] = {}
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if ":" not in line:
            raise ConfigError("connection file is not valid YAML")
        key, value = line.split(":", 1)
        key = key.strip()
        value = value.strip()
        if (
            len(value) >= 2
            and value[0] == value[-1]
            and value[0] in {'"', "'"}
        ):
            value = value[1:-1]
        if not key:
            raise ConfigError("connection file is not valid YAML")
        data[key] = value
    return data
