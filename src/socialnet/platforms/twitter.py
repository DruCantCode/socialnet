from __future__ import annotations

import html
import re

from ..errors import SocialNetError
from ..models import Item, hashtags
from .base import Platform


class Twitter(Platform):
    name = "twitter"

    def table(self):
        return {"get": [("oembed", self.oembed_get)]}

    def oembed_get(self, url: str) -> Item:
        status = re.search(r"/status(?:es)?/(\d+)", url)
        if not status:
            raise SocialNetError(f"Bukan URL post X: {url}")
        d = self.http.json("https://publish.twitter.com/oembed",
                           {"url": url, "omit_script": "true", "dnt": "true"})
        m = re.search(r"<p[^>]*>(.*?)</p>", d.get("html") or "", re.S)
        text = re.sub(r"<br\s*/?>", "\n", m.group(1)) if m else ""
        text = html.unescape(re.sub(r"<[^>]+>", "", text)).strip()
        return Item(platform=self.name, type="post", id=status.group(1), url=d.get("url") or url,
                    author=(d.get("author_url") or "").rstrip("/").rsplit("/", 1)[-1] or None,
                    author_name=d.get("author_name"), text=text or None, tags=hashtags(text),
                    source="oembed", raw=d)
