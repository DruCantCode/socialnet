import json
from pathlib import Path

import pytest

from socialnet import (BlockedError, CredentialsError, Item, NotFoundError, RateLimitError, Results,
                       SocialNet, UnsupportedError, detect_platform, parse_html, ytdlp)
from socialnet.cli import main
from socialnet.http import Http
from socialnet.models import hashtags, iso
from socialnet.platforms import PLATFORMS
from socialnet.platforms.youtube import channel_url, video_id

CREDS = {k: "123" if k.endswith("ID") else "RAHASIA" for p in PLATFORMS.values()
         for rows in p(None).table().values() for _, _, need in rows for k in need}
VIDEO = "https://www.youtube.com/watch?v=jNQXAC9IVRw"


@pytest.fixture(autouse=True)
def clean(monkeypatch, tmp_path):
    for k in CREDS:
        monkeypatch.delenv(k, raising=False)
    monkeypatch.chdir(tmp_path)


@pytest.fixture
def sn():
    return SocialNet(CREDS, delay=0)


def fake(sn, *replies):
    """Ganti HTTP dengan jawaban berurutan; kembalikan daftar panggilan."""
    queue, calls = list(replies), []

    def _json(url, params=None, headers=None, method="GET", **kw):
        calls.append((url, params or {}))
        reply = queue.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply
    sn.http.json = _json
    return calls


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
    h.session.request = lambda *a, **k: queue.pop(0)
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
    with pytest.raises(CredentialsError) as e:
        http_with(Response(400, {"error": {"code": 190, "message": "expired"}})).json(
            "https://h/p", {"access_token": "RAHASIA"})
    assert "RAHASIA" not in str(e.value)
    with pytest.raises(RateLimitError):
        http_with(Response(400, {"error": {"code": 4, "message": "limit"}})).json("https://h/p")
    with pytest.raises(RateLimitError):  # Retry-After terlalu lama: langsung berhenti
        http_with(Response(429, {}, {"Retry-After": "900"})).json("https://h/p")
    with pytest.raises(BlockedError):
        http_with(Response(200)).json("https://h/p")
    with pytest.raises(NotFoundError):
        http_with(Response(404, {})).json("https://h/p")
    assert http_with(Response(503, None, {"Retry-After": "0"}), Response(200, {"a": 1})).json("https://h/p") == {"a": 1}


def test_unsupported_and_missing_credentials():
    sn = SocialNet(env_file=None)
    with pytest.raises(UnsupportedError, match="parse"):
        sn.get("https://www.linkedin.com/posts/a")
    with pytest.raises(CredentialsError, match="REDDIT_CLIENT_ID"):
        sn.posts("reddit", "python")
    with pytest.raises(ValueError):
        sn.posts("youtube", "a", limit=0)
    with pytest.raises(ValueError):
        sn.posts("myspace", "a")


def test_env_file(tmp_path):
    Path(".env").write_text('# x\nexport X_BEARER_TOKEN="abc"\nYOUTUBE_API_KEY=\n')
    sn = SocialNet()
    assert sn.credentials["X_BEARER_TOKEN"] == "abc"
    status = {r["platform"]: r for r in sn.status()}
    assert status["twitter"]["search"] == "api" and status["youtube"]["search"] == "ytdlp"
    assert status["reddit"]["get"] == "perlu kredensial" and status["tiktok"]["search"] == "-"


def test_fallback_order(sn, monkeypatch):
    fake(sn, RateLimitError("kuota"), {"title": "Judul", "author_url": "https://www.youtube.com/@jawed"})

    def broken(*a, **k):
        raise BlockedError("ditolak")
    monkeypatch.setattr(ytdlp, "extract", broken)
    item = sn.get(VIDEO)
    assert (item.source, item.title, item.author) == ("oembed", "Judul", "jawed")
    fake(sn, RateLimitError("kuota"), BlockedError("x"))
    with pytest.raises(RateLimitError, match="kuota.*ditolak"):
        sn.get(VIDEO)


