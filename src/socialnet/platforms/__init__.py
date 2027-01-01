from .base import Facebook, Instagram, LinkedIn, Reddit, Threads
from .tiktok import TikTok
from .twitter import Twitter
from .youtube import YouTube

PLATFORMS = {c.name: c for c in
             (Instagram, Facebook, YouTube, TikTok, Twitter, Threads, LinkedIn, Reddit)}
