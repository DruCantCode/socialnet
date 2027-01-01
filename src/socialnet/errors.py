class SocialNetError(Exception):
    """Induk semua error socialnet."""


class UnsupportedError(SocialNetError):
    """Platform tidak menyediakan cara yang didukung untuk operasi ini."""


class CredentialsError(SocialNetError):
    """Kredensial belum diisi, kedaluwarsa, atau izinnya kurang."""


class NotFoundError(SocialNetError):
    """Konten tidak ada, privat, atau sudah dihapus."""


class RateLimitError(SocialNetError):
    """Batas permintaan platform tercapai."""


class BlockedError(SocialNetError):
    """Platform menolak akses. socialnet berhenti di sini, tidak mencoba mengakali."""