def test_youtube_api(sn):
    v = {"id": "a", "snippet": {"title": "T", "publishedAt": "2026-01-01T00:00:00Z", "tags": ["AI"]},
         "statistics": {"viewCount": "5", "likeCount": "2"}}
    calls = fake(sn, {"items": [{"id": {"videoId": "a"}}], "nextPageToken": "n"},
                 {"items": [{"id": {"videoId": "b"}}, {"id": {"videoId": "c"}}]}, {"items": [v, {**v, "id": "b"}]})
    r = sn.search("yt", "q", limit=2)
    assert [i.id for i in r] == ["a", "b"] and r[0].views == 5 and r[0].comments is None
    assert calls[1][1]["pageToken"] == "n" and calls[2][1]["id"] == "a,b"


def test_ytdlp_mapping(monkeypatch):
    sn = SocialNet(env_file=None)
    seen = []

    def extract(client, url, **o):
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


def test_ytdlp_rejects_bad_url_offline():
    with pytest.raises(Exception) as e:
        ytdlp.extract(SocialNet(env_file=None), "ytsearch0:")
    assert type(e.value).__module__.startswith("socialnet")


def test_twitter(sn):
    page = {"data": [{"id": "1", "text": "hai #X", "author_id": "u", "created_at": "2026-01-01T00:00:00.000Z",
                      "public_metrics": {"like_count": 1, "reply_count": 2, "retweet_count": 3, "impression_count": 4},
                      "attachments": {"media_keys": ["m"]}}],
            "includes": {"users": [{"id": "u", "username": "a", "name": "A"}], "media": [{"media_key": "m", "url": "https://i"}]},
            "meta": {"next_token": "n"}}
    calls = fake(sn, page, {"meta": {"result_count": 0}})
    r = sn.search("x", "q", 5)
    i = r[0]
    assert len(r) == 1 and i.url == "https://x.com/a/status/1" and i.media == ["https://i"]
    assert (i.likes, i.comments, i.shares, i.views, i.tags) == (1, 2, 3, 4, ["x"])
    assert calls[0][1]["max_results"] == 10 and calls[1][1]["pagination_token"] == "n"
    fake(sn, {"errors": [{"detail": "hilang"}]}, NotFoundError("404"))
    with pytest.raises(NotFoundError, match="hilang"):
        sn.get("https://x.com/a/status/1")


def test_twitter_oembed():
    sn = SocialNet(env_file=None)
    fake(sn, {"html": '<blockquote><p lang="en">a &amp; b<br>#Halo <a href="x">t.co</a></p>&mdash; A</blockquote>',
              "author_url": "https://twitter.com/a", "author_name": "A"})
    i = sn.get("https://twitter.com/a/status/1")
    assert i.text == "a & b\n#Halo t.co" and i.author == "a" and i.tags == ["halo"]


def test_instagram(sn):
    def page(n, after):
        return {"business_discovery": {"username": "kopi", "media": {
            "data": [{"id": n, "caption": "c", "media_type": "VIDEO", "timestamp": "2026-01-01T00:00:00+0000"}],
            "paging": {"cursors": {"after": after}} if after else {}}}}
    calls = fake(sn, page("1", "CUR"), page("2", None))
    r = sn.posts("ig", "https://www.instagram.com/kopi/", 5)
    assert [i.id for i in r] == ["1", "2"] and r[0].author == "kopi" and r[0].type == "video"
    assert ".after(CUR)" in calls[1][1]["fields"] and "username(kopi)" in calls[0][1]["fields"]
    with pytest.raises(Exception, match="tidak valid"):  # tidak bisa menyisipkan field Graph API
        sn.profile("instagram", "a){id},x(")
    fake(sn, {"data": [{"id": "9"}]}, {"data": [{"id": "1"}]})
    assert sn.search("instagram", "#kopi", 1)[0].id == "1"


def test_facebook(sn):
    fake(sn, {"data": [{"id": "1_2", "message": "m", "reactions": {"summary": {"total_count": 7}}, "shares": {"count": 2}}]})
    p = sn.posts("fb", "https://www.facebook.com/halaman/", 3)[0]
    assert (p.likes, p.shares, p.comments) == (7, 2, None)
    calls = fake(sn, {"data": [{"id": "c", "message": "ok"}]})
    assert sn.comments("https://www.facebook.com/1/posts/2", 1)[0].text == "ok"
    assert calls[0][0].endswith("/1_2/comments")


