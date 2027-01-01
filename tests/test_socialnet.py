import json
from pathlib import Path

import pytest

from socialnet import (BlockedError, Item, LoginRequiredError, NotFoundError, RateLimitError, Results,
                       SocialNet, UnsupportedError, detect_platform, parse_html, ytdlp)
from socialnet.cli import main
from socialnet.http import Http
from socialnet.models import hashtags, iso
from socialnet.cookies import LOGIN_COOKIE, parse
from socialnet.platforms.youtube import channel_url, video_id

VIDEO = "https://www.youtube.com/watch?v=jNQXAC9IVRw"


@pytest.fixture(autouse=True)
def clean(monkeypatch, tmp_path):
    for k in LOGIN_COOKIE:
        monkeypatch.delenv(f"{k.upper()}_COOKIE", raising=False)
    monkeypatch.chdir(tmp_path)


@pytest.fixture
def sn():
    return SocialNet(env_file=None, delay=0)


def fake(sn, reply):
    def _json(url, params=None):
        if isinstance(reply, Exception):
            raise reply
        return reply
    sn.http.json = _json


class Response:
    def __init__(self, status, body=None, headers=None):
        self.status_code, self.body, self.headers = status, body, headers or {}
        self.ok = status < 400

    def json(self):
        if self.body is None:
            raise ValueError
        return self.body


def http_with(*responses):
    h, queue = Http(delay=0), list(responses)
    h.session.get = lambda *a, **k: queue.pop(0)
    return h


@pytest.mark.parametrize("url,name", [
    (VIDEO, "youtube"), ("https://youtu.be/jNQXAC9IVRw", "youtube"), ("https://vm.tiktok.com/x", "tiktok"),
    ("https://x.com/a/status/1", "twitter"), ("https://www.threads.com/@a/post/b", "threads"),
    ("https://old.reddit.com/r/a", "reddit"), ("https://id.linkedin.com/in/a", "linkedin"),
    ("https://fb.watch/a", "facebook"), ("https://www.instagram.com/p/a", "instagram"),
    ("https://notx.com/a", None), ("https://x.com.evil.io/a", None), ("file:///x.com", None), ("x", None)])
def test_detect(url, name):
    assert detect_platform(url) == name


def test_helpers():
    assert iso("2026-01-02T03:04:05+0700") == "2026-01-01T20:04:05+00:00"
    assert iso("2026-01-02T03:04:05.000Z") == "2026-01-02T03:04:05+00:00"
    assert iso("20260102") == "2026-01-02T00:00:00+00:00"
    assert iso(0) == "1970-01-01T00:00:00+00:00"
    assert iso("kemarin") is None and iso(None) is None
    assert hashtags("#AI dan #ai #Data_1 &#39; a#b") == ["ai", "data_1"]


def test_youtube_urls():
    for u in (VIDEO + "&t=3", "https://youtu.be/jNQXAC9IVRw?si=a", "https://youtube.com/shorts/jNQXAC9IVRw"):
        assert video_id(u) == "jNQXAC9IVRw"
    assert channel_url("@a") == channel_url("a") == channel_url("https://www.youtube.com/@a/videos")


def test_export(tmp_path):
    r = Results([Item("x", "post", id="1", text='=HYPERLINK("http://a")', tags=["a", "b"], likes=0),
                 Item("x", "post", id="2", text="- poin 😀", created_at=iso(0), raw={"k": 1})])
    path = r.save(tmp_path / "sub" / "a.csv")
    assert path.read_bytes().startswith(b"\xef\xbb\xbf")
    text = path.read_text("utf-8-sig")
    assert "'=HYPERLINK" in text and "a b" in text and "- poin 😀" in text
    assert len(r.dumps("jsonl").splitlines()) == 2
    assert "raw" not in json.loads(r.dumps())[0] and json.loads(r.dumps(raw=True))[1]["raw"] == {"k": 1}
    df = r.to_df()
    assert df.likes[0] == 0 and df.likes.isna()[1] and df.created_at[1].year == 1970
    assert list(Results().to_df().columns) == list(df.columns)
    with pytest.raises(ValueError):
        r.save(tmp_path / "a.xlsx")


def test_http_errors():
    for status, error in ((401, LoginRequiredError), (403, BlockedError), (404, NotFoundError)):
        with pytest.raises(error):
            http_with(Response(status)).json("https://h/p")
    with pytest.raises(RateLimitError):  # Retry-After terlalu lama: langsung berhenti
        http_with(Response(429, {}, {"Retry-After": "900"})).json("https://h/p")
    with pytest.raises(BlockedError):
        http_with(Response(200)).json("https://h/p")
    assert http_with(Response(503, None, {"Retry-After": "0"}), Response(200, {"a": 1})).json("https://h/p") == {"a": 1}


