from __future__ import annotations

from datetime import timedelta
from decimal import Decimal
from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone


class Transaction(models.Model):
    TYPE_INCOME = "income"
    TYPE_EXPENSE = "expense"

    TYPE_CHOICES = [
        (TYPE_INCOME, "Income"),
        (TYPE_EXPENSE, "Expense"),
    ]

    CATEGORY_FOOD = "food"
    CATEGORY_DRINK = "drink"
    CATEGORY_TRANSPORT = "transport"
    CATEGORY_SALARY = "salary"
    CATEGORY_SHOPPING = "shopping"
    CATEGORY_BILLS = "bills"
    CATEGORY_ENTERTAINMENT = "entertainment"
    CATEGORY_HEALTH = "health"
    CATEGORY_OTHER = "other"

    CATEGORY_CHOICES = [
        (CATEGORY_FOOD, "Food"),
        (CATEGORY_DRINK, "Drink"),
        (CATEGORY_TRANSPORT, "Transport"),
        (CATEGORY_SALARY, "Salary"),
        (CATEGORY_SHOPPING, "Shopping"),
        (CATEGORY_BILLS, "Bills"),
        (CATEGORY_ENTERTAINMENT, "Entertainment"),
        (CATEGORY_HEALTH, "Health"),
        (CATEGORY_OTHER, "Other"),
    ]

    user_id = models.IntegerField(db_index=True)
    transaction_type = models.CharField(max_length=10, choices=TYPE_CHOICES)
    amount = models.DecimalField(
        max_digits=15,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    description = models.CharField(max_length=255)
    category = models.CharField(max_length=20, choices=CATEGORY_CHOICES, default=CATEGORY_OTHER)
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

        if not is_creating and update_fields is not None:
            uf_set = set(update_fields)
            if uf_set.issubset({"is_deleted", "deleted_at"}):
                super().save(*args, **kwargs)
                self.updated_at = preserved_updated_at
                return

        super().save(*args, **kwargs)

        if is_creating:
            Transaction.objects.filter(pk=self.pk).update(updated_at=self.created_at)
            self.updated_at = self.created_at
        elif self.created_at and self.updated_at <= self.created_at:
            bumped = self.created_at + timedelta(milliseconds=1)
            Transaction.objects.filter(pk=self.pk).update(updated_at=bumped)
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
        return f"[u:{self.user_id}] {self.transaction_type} {self.amount} - {self.description}"


class PurgedLedgerBucket(models.Model):
    """
    Menyimpan akumulasi nominal transaksi yang daftar riwayatnya sudah dihapus permanen dari Sampah,
    sehingga uang yang sudah terpakai / masuk tetap diperhitungkan pada Total Pengeluaran,
    Total Pemasukan, dan Sisa Saldo meskipun baris list transaksinya sudah tidak ada.
    """

    user_id = models.IntegerField(db_index=True)
    transaction_type = models.CharField(max_length=10, choices=Transaction.TYPE_CHOICES)
    category = models.CharField(
        max_length=20,
        choices=Transaction.CATEGORY_CHOICES,
        default=Transaction.CATEGORY_OTHER,
    )
    month_key = models.CharField(max_length=7)
    total_amount = models.DecimalField(max_digits=15, decimal_places=2, default=Decimal("0.00"))

    class Meta:
        unique_together = [("user_id", "transaction_type", "category", "month_key")]
        indexes = [
            models.Index(fields=["user_id", "transaction_type"]),
        ]

    def __str__(self) -> str:
        return f"[u:{self.user_id}] {self.month_key} {self.transaction_type}/{self.category}: {self.total_amount}"
