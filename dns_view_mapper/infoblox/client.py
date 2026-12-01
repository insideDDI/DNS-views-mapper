"""Paged reader for the Infoblox WAPI.

The client only reads. Return fields are the NIOS 2.15 list in the feature
research. Authentication is HTTP basic. The password is sent in the header
and is not included in errors.
"""
from __future__ import annotations

import json
import ssl
import urllib.error
import urllib.request
from collections.abc import Iterator
from typing import Callable
from urllib.parse import quote, urlencode

from infoblox.config import Connection

RETURN_FIELDS = {
    "member": "host_name,vip_setting,ipv6_setting,additional_ip_list",
    "member:dns": (
        "host_name,ipv4addr,ipv6addr,enable_dns,views,"
        "use_forwarders,forwarders,forward_only"
    ),
    "view": (
        "name,is_default,disable,match_clients,match_destinations,"
        "use_forwarders,forwarders,forward_only,"
        "use_root_name_server,root_name_server_type,custom_root_name_servers"
    ),
    "zone_auth": (
        "fqdn,view,zone_format,disable,grid_primary,grid_secondaries,"
        "external_primaries,ns_group"
    ),
    "nsgroup": "name,grid_primary,grid_secondaries,external_primaries",
    "zone_forward": (
        "fqdn,view,zone_format,disable,forward_to,forwarding_servers"
    ),
}

PAGE_SIZE = 1000
Transport = Callable[[str, dict[str, str]], tuple[int, dict[str, str], bytes]]


class WapiError(Exception):
    """A grid read failed.

    Attributes
    ----------
    partial : bool
        True when an earlier page of this read was already returned.
    """

    def __init__(self, message: str, *, partial: bool = False):
        """Store the public error text.

        Parameters
        ----------
        message : str
            Text safe to show to the operator.
        partial : bool
            True when an earlier page was already returned.
        """
        super().__init__(message)
        self.partial = partial


class WapiClient:
    """Read the chart collections from one grid.

    Parameters
    ----------
    connection : Connection
        Grid address, account, and secret.
    transport : callable, optional
        ``(url, headers) -> (status, headers, body)``. The default uses
        ``urllib``.
    timeout : float
        Seconds to wait for the default transport.
    """

    def __init__(
        self,
        connection: Connection,
        transport: Transport | None = None,
        timeout: float = 60,
    ):
        """Store the connection and the HTTP transport.

        Parameters
        ----------
        connection : Connection
            Grid address, account, and secret.
        transport : callable, optional
            Replacement for ``urllib``. Used by tests.
        timeout : float
            Seconds the default transport waits for the grid.
        """
        self.connection = connection
        self._transport = transport or _urllib_transport(
            connection.verify_ssl, timeout
        )

    def prove(self) -> None:
        """Request the first member page before any chart write.

        Raises
        ------
        WapiError
            The grid rejected the account or could not be reached.
        """
        url = self._object_url("member", max_results=1, page_id=None)
        status, headers, body = self._send(url)
        _parse_page(status, headers, body)

    def pages(self, object_name: str) -> Iterator[list]:
        """Yield each page of one collection.

        Parameters
        ----------
        object_name : str
            One of ``member``, ``member:dns``, ``view``, ``nsgroup``,
            ``zone_auth``, or ``zone_forward``.

        Yields
        ------
        list
            Objects on that page.

        Raises
        ------
        WapiError
            A page failed. ``partial`` is set when an earlier page was yielded.
        """
        page_id = None
        yielded = False
        while True:
            url = self._object_url(
                object_name, max_results=PAGE_SIZE, page_id=page_id
            )
            try:
                status, headers, body = self._send(url)
                items, page_id = _parse_page(status, headers, body)
            except WapiError as exc:
                if yielded and not exc.partial:
                    raise WapiError(str(exc), partial=True) from None
                raise
            yield items
            yielded = True
            if not page_id:
                return

    def _object_url(
        self, object_name: str, max_results: int, page_id: str | None
    ) -> str:
        """Build one HTTPS WAPI URL."""
        query = {
            "_paging": "1",
            "_max_results": str(max_results),
            "_return_as_object": "1",
            "_return_fields": RETURN_FIELDS[object_name],
        }
        if page_id:
            query["_page_id"] = page_id
        object_path = quote(object_name, safe=":")
        version = quote(self.connection.wapi_version, safe=".")
        encoded = urlencode(query)
        return (
            f"https://{self.connection.host}/wapi/{version}/"
            f"{object_path}?{encoded}"
        )

    def _headers(self) -> dict[str, str]:
        """Build the basic-auth header without logging it."""
        import base64

        token = base64.b64encode(
            f"{self.connection.username}:{self.connection.password}".encode()
        ).decode("ascii")
        return {
            "Authorization": f"Basic {token}",
            "Accept": "application/json",
        }

    def _send(self, url: str) -> tuple[int, dict[str, str], bytes]:
        """Perform one GET and hide the password if a transport leaks it."""
        try:
            return self._transport(url, self._headers())
        except WapiError as exc:
            raise WapiError(
                redact(str(exc), self.connection.password),
                partial=exc.partial,
            ) from None
        except Exception as exc:
            text = redact(str(exc), self.connection.password)
            raise WapiError(f"grid connection failed: {text}") from None


