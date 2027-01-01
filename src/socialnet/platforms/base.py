from __future__ import annotations

from typing import Any, Callable, Iterator

from .. import ytdlp
from ..errors import NotFoundError
from ..models import Item


class Platform:
    name = ""
    #: penjelasan saat operasi tidak tersedia atau butuh kredensial
    notes: dict[str, str] = {}

    def __init__(self, client):
        self.client = client

    @property
    def http(self):
        return self.client.http

    def cred(self, key: str) -> str:
        return self.client.credentials.get(key, "")

    def missing(self, keys: tuple[str, ...]) -> list[str]:
        return [k for k in keys if not self.cred(k)]

    def methods(self, op: str) -> list[tuple[str, Callable, tuple[str, ...]]]:
        """[(nama sumber, fungsi, kredensial wajib)], sesuai urutan dicoba."""
        return self.table().get(op, [])

    def table(self) -> dict[str, list]:
        raise NotImplementedError

    def _ytdlp_get(self, url: str) -> Item:
        info = ytdlp.extract(self.client, url, noplaylist=True)
        if info.get("entries"):  # post berisi beberapa video
            first = next((e for e in info["entries"] if e), None)
            if not first:
                raise NotFoundError("Post tidak berisi video")
            info = {**first, **{k: v for k, v in info.items() if v and k != "entries"}}
        return ytdlp.to_item(info, self.name)


def paginate(fetch: Callable[[Any], tuple[list, Any]], limit: int) -> Iterator[Any]:
    """Panggil fetch(cursor) -> (baris, cursor berikutnya) sampai limit atau habis."""
    cursor, count, seen = None, 0, set()
    while True:
        rows, cursor = fetch(cursor)
        for row in rows:
            yield row
            count += 1
            if count >= limit:
                return
        if not cursor or cursor in seen or not rows:
            return
        seen.add(cursor)
