from __future__ import annotations

import os
from pathlib import Path
from typing import Callable, Mapping
from urllib.parse import urlsplit

from . import cookies as cookie_jar
from .errors import SocialNetError, UnsupportedError
from .http import Http
from .models import Item, Results
from .platforms import PLATFORMS
from .platforms.base import SAVE_PAGE

_HOSTS = {
    "instagram": ("instagram.com",), "facebook": ("facebook.com", "fb.watch"),
    "youtube": ("youtube.com", "youtu.be"), "tiktok": ("tiktok.com",),
    "twitter": ("twitter.com", "x.com"), "threads": ("threads.net", "threads.com"),
    "linkedin": ("linkedin.com",), "reddit": ("reddit.com", "redd.it"),
}
ALIASES = {"x": "twitter", "ig": "instagram", "fb": "facebook", "yt": "youtube"}
OPERATIONS = ("get", "posts", "profile", "search", "comments")


def detect_platform(url: str | None) -> str | None:
    """Nama platform dari URL, atau None."""
    if not url:
        return None
    try:
        parts = urlsplit(url)
        host = (parts.hostname or "").lower()
    except ValueError:
        return None
    if parts.scheme not in ("http", "https"):
        return None
    return next((name for name, domains in _HOSTS.items()
                 if any(host == d or host.endswith("." + d) for d in domains)), None)


class SocialNet:
    """Pintu masuk utama.

    >>> sn = SocialNet()
    >>> sn.get("https://www.youtube.com/watch?v=jNQXAC9IVRw")        # doctest: +SKIP
    >>> sn.posts("tiktok", "@scout2015", limit=10).to_df()           # doctest: +SKIP

    Kalau platform meminta login, isi `cookies` dengan cookie dari akun Anda sendiri:

    >>> sn = SocialNet(cookies={"instagram": "sessionid=...; csrftoken=..."})

    Nilainya bisa header Cookie dari browser, isi cookies.txt, atau JSON ekstensi. `cookies`
    juga menerima path ke satu file cookies.txt. Alternatifnya, isi environment variable atau
    file .env: YOUTUBE_COOKIE, TIKTOK_COOKIE, INSTAGRAM_COOKIE, FACEBOOK_COOKIE.
    """

    def __init__(self, cookies: Mapping[str, str] | str | Path | None = None, *,
                 env_file: str | Path | None = ".env", delay: float = 1.0, timeout: float = 30):
        if isinstance(cookies, Mapping):
            cookies = {ALIASES.get(k.lower(), k.lower()): v for k, v in cookies.items()}
        self.cookies = cookie_jar.load(cookies, {**_read_env(env_file), **os.environ})
        self.timeout, self.delay = timeout, delay
        self.http = Http(delay=delay, timeout=timeout)
        self._platforms = {name: cls(self) for name, cls in PLATFORMS.items()}

    def platform(self, name: str):
        key = name.lower().strip()
        key = ALIASES.get(key, key)
        if key not in self._platforms:
            raise ValueError(f"Platform tidak dikenal: {name}. Pilihan: {', '.join(PLATFORMS)}")
        return self._platforms[key]

    def get(self, url: str) -> Item:
        """Satu post/video dari URL; platform dideteksi otomatis."""
        return self._run(self._from_url(url), "get", url)

    def comments(self, url: str, limit: int = 20) -> Results:
        """Komentar sebuah post/video."""
        return self._run(self._from_url(url), "comments", url, _limit(limit))

    def posts(self, platform: str, account: str, limit: int = 20) -> Results:
        """Post terbaru sebuah akun, channel, halaman, atau subreddit."""
        return self._run(self.platform(platform), "posts", account.strip(), _limit(limit))

    def profile(self, platform: str, account: str) -> Item:
        """Info publik sebuah akun/channel/halaman."""
        return self._run(self.platform(platform), "profile", account.strip())

    def search(self, platform: str, query: str, limit: int = 20) -> Results:
        """Cari post berdasarkan kata kunci atau hashtag."""
        return self._run(self.platform(platform), "search", query.strip(), _limit(limit))

    def status(self) -> list[dict]:
        """Sumber data tiap operasi per platform ('-' = tidak tersedia) dan status cookie."""
        return [{"platform": name,
                 **{op: "+".join(b for b, _ in p.methods(op)) or "-" for op in OPERATIONS},
                 "cookie": "-" if name not in cookie_jar.LOGIN_COOKIE
                 else "terisi" if name in self.cookies else "kosong"}
                for name, p in self._platforms.items()]

    def _from_url(self, url: str):
        name = detect_platform(url)
        if not name:
            raise ValueError(f"URL tidak dikenali: {url}. Gunakan URL lengkap dengan https://")
        return self._platforms[name]

    @staticmethod
    def _run(p, op: str, *args):
        """Coba tiap sumber berurutan sampai ada yang berhasil."""
        methods: list[tuple[str, Callable]] = p.methods(op)
        if not methods:
            raise UnsupportedError(f"{p.name}: '{op}' tidak tersedia. {p.notes.get(op, SAVE_PAGE)}")
        errors: list[SocialNetError] = []
        for _, func in methods:
            try:
                return func(*args)
            except SocialNetError as e:
                errors.append(e)
        if len(errors) == 1:
            raise errors[0]
        raise type(errors[0])(" | ".join(
            f"[{name}] {e}" for (name, _), e in zip(methods, errors))) from errors[0]


def _limit(n: int) -> int:
    if n < 1:
        raise ValueError("limit minimal 1")
    return n


def _read_env(path: str | Path | None) -> dict[str, str]:
    if not path or not Path(path).is_file():
        return {}
    out = {}
    for line in Path(path).read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            out[key.strip().removeprefix("export ").strip()] = value.strip().strip("\"'")
    return out