def test_unsupported(sn):
    for url in ("https://www.linkedin.com/posts/a", "https://www.threads.com/@a/post/b",
                "https://www.reddit.com/r/a/comments/b"):
        with pytest.raises(UnsupportedError, match="parse"):
            sn.get(url)
    with pytest.raises(UnsupportedError):
        sn.search("x", "q")
    with pytest.raises(ValueError):
        sn.posts("youtube", "a", limit=0)
    with pytest.raises(ValueError):
        sn.posts("myspace", "a")


def test_fallback_order(sn, monkeypatch):
    def broken(*a, **k):
        raise BlockedError("ditolak")
    monkeypatch.setattr(ytdlp, "extract", broken)
    fake(sn, {"title": "Judul", "author_url": "https://www.youtube.com/@jawed"})
    item = sn.get(VIDEO)
    assert (item.source, item.title, item.author) == ("oembed", "Judul", "jawed")
    fake(sn, NotFoundError("hilang"))
    with pytest.raises(BlockedError, match="ditolak.*hilang"):
        sn.get(VIDEO)


JAR = ".{0}.com\tTRUE\t/\tTRUE\t0\t{1}\t{2}"


def test_cookie_formats():
    expected = JAR.format("instagram", "sessionid", "a=b:c") + "\n"
    netscape = "\n".join(["# Netscape HTTP Cookie File", "#HttpOnly_" + JAR.format("instagram", "sessionid", "a=b:c"),
                          JAR.format("notinstagram", "x", "1"), JAR.format("bank", "x", "1")])
    as_json = json.dumps([{"domain": ".instagram.com", "name": "sessionid", "value": "a=b:c"},
                          {"domain": ".bank.com", "name": "x", "value": "1"}])
    for text in ("sessionid=a=b:c", "Cookie: sessionid=a=b:c;", netscape, as_json):
        jar = parse("instagram", text)
        assert jar.endswith(expected) and "bank" not in jar and "notinstagram" not in jar
    for text in ("halo", "[rusak", netscape.replace("instagram", "lain")):
        with pytest.raises(ValueError) as e:
            parse("instagram", text)
        assert "halo" not in str(e.value)


def test_cookie_sources(tmp_path, monkeypatch):
    Path(".env").write_text("TIKTOK_COOKIE='sessionid=env'\nYOUTUBE_COOKIE=\n")
    monkeypatch.setenv("FACEBOOK_COOKIE", "c_user=1")
    sn = SocialNet({"ig": "sessionid=param", "youtube": ""})
    assert set(sn.cookies) == {"tiktok", "facebook", "instagram"}
    assert {r["platform"]: r["cookie"] for r in sn.status()}["instagram"] == "terisi"
    jar = tmp_path / "c.txt"
    jar.write_text("\n".join([JAR.format("youtube", "LOGIN_INFO", "y"), JAR.format("tiktok", "sessionid", "file")]))
    sn = SocialNet(jar)
    assert "file" in sn.cookies["tiktok"] and "env" not in sn.cookies["tiktok"] and "y" in sn.cookies["youtube"]
    with pytest.raises(ValueError, match="reddit"):
        SocialNet({"reddit": "a=b"})
    with pytest.raises(ValueError) as e:  # cookie mentah tanpa platform: tolak tanpa menampilkannya
        SocialNet("sessionid=RAHASIA")
    assert "RAHASIA" not in str(e.value)
    jar.write_text("bukan cookies")
    with pytest.raises(ValueError, match="Netscape"):
        SocialNet(jar)


def test_cookies_sent_only_to_their_site(monkeypatch):
    import yt_dlp
    seen = []

    def extract_info(self, url, download):
        seen.append([self.cookiejar.get_cookie_header(u) for u in
                     ("https://www.instagram.com/", "https://www.tiktok.com/", "https://evil.com/")])
        return {"id": "1", "title": "T", "cookies": "sessionid=RAHASIA", "http_headers": {"Cookie": "RAHASIA"}}
    monkeypatch.setattr(yt_dlp.YoutubeDL, "extract_info", extract_info)
    sn = SocialNet({"instagram": "sessionid=RAHASIA", "tiktok": "sessionid=lain"}, env_file=None)
    item = sn.get("https://www.instagram.com/reel/a/")
    assert seen == [["sessionid=RAHASIA", None, None]]
    assert "RAHASIA" not in Results([item]).dumps(raw=True)


