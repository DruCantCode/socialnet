"""Cookie login dari browser. Hanya disimpan di memori dan hanya dikirim ke situs asalnya."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Mapping

#: platform yang bisa memakai cookie -> nama cookie penanda sudah login
LOGIN_COOKIE = {"youtube": "LOGIN_INFO", "tiktok": "sessionid",
                "instagram": "sessionid", "facebook": "c_user"}
_HEADER = "# Netscape HTTP Cookie File\n"


def load(source: str | Path | Mapping[str, str] | None, env: Mapping[str, str]) -> dict[str, str]:
    """Gabungkan cookie dari environment dan parameter menjadi {platform: isi cookies.txt}."""
    jars = {p: parse(p, env[f"{p.upper()}_COOKIE"]) for p in LOGIN_COOKIE
            if env.get(f"{p.upper()}_COOKIE", "").strip()}
    if not source:
        return jars
    if isinstance(source, Mapping):
        for name, text in source.items():
            if name not in LOGIN_COOKIE:
                raise ValueError(f"Cookie tidak didukung untuk '{name}'. Pilihan: {', '.join(LOGIN_COOKIE)}")
            if text and text.strip():
                jars[name] = parse(name, text)
        return jars
    try:
        text = Path(source).read_text(encoding="utf-8-sig")
    except (OSError, ValueError):
        # Jangan tampilkan isinya: bisa jadi cookie yang salah tempat.
        raise ValueError("File cookies tidak ditemukan. Untuk menempel cookie langsung, pakai "
                         'cookies={"instagram": "nama=nilai; ..."}') from None
    found = {}
    for name in LOGIN_COOKIE:
        rows = _rows(name, text)
        if rows:
            found[name] = _HEADER + "".join(rows)
    if not found:
        raise ValueError("File cookies harus berformat Netscape (cookies.txt) atau JSON, dan berisi "
                         f"cookie salah satu dari: {', '.join(LOGIN_COOKIE)}")
    return {**jars, **found}


def parse(platform: str, text: str) -> str:
    """Terima header Cookie ('a=1; b=2'), isi cookies.txt, atau JSON dari ekstensi browser."""
    rows = _rows(platform, text)
    if not rows:
        body = text.strip()
        if body.lower().startswith("cookie:"):
            body = body[7:]
        if "\t" not in body and not body.startswith(("[", "{", "#")):
            for part in body.replace("\r", " ").replace("\n", " ").split(";"):
                name, sep, value = part.strip().partition("=")
                if sep and name:
                    rows.append(_row(f".{platform}.com", name, value))
    if not rows:
        raise ValueError(f"Cookie {platform} tidak terbaca. Salin nilai header 'Cookie' dari tab Network browser")
    return _HEADER + "".join(rows)


def has_login(platform: str, jar: str) -> bool:
    return f"\t{LOGIN_COOKIE[platform]}\t" in jar


def _rows(platform: str, text: str) -> list[str]:
    """Baris format Netscape/JSON, disaring hanya milik domain platform."""
    text = text.strip()
    if text.startswith("["):
        try:
            data = json.loads(text)
        except ValueError:
            return []
        cookies = [(str(c.get("domain", "")), str(c.get("name", "")), str(c.get("value", "")))
                   for c in data if isinstance(c, dict)]
    else:
        cookies = []
        for line in text.splitlines():
            parts = line.split("\t")
            if len(parts) == 7:
                cookies.append((parts[0].removeprefix("#HttpOnly_"), parts[5], parts[6]))
    site = f".{platform}.com"
    return [_row(d, n, v) for d, n, v in cookies if n and ("." + d.lstrip(".")).endswith(site)]


def _row(domain: str, name: str, value: str) -> str:
    clean = [x.replace("\t", "").replace("\r", "").replace("\n", "").strip() for x in (domain, name, value)]
    # Kolom kedua wajib TRUE bila domain diawali titik. Kedaluwarsa 0 = cookie sesi.
    return "\t".join([clean[0], str(clean[0].startswith(".")).upper(), "/", "TRUE", "0", *clean[1:]]) + "\n"
