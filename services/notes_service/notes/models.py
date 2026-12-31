from __future__ import annotations

from datetime import timedelta
from django.db import models
from django.utils import timezone


class Note(models.Model):
    CATEGORY_DAILY = "daily"
    CATEGORY_IDEA = "idea"
    CATEGORY_TASK = "task"
    CATEGORY_OTHER = "other"

    CATEGORY_CHOICES = [
        (CATEGORY_DAILY, "Daily"),
        (CATEGORY_IDEA, "Idea"),
        (CATEGORY_TASK, "Task"),
        (CATEGORY_OTHER, "Other"),
    ]

    user_id = models.IntegerField(db_index=True)
    title = models.CharField(max_length=200)
    content = models.TextField()
    category = models.CharField(max_length=20, choices=CATEGORY_CHOICES, default=CATEGORY_DAILY)
    is_deleted = models.BooleanField(default=False)
    deleted_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["user_id", "is_deleted", "created_at"]),
        ]

    def save(self, *args, **kwargs):
        is_creating = self._state.adding
        update_fields = kwargs.get("update_fields")
        preserved_updated_at = self.updated_at

        # Jika hanya melakukan soft delete / restore (update_fields tidak memuat isi catatan),
        # jangan ubah updated_at di database maupun di memori agar label "Diperbarui" tidak berubah.
        if not is_creating and update_fields is not None:
            uf_set = set(update_fields)
            if uf_set.issubset({"is_deleted", "deleted_at"}):
                super().save(*args, **kwargs)
                self.updated_at = preserved_updated_at
                return

        super().save(*args, **kwargs)

        if is_creating:
            # Samakan updated_at persis dengan created_at saat pertama dibuat
            Note.objects.filter(pk=self.pk).update(updated_at=self.created_at)
            self.updated_at = self.created_at
        elif self.created_at and self.updated_at <= self.created_at:
            bumped = self.created_at + timedelta(milliseconds=1)
            Note.objects.filter(pk=self.pk).update(updated_at=bumped)
            self.updated_at = bumped

    def soft_delete(self) -> None:
        self.is_deleted = True
        self.deleted_at = timezone.now()
        self.save(update_fields=["is_deleted", "deleted_at"])

    def restore(self) -> None:
        self.is_deleted = False
        self.deleted_at = None
        self.save(update_fields=["is_deleted", "deleted_at"])

    def __str__(self) -> str:
        return f"[u:{self.user_id}] {self.title}"