def test_threads(sn):
    data = {"data": [{"id": "1", "text": "t", "username": "a", "permalink": "https://www.threads.com/@a/post/XyZ", "topic_tag": "AI"}]}
    calls = fake(sn, data, data, data)
    assert sn.get("https://www.threads.net/@a/post/XyZ?x=1").tags == ["ai"]
    sn.search("threads", "#ai", 1)
    assert calls[1][1]["search_mode"] == "TAG" and calls[1][1]["q"] == "ai"
    with pytest.raises(NotFoundError):
        sn.get("https://www.threads.net/@a/post/lain")


def test_linkedin(sn):
    fake(sn, {"elements": [{"id": "urn:li:share:1", "commentary": r"Halo {hashtag|\#|Data}", "publishedAt": 1000}]})
    p = sn.posts("linkedin", "42", 5)[0]
    assert p.tags == ["data"] and p.created_at == "1970-01-01T00:00:01+00:00"


def test_reddit(sn):
    post = {"id": "p", "title": "T", "selftext": "", "permalink": "/r/a/p", "created_utc": 1.0, "score": 3, "subreddit": "A"}
    calls = fake(sn, {"access_token": "t", "expires_in": 3600}, {"data": {"children": [{"data": post}], "after": None}})
    i = sn.posts("reddit", "r/a", 5)[0]
    assert (i.likes, i.tags, i.text) == (3, ["a"], None) and calls[1][0].endswith("/r/a/new")

    def c(id_, replies=""):
        return {"kind": "t1", "data": {"id": id_, "body": id_, "permalink": "/x", "replies": replies}}
    tree = [{}, {"data": {"children": [c("1", {"data": {"children": [c("2"), {"kind": "more"}]}}), c("3")]}}]
    fake(sn, tree)
    assert [x.id for x in sn.comments("https://www.reddit.com/r/a/comments/p/judul/", 10)] == ["1", "2", "3"]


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
    assert main(["posts", "reddit", "a"]) == 1 and "REDDIT_CLIENT_ID" in capsys.readouterr().err
    assert main(["search", "youtube", "q", "-o", "a.xlsx"]) == 1


def test_cookies_only_when_login_required(monkeypatch, tmp_path):
    import yt_dlp
    jar = tmp_path / "cookies.txt"
    jar.write_text("# Netscape HTTP Cookie File\n.youtube.com\tTRUE\t/\tTRUE\t0\tSID\trahasia\n")
    before, seen = jar.read_bytes(), []
    message = ["Sign in to confirm you're not a bot"]

    def extract_info(self, url, download):
        seen.append([c.value for c in self.cookiejar])
        if not seen[-1]:
            raise yt_dlp.utils.DownloadError(message[0])
        return {"id": "jNQXAC9IVRw", "title": "T"}
    monkeypatch.setattr(yt_dlp.YoutubeDL, "extract_info", extract_info)
    with_cookies = SocialNet(env_file=None, cookies=jar)
    assert with_cookies.get(VIDEO).title == "T"
    assert seen == [[], ["rahasia"]] and jar.read_bytes() == before
    seen.clear()
    with pytest.raises(CredentialsError):
        ytdlp.extract(SocialNet(env_file=None), VIDEO)
    assert seen == [[]]
    seen.clear()
    message[0] = "HTTP Error 403: Forbidden"  # ditolak, bukan diminta login: jangan coba lagi
    with pytest.raises(BlockedError):
        ytdlp.extract(with_cookies, VIDEO)
    assert seen == [[]]
    with pytest.raises(ValueError, match="cookies"):
        SocialNet(env_file=None, cookies=tmp_path / "tidak-ada.txt")
    jar.write_text("bukan cookies")
    message[0] = "login required"
    with pytest.raises(CredentialsError, match="Netscape"):
        ytdlp.extract(SocialNet(env_file=None, cookies=jar), VIDEO)
