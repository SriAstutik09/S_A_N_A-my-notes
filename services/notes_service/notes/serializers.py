from __future__ import annotations

from rest_framework import serializers
from .models import Note


class NoteSerializer(serializers.ModelSerializer):
    is_edited = serializers.SerializerMethodField()

    class Meta:
        model = Note
        fields = [
            "id",
            "user_id",
            "title",
            "content",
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

    def get_is_edited(self, obj: Note) -> bool:
        if not obj.created_at or not obj.updated_at:
            return False
        return obj.updated_at > obj.created_at

    def validate_title(self, value: str) -> str:
        clean = value.strip()
        if not clean:
            raise serializers.ValidationError("Judul catatan tidak boleh kosong.")
        return clean

    def validate_content(self, value: str) -> str:
        clean = value.strip()
        if not clean:
            raise serializers.ValidationError("Isi catatan tidak boleh kosong.")
        return value
