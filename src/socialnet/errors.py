class SocialNetError(Exception):
    """Induk semua error socialnet."""


class UnsupportedError(SocialNetError):
    """Platform tidak menyediakan cara yang didukung untuk operasi ini."""


class LoginRequiredError(SocialNetError):
    """Platform meminta login: cookie belum diisi, tidak lengkap, atau kedaluwarsa."""


class NotFoundError(SocialNetError):
    """Konten tidak ada, privat, atau sudah dihapus."""


class RateLimitError(SocialNetError):
    """Batas permintaan platform tercapai."""


class BlockedError(SocialNetError):
    """Platform menolak akses. socialnet berhenti di sini, tidak mencoba mengakali."""
