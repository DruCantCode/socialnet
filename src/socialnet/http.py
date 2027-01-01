from __future__ import annotations

import time
from typing import Any
from urllib.parse import urlsplit

import requests

from .errors import BlockedError, LoginRequiredError, NotFoundError, RateLimitError, SocialNetError


class Http:
    """Klien untuk endpoint oEmbed publik: ada jeda per host, retry hanya untuk gangguan sementara."""

    def __init__(self, delay: float = 1.0, timeout: float = 30, retries: int = 2,
                 user_agent: str = "socialnet/0.2"):
        self.delay, self.timeout, self.retries = delay, timeout, retries
        self.session = requests.Session()
        self.session.headers["User-Agent"] = user_agent
        self._last: dict[str, float] = {}

    def json(self, url: str, params: dict | None = None) -> dict[str, Any]:
        host = urlsplit(url).netloc
        for attempt in range(self.retries + 1):
            wait = self._last.get(host, 0) + self.delay - time.monotonic()
            if wait > 0:
                time.sleep(wait)
            self._last[host] = time.monotonic()
            try:
                r = self.session.get(url, params=params, timeout=self.timeout)
            except requests.RequestException as e:
                if attempt < self.retries:
                    time.sleep(2 ** attempt)
                    continue
                raise SocialNetError(f"Koneksi ke {host} gagal ({type(e).__name__})") from None
            if r.status_code == 429 or r.status_code >= 500:
                pause = _retry_after(r, 2 ** attempt)
                if attempt < self.retries and pause <= 60:
                    time.sleep(pause)
                    continue
            return self._parse(r, host)
        raise AssertionError("unreachable")

    @staticmethod
    def _parse(r: requests.Response, host: str) -> dict[str, Any]:
        if r.ok:
            try:
                data = r.json()
            except ValueError:
                data = None
            if isinstance(data, dict):
                return data
            raise BlockedError(f"{host}: bukan JSON, kemungkinan halaman login atau blokir")
        message = f"{host}: HTTP {r.status_code}"
        kind = {401: LoginRequiredError, 403: BlockedError, 404: NotFoundError, 429: RateLimitError}
        raise kind.get(r.status_code, SocialNetError)(message)


def _retry_after(r: requests.Response, default: float) -> float:
    try:
        return max(0.0, float(r.headers["Retry-After"]))
    except (KeyError, ValueError):
        return default
