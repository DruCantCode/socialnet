"""Bagian bersama Graph API untuk Facebook dan Instagram."""
from __future__ import annotations

from .base import Platform

DEFAULT_VERSION = "v27.0"


class MetaPlatform(Platform):
    token = ""

    def graph(self, path: str, **params) -> dict:
        version = self.cred("META_GRAPH_VERSION") or DEFAULT_VERSION
        return self.http.json(f"https://graph.facebook.com/{version}/{path}",
                              {**params, "access_token": self.cred(self.token)})


def next_cursor(data: dict) -> str | None:
    paging = data.get("paging") or {}
    return (paging.get("cursors") or {}).get("after") if paging.get("next") else None
