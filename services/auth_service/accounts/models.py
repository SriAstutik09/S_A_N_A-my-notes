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