def test_login_hints(monkeypatch):
    import yt_dlp

    def extract_info(self, url, download):
        raise yt_dlp.utils.DownloadError("Sign in to confirm you're not a bot. Use --cookies-from-browser")
    monkeypatch.setattr(yt_dlp.YoutubeDL, "extract_info", extract_info)
    for cookies, hint in ((None, "isi cookie login"), ("PREF=1", "LOGIN_INFO"), ("LOGIN_INFO=1", "kedaluwarsa")):
        with pytest.raises(LoginRequiredError, match=hint):
            SocialNet({"youtube": cookies}, env_file=None).search("youtube", "q")


def test_ytdlp_mapping(monkeypatch):
    sn = SocialNet(env_file=None)
    seen = []

    def extract(client, platform, url, **o):
        seen.append((url, o))
        return {"channel": "Kanal", "uploader_id": "@kanal", "channel_id": "UC1", "channel_follower_count": 9,
                "entries": [{"id": "1", "title": "A #Satu", "url": "https://u/1", "view_count": 3}, None],
                "comments": [{"id": "c", "author": "@b", "text": "halo", "like_count": 1, "timestamp": 0}]}
    monkeypatch.setattr(ytdlp, "extract", extract)
    p = sn.posts("youtube", "@kanal", 5)
    assert len(p) == 1 and p[0].author == "kanal" and p[0].views == 3
    assert seen[0][0].endswith("/@kanal/videos") and seen[0][1]["playlistend"] == 5
    prof = sn.profile("youtube", "kanal")
    assert (prof.type, prof.id, prof.followers) == ("profile", "UC1", 9)
    c = sn.comments(VIDEO, 1)[0]
    assert (c.type, c.author, c.text) == ("comment", "b", "halo")
    assert sn.posts("tiktok", "https://www.tiktok.com/@kanal?x=1", 1)[0].author == "kanal"


def test_twitter_oembed():
    sn = SocialNet(env_file=None)
    fake(sn, {"html": '<blockquote><p lang="en">a &amp; b<br>#Halo <a href="x">t.co</a></p>&mdash; A</blockquote>',
              "author_url": "https://twitter.com/a", "author_name": "A"})
    i = sn.get("https://twitter.com/a/status/1")
    assert i.text == "a & b\n#Halo t.co" and i.author == "a" and i.tags == ["halo"]


HTML = """<html><head><title>Judul</title><meta property="og:url" content="https://www.linkedin.com/posts/a">
<meta property="og:title" content="OG &amp; x"><meta property="og:image" content="https://i/1.jpg">
<script type="application/ld+json">{"@type":"SocialMediaPosting","author":{"name":"Budi"},"articleBody":"Isi #Data",
"datePublished":"2026-01-02T00:00:00Z","commentCount":4,"interactionStatistic":[{"interactionType":"http://schema.org/LikeAction","userInteractionCount":"12"}]}</script>
<script type="application/ld+json">{rusak</script></head></html>"""


def test_parse():
    i = parse_html(HTML)
    assert (i.platform, i.type, i.title, i.text) == ("linkedin", "post", "OG & x", "Isi #Data")
    assert (i.author_name, i.likes, i.comments, i.tags) == ("Budi", 12, 4, ["data"])
    assert parse_html("bukan html").platform == "web"


def test_cli(tmp_path, capsys):
    Path("a.html").write_text(HTML, encoding="utf-8")
    assert main(["parse", "a.html", "tidak-ada.html", "-o", "out.csv"]) == 1  # hasil yang berhasil tetap disimpan
    assert "Budi" in Path("out.csv").read_text("utf-8-sig")
    assert main(["parse", "a.html"]) == 0
    capsys.readouterr()
    assert main(["status"]) == 0 and "youtube" in capsys.readouterr().out
    assert main(["posts", "reddit", "a"]) == 1 and "parse" in capsys.readouterr().err
    assert main(["search", "youtube", "q", "-o", "a.xlsx"]) == 1


def test_cli_login(monkeypatch, capsys):
    used = {}

    def extract(client, platform, url, **o):
        used.update(client.cookies)
        return {"id": "1", "title": "T"}
    monkeypatch.setattr(ytdlp, "extract", extract)
    monkeypatch.setattr("socialnet.cli.getpass", lambda prompt: "sessionid=RAHASIA")
    assert main(["get", "https://www.instagram.com/reel/a/", "https://x.com/a", "--login"]) == 1
    assert list(used) == ["instagram"]
    out = capsys.readouterr()
    assert "RAHASIA" not in out.out + out.err