def redact(message: str, password: str) -> str:
    """Remove the account secret from a message.

    Parameters
    ----------
    message : str
        Text that might contain the secret.
    password : str
        Secret to remove. An empty password leaves the message unchanged.

    Returns
    -------
    str
        Message with the secret replaced.
    """
    if password:
        return message.replace(password, "<redacted>")
    return message


def _parse_page(
    status: int, headers: dict[str, str], body: bytes
) -> tuple[list, str | None]:
    """Turn one HTTP response into a result list and the next page id.

    Raises
    ------
    WapiError
        The status is not 200 or the body is not a WAPI page.
    """
    if status != 200:
        raise WapiError(f"grid connection failed: HTTP {status}")
    try:
        payload = json.loads(body.decode("utf-8") or "null")
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise WapiError("grid connection failed: response was not JSON")
    if isinstance(payload, dict) and "result" in payload:
        items = payload.get("result") or []
        next_id = payload.get("next_page_id")
    elif isinstance(payload, list):
        items = payload
        next_id = headers.get("next_page_id") or headers.get("next-page-id")
    else:
        raise WapiError("grid connection failed: response was not a page")
    if not isinstance(items, list):
        raise WapiError("grid connection failed: response was not a page")
    if next_id is not None:
        next_id = str(next_id).strip() or None
    return items, next_id


def _urllib_transport(verify_ssl: bool, timeout: float) -> Transport:
    """Build a transport that GETs one URL with optional TLS verification."""

    def send(url: str, headers: dict[str, str]):
        request = urllib.request.Request(url, headers=headers, method="GET")
        context = ssl.create_default_context()
        if not verify_ssl:
            context.check_hostname = False
            context.verify_mode = ssl.CERT_NONE
        try:
            with urllib.request.urlopen(
                request, context=context, timeout=timeout
            ) as response:
                response_headers = {
                    key.lower(): value for key, value in response.headers.items()
                }
                return response.status, response_headers, response.read()
        except urllib.error.HTTPError as exc:
            response_headers = {}
            if exc.headers is not None:
                response_headers = {
                    key.lower(): value for key, value in exc.headers.items()
                }
            body = exc.read() if exc.fp is not None else b""
            return exc.code, response_headers, body
        except urllib.error.URLError as exc:
            reason = exc.reason
            raise WapiError(f"grid connection failed: {reason}") from None
        except (TimeoutError, ssl.SSLError, OSError) as exc:
            raise WapiError(
                f"grid connection failed: {exc.__class__.__name__}"
            ) from None

    return send
