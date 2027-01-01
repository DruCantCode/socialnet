from __future__ import annotations

import argparse
import sys
from getpass import getpass

from . import __version__
from .client import ALIASES, OPERATIONS, SocialNet, detect_platform
from .cookies import LOGIN_COOKIE
from .errors import SocialNetError
from .html import parse_file
from .models import Results
from .platforms import PLATFORMS


def build_parser() -> argparse.ArgumentParser:
    out = argparse.ArgumentParser(add_help=False)
    out.add_argument("-o", "--output", help="simpan ke file .json, .jsonl, atau .csv")
    out.add_argument("-f", "--format", choices=("json", "jsonl", "csv"), default="json",
                     help="format saat dicetak ke layar (default: json)")
    out.add_argument("--raw", action="store_true", help="sertakan data mentah (json/jsonl)")
    net = argparse.ArgumentParser(add_help=False, parents=[out])
    net.add_argument("--login", action="store_true",
                     help="tempel cookie login lewat kotak tersembunyi")
    net.add_argument("--cookies", metavar="FILE", help="file cookies.txt dari browser Anda")
    net.add_argument("--env-file", default=".env", help="file berisi cookie (default: .env)")
    net.add_argument("--delay", type=float, default=1.0, help="jeda antar permintaan, detik")
    lim = argparse.ArgumentParser(add_help=False)
    lim.add_argument("-n", "--limit", type=int, default=20, help="jumlah maksimum (default: 20)")

    p = argparse.ArgumentParser(
        prog="socialnet", description="Ekstraksi data media sosial tanpa API key, dalam satu format.")
    p.add_argument("-V", "--version", action="version", version=f"socialnet {__version__}")
    sub = p.add_subparsers(dest="command", required=True, metavar="PERINTAH")
    names = sorted([*PLATFORMS, *ALIASES])

    c = sub.add_parser("get", parents=[net], help="ambil satu atau beberapa post/video dari URL")
    c.add_argument("urls", nargs="+", metavar="URL")
    c = sub.add_parser("comments", parents=[net, lim], help="komentar sebuah post/video")
    c.add_argument("url", metavar="URL")
    for name, arg, text in (("posts", "akun", "post terbaru sebuah akun/channel/subreddit"),
                            ("search", "kueri", "cari post dengan kata kunci/hashtag"),
                            ("profile", "akun", "info publik sebuah akun")):
        c = sub.add_parser(name, parents=[net] + ([] if name == "profile" else [lim]), help=text)
        c.add_argument("platform", choices=names, metavar="PLATFORM", help=", ".join(names))
        c.add_argument("target", metavar=arg.upper())
    c = sub.add_parser("parse", parents=[out], help="ekstrak HTML yang Anda simpan dari browser")
    c.add_argument("files", nargs="+", metavar="FILE")
    c.add_argument("--url", help="URL asli halaman (untuk satu file)")
    c = sub.add_parser("status", help="lihat fitur yang siap dipakai per platform")
    c.add_argument("--env-file", default=".env")
    return p


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):  # terminal Windows lama bukan UTF-8
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    args = build_parser().parse_args(argv)
    try:
        return _run(args)
    except (SocialNetError, ValueError, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 130


def _run(args) -> int:
    if args.command == "status":
        return _status(SocialNet(env_file=args.env_file))
    suffix = args.output.rsplit(".", 1)[-1].lower() if args.output else None
    if suffix and suffix not in ("json", "jsonl", "csv"):  # cek sebelum mengambil data
        raise ValueError("--output harus berakhiran .json, .jsonl, atau .csv")
    failed, results = 0, Results()
    if args.command in ("get", "parse"):
        if args.command == "get":
            targets, work = args.urls, _client(args).get
        else:
            targets, work = args.files, lambda f: parse_file(f, args.url)
        for target in targets:  # satu kegagalan tidak membuang hasil lainnya
            try:
                results.append(work(target))
            except (SocialNetError, ValueError, OSError) as e:
                failed += 1
                print(f"error: {target}: {e}", file=sys.stderr)
    else:
        sn = _client(args)
        if args.command == "comments":
            results = sn.comments(args.url, args.limit)
        elif args.command == "profile":
            results = Results([sn.profile(args.platform, args.target)])
        else:
            results = getattr(sn, args.command)(args.platform, args.target, args.limit)
    if results or not failed:
        if args.output:
            print(f"{len(results)} baris disimpan ke {results.save(args.output, args.raw)}", file=sys.stderr)
        else:
            sys.stdout.write(results.dumps(args.format, args.raw).rstrip("\n") + "\n")
    return 1 if failed else 0


def _client(args) -> SocialNet:
    sn = SocialNet(args.cookies, env_file=args.env_file, delay=args.delay)
    if args.login:
        urls = getattr(args, "urls", None) or [getattr(args, "url", None)]
        names = [sn.platform(args.platform).name] if "platform" in args else map(detect_platform, urls)
        pasted = {n: getpass(f"Cookie {n}: ") for n in dict.fromkeys(names) if n in LOGIN_COOKIE}
        sn.cookies.update(SocialNet(pasted, env_file=None).cookies)
    return sn


def _status(sn: SocialNet) -> int:
    rows = sn.status()
    columns = ("platform", *OPERATIONS, "cookie")
    width = {c: max(len(c), *(len(r[c]) for r in rows)) for c in columns}
    for r in [dict(zip(columns, columns)), *rows]:
        print("  ".join(r[c].ljust(width[c]) for c in columns).rstrip())
    return 0
