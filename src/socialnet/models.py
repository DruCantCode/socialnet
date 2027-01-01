from __future__ import annotations

import csv
import io
import json
import re
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

# Teks dari internet yang mirip rumus bisa dijalankan Excel saat CSV dibuka.
_FORMULA = re.compile(r"^\s*(=|[+\-@].*[(|!])", re.S)


@dataclass
class Item:
    """Satu post, video, komentar, atau profil dengan kolom yang sama di semua platform.

    Angka bernilai None artinya platform tidak memberikannya, bukan nol.
    """
    platform: str
    type: str  # post | video | comment | profile
    id: str | None = None
    url: str | None = None
    author: str | None = None
    author_name: str | None = None
    title: str | None = None
    text: str | None = None
    created_at: str | None = None  # ISO 8601 UTC
    likes: int | None = None
    comments: int | None = None
    shares: int | None = None
    views: int | None = None
    followers: int | None = None
    media: list[str] = field(default_factory=list)
    tags: list[str] = field(default_factory=list)
    source: str | None = None  # api | ytdlp | oembed | html
    raw: dict[str, Any] = field(default_factory=dict, repr=False)

    def to_dict(self, raw: bool = False) -> dict[str, Any]:
        data = asdict(self)
        if not raw:
            data.pop("raw")
        return data


class Results(list):
    """List berisi Item, ditambah ekspor ke DataFrame/JSON/JSONL/CSV."""

    def to_dicts(self, raw: bool = False) -> list[dict[str, Any]]:
        return [item.to_dict(raw) for item in self]

    def to_df(self, raw: bool = False):
        try:
            import pandas as pd
        except ImportError as e:
            raise ImportError('to_df() butuh pandas: pip install "socialnet[notebook]"') from e
        columns = [c for c in Item.__dataclass_fields__ if raw or c != "raw"]
        df = pd.DataFrame(self.to_dicts(raw), columns=columns)
        df["created_at"] = pd.to_datetime(df["created_at"], utc=True, errors="coerce", format="ISO8601")
        for c in ("likes", "comments", "shares", "views", "followers"):
            df[c] = df[c].astype("Int64")
        return df

    def dumps(self, fmt: str = "json", raw: bool = False) -> str:
        rows = self.to_dicts(raw)
        if fmt == "json":
            return json.dumps(rows, ensure_ascii=False, indent=2, default=str)
        if fmt == "jsonl":
            return "".join(json.dumps(r, ensure_ascii=False, default=str) + "\n" for r in rows)
        if fmt == "csv":
            out = io.StringIO()
            columns = [c for c in Item.__dataclass_fields__ if c != "raw"]
            writer = csv.DictWriter(out, columns, extrasaction="ignore", lineterminator="\n")
            writer.writeheader()
            for r in rows:
                writer.writerow({k: _cell(v) for k, v in r.items()})
            return out.getvalue()
        raise ValueError(f"Format tidak dikenal: {fmt} (pilih json, jsonl, atau csv)")

    def save(self, path: str | Path, raw: bool = False) -> Path:
        path = Path(path)
        text = self.dumps(path.suffix.lstrip(".").lower(), raw)
        path.parent.mkdir(parents=True, exist_ok=True)
        # BOM membuat Excel membaca emoji/aksen dengan benar.
        encoding = "utf-8-sig" if path.suffix.lower() == ".csv" else "utf-8"
        path.write_text(text, encoding=encoding, newline="")
        return path


def _cell(value: Any) -> Any:
    if isinstance(value, list):
        value = " ".join(str(v) for v in value)
    if isinstance(value, str) and _FORMULA.match(value):
        return "'" + value
    return value


def to_int(value: Any) -> int | None:
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def iso(value: Any) -> str | None:
    """Epoch, YYYYMMDD, atau ISO apa pun -> ISO 8601 UTC."""
    if value in (None, ""):
        return None
    try:
        if isinstance(value, (int, float)):
            dt = datetime.fromtimestamp(value, timezone.utc)
        elif re.fullmatch(r"\d{8}", value):
            dt = datetime.strptime(value, "%Y%m%d").replace(tzinfo=timezone.utc)
        else:
            fixed = re.sub(r"([+-]\d{2})(\d{2})$", r"\1:\2", value.replace("Z", "+00:00"))
            fixed = re.sub(r"\.\d+", "", fixed)
            dt = datetime.fromisoformat(fixed)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
    except (ValueError, OverflowError, OSError):
        return None
    return dt.astimezone(timezone.utc).isoformat()


def hashtags(text: str | None) -> list[str]:
    return list(dict.fromkeys(t.lower() for t in re.findall(r"(?<![\w&/])#(\w+)", text or "")))
