from __future__ import annotations

from typing import Callable

from .. import ytdlp
from ..errors import NotFoundError
from ..models import Item

SAVE_PAGE = ("Simpan halamannya dari browser (Ctrl+S), lalu pakai parse_file() atau "
             "`socialnet parse halaman.html`.")


class Platform:
    name = ""
    #: penjelasan saat operasi tidak tersedia
    notes: dict[str, str] = {}

    def __init__(self, client):
        self.client = client

    @property
    def http(self):
        return self.client.http

    def methods(self, op: str) -> list[tuple[str, Callable]]:
        """[(nama sumber, fungsi)], sesuai urutan dicoba."""
        return self.table().get(op, [])

    def table(self) -> dict[str, list[tuple[str, Callable]]]:
        return {}

    def _ytdlp_get(self, url: str) -> Item:
        info = ytdlp.extract(self.client, self.name, url, noplaylist=True)
        if info.get("entries"):  # post berisi beberapa video
            first = next((e for e in info["entries"] if e), None)
            if not first:
                raise NotFoundError("Post tidak berisi video")
            info = {**first, **{k: v for k, v in info.items() if v and k != "entries"}}
        return ytdlp.to_item(info, self.name)


class VideoOnly(Platform):
    """Hanya detail satu video/reel yang bisa diambil dari URL."""

    def table(self):
        return {"get": [("ytdlp", self._ytdlp_get)]}


class Instagram(VideoOnly):
    name = "instagram"


class Facebook(VideoOnly):
    name = "facebook"


class Threads(Platform):
    name = "threads"


class LinkedIn(Platform):
    name = "linkedin"


class Reddit(Platform):
    name = "reddit"
