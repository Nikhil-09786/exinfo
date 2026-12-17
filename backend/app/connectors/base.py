"""Common connector interface. Every platform turns its data into ContentIn items.

Connectors only fetch. They never post, like, follow or log in with a password.
"""
from typing import Protocol

import httpx

from app.models import Source
from app.schemas import ContentIn

TIMEOUT = httpx.Timeout(20.0)


class ConnectorError(Exception):
    """Plain-language error shown on the Sources page."""


class Connector(Protocol):
    platform: str
    kinds: set[str]

    def missing_config(self, kind: str) -> str | None:
        """None if ready, else what the user still needs to set up."""

    def fetch(self, source: Source, client: httpx.Client) -> list[ContentIn]:
        ...


def check(resp: httpx.Response, what: str) -> None:
    if resp.status_code == 429:
        raise ConnectorError(f"{what}: rate limited, will retry next sync")
    if resp.status_code in (401, 403):
        raise ConnectorError(f"{what}: access denied ({resp.status_code}) — check your keys")
    if resp.status_code == 404:
        raise ConnectorError(f"{what}: not found — check the name/ID")
    if resp.status_code >= 400:
        raise ConnectorError(f"{what}: HTTP {resp.status_code}")
