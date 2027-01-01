"""socialnet: satu antarmuka untuk data publik dari 8 media sosial."""
from .client import SocialNet, detect_platform
from .errors import (BlockedError, CredentialsError, NotFoundError, RateLimitError,
                     SocialNetError, UnsupportedError)
from .html import parse_file, parse_html
from .models import Item, Results

__version__ = "0.1.0"
__all__ = ["SocialNet", "detect_platform", "Item", "Results", "parse_file", "parse_html",
           "SocialNetError", "CredentialsError", "UnsupportedError", "NotFoundError",
           "RateLimitError", "BlockedError", "__version__"]
