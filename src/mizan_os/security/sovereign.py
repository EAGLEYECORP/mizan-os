"""Sovereign-mode egress guard.

When enabled, any attempt by the process to open a non-loopback, non-allowlisted
network connection fails immediately. It is a defence-in-depth control: the
application itself makes no outbound calls. The guard is installed at startup.
"""

from __future__ import annotations

import ipaddress
import socket
from typing import Any, Callable

from ..config import Settings


class SovereignNetworkError(RuntimeError):
    pass


_installed = False
_originals: dict[str, Callable[..., Any]] = {}


def _is_allowed(host: str, allowed: set[str]) -> bool:
    if host in allowed:
        return True
    try:
        if ipaddress.ip_address(host).is_loopback:
            return True
    except ValueError:
        pass
    return False


def install_egress_guard(settings: Settings) -> bool:
    """Install the guard once. Returns True when installed."""
    global _installed
    if not settings.sovereign or _installed:
        return False
    allowed = set(settings.allowed_egress_hosts)
    original_create = socket.create_connection
    original_connect = socket.socket.connect
    original_getaddrinfo = socket.getaddrinfo

    def guarded_create_connection(address: Any, *args: Any, **kwargs: Any):
        host = address[0] if isinstance(address, tuple) else address
        if not _is_allowed(str(host), allowed):
            raise SovereignNetworkError(f"sovereign mode blocks egress to {host!r}")
        return original_create(address, *args, **kwargs)

    def guarded_connect(self: socket.socket, address: Any, *args: Any, **kwargs: Any):
        host = address[0] if isinstance(address, tuple) else address
        if not _is_allowed(str(host), allowed):
            raise SovereignNetworkError(f"sovereign mode blocks egress to {host!r}")
        return original_connect(self, address, *args, **kwargs)

    def guarded_getaddrinfo(host: str | None, port: Any, *args: Any, **kwargs: Any):
        if host and not _is_allowed(str(host), allowed):
            raise SovereignNetworkError(f"sovereign mode blocks DNS lookup of {host!r}")
        return original_getaddrinfo(host, port, *args, **kwargs)

    _originals.update({
        "create_connection": original_create,
        "connect": original_connect,
        "getaddrinfo": original_getaddrinfo,
    })
    socket.create_connection = guarded_create_connection  # type: ignore[assignment]
    socket.socket.connect = guarded_connect  # type: ignore[assignment]
    socket.getaddrinfo = guarded_getaddrinfo  # type: ignore[assignment]
    _installed = True
    return True


def uninstall_egress_guard() -> None:
    """Test-only reset of the monkeypatched socket functions."""
    global _installed
    if not _installed:
        return
    socket.create_connection = _originals["create_connection"]  # type: ignore[assignment]
    socket.socket.connect = _originals["connect"]  # type: ignore[assignment]
    socket.getaddrinfo = _originals["getaddrinfo"]  # type: ignore[assignment]
    _installed = False
