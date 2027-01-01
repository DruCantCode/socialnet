from __future__ import annotations

import time
from typing import Any
from urllib.parse import urlsplit

import requests

from .errors import BlockedError, CredentialsError, NotFoundError, RateLimitError, SocialNetError


class Http:
    """Klien HTTP dengan jeda per host dan retry hanya untuk gangguan sementara."""

    def __init__(self, delay: float = 1.0, timeout: float = 30, retries: int = 2,
                 user_agent: str = "socialnet/0.1"):
        self.delay, self.timeout, self.retries = delay, timeout, retries
        self.session = requests.Session()
        self.session.headers["User-Agent"] = user_agent
        self._last: dict[str, float] = {}

    def json(self, url: str, params: dict | None = None, headers: dict | None = None,
             method: str = "GET", **kwargs) -> dict[str, Any]:
        host = urlsplit(url).netloc
        # Pesan error hanya memuat host + path: query bisa berisi access token.
        where = host + urlsplit(url).path
        for attempt in range(self.retries + 1):
            wait = self._last.get(host, 0) + self.delay - time.monotonic()
            if wait > 0:
                time.sleep(wait)
            self._last[host] = time.monotonic()
            try:
                r = self.session.request(method, url, params=params, headers=headers,
                                         timeout=self.timeout, **kwargs)
            except requests.RequestException as e:
                if attempt < self.retries:
                    time.sleep(2 ** attempt)
                    continue
                raise SocialNetError(f"Koneksi ke {where} gagal ({type(e).__name__})") from None
            if r.status_code == 429 or r.status_code >= 500:
                pause = _retry_after(r, 2 ** attempt)
                if attempt < self.retries and pause <= 60:
                    time.sleep(pause)
                    continue
                if r.status_code == 429:
                    raise RateLimitError(f"{where}: batas permintaan tercapai, coba lagi nanti")
            return self._parse(r, where)
        raise AssertionError("unreachable")

    @staticmethod
    def _parse(r: requests.Response, where: str) -> dict[str, Any]:
        try:
            data = r.json()
        except ValueError:
            data = None
        if r.ok and isinstance(data, (dict, list)):
            return data
        detail = _detail(data)
        message = f"{where}: HTTP {r.status_code}" + (f" - {detail}" if detail else "")
        code = (data.get("error") or {}).get("code") if isinstance(data, dict) and isinstance(
            data.get("error"), dict) else None
        if code in (4, 17, 32, 613):  # kode rate limit Graph API (dikirim sebagai HTTP 400)
            raise RateLimitError(message)
        if r.status_code == 401 or code in (10, 190, 200):
            raise CredentialsError(message)
        if r.status_code == 404:
            raise NotFoundError(message)
        if r.status_code == 403:
            raise (CredentialsError if data else BlockedError)(message)
        if r.ok:
            raise BlockedError(f"{where}: bukan JSON, kemungkinan halaman login atau blokir")
        raise SocialNetError(message)


def _retry_after(r: requests.Response, default: float) -> float:
    try:
        return max(0.0, float(r.headers["Retry-After"]))
    except (KeyError, ValueError):
        return default


def _detail(data: Any) -> str:
    if not isinstance(data, dict):
        return ""
    err = data.get("error")
    if isinstance(err, dict):
        return str(err.get("message", ""))[:300]
    return str(data.get("detail") or data.get("message") or err or "")[:300]
