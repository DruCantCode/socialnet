"""socialnet: data media sosial tanpa API key, dalam satu format."""
from .client import SocialNet, detect_platform
from .errors import (BlockedError, LoginRequiredError, NotFoundError, RateLimitError,
                     SocialNetError, UnsupportedError)
from .html import parse_file, parse_html
from .models import Item, Results

__version__ = "0.2.0"
__all__ = ["SocialNet", "detect_platform", "Item", "Results", "parse_file", "parse_html",
           "SocialNetError", "LoginRequiredError", "UnsupportedError", "NotFoundError",
           "RateLimitError", "BlockedError", "__version__"]
