from .facebook import Facebook
from .instagram import Instagram
from .linkedin import LinkedIn
from .reddit import Reddit
from .threads import Threads
from .tiktok import TikTok
from .twitter import Twitter
from .youtube import YouTube

PLATFORMS = {c.name: c for c in
             (Instagram, Facebook, YouTube, TikTok, Twitter, Threads, LinkedIn, Reddit)}
