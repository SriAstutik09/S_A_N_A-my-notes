from django.conf import settings
from django.db import models


class LoginAttempt(models.Model):
    identifier = models.CharField(max_length=150, db_index=True)
    ip_address = models.CharField(max_length=64, blank=True, default="", db_index=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["identifier", "created_at"]),
            models.Index(fields=["ip_address", "created_at"]),
        ]

    def __str__(self) -> str:
        return f"{self.identifier} ({self.ip_address}) @ {self.created_at}"


class UserLoginStat(models.Model):
    """
    Mencatat berapa kali user login dan kapan terakhir aktif (tanpa menyimpan data sensitif).
    Digunakan khusus oleh pemilik aplikasi (Owner) untuk memantau jumlah pengguna.
    """

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="login_stat",
    )
    login_count = models.PositiveIntegerField(default=0)
    last_login_at = models.DateTimeField(null=True, blank=True)

    def __str__(self) -> str:
        return f"{self.user.username}: {self.login_count}x login"
