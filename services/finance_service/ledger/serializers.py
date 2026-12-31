from __future__ import annotations

from decimal import Decimal
from rest_framework import serializers
from .models import Transaction


class TransactionSerializer(serializers.ModelSerializer):
    is_edited = serializers.SerializerMethodField()

    class Meta:
        model = Transaction
        fields = [
            "id",
            "user_id",
            "transaction_type",
            "amount",
            "description",
            "category",
            "is_deleted",
            "deleted_at",
            "created_at",
            "updated_at",
            "is_edited",
        ]
        read_only_fields = [
            "id",
            "user_id",
            "is_deleted",
            "deleted_at",
            "created_at",
            "updated_at",
            "is_edited",
        ]

    def get_is_edited(self, obj: Transaction) -> bool:
        if not obj.created_at or not obj.updated_at:
            return False
        return obj.updated_at > obj.created_at

    def validate_amount(self, value: Decimal) -> Decimal:
        if value is None or value <= Decimal("0"):
            raise serializers.ValidationError("Nominal transaksi harus lebih besar dari 0.")
        return value

    def validate_description(self, value: str) -> str:
        clean = value.strip()
        if not clean:
            raise serializers.ValidationError("Keterangan transaksi tidak boleh kosong.")
        return clean
