from __future__ import annotations

import re
from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

User = get_user_model()

USERNAME_RE = re.compile(r"^[a-zA-Z0-9_.-]{3,30}$")


def is_owner_user(user) -> bool:
    if user is None or not getattr(user, "is_active", False):
        return False
    if getattr(user, "is_staff", False) or getattr(user, "is_superuser", False):
        return True
    owner_set = getattr(settings, "OWNER_USERNAMES", set())
    return user.username.strip().lower() in owner_set


class RegisterSerializer(serializers.Serializer):
    username = serializers.CharField(max_length=30, trim_whitespace=True)
    email = serializers.EmailField(required=False, allow_blank=True, default="")
    first_name = serializers.CharField(max_length=80, required=False, allow_blank=True, default="")
    password = serializers.CharField(write_only=True, trim_whitespace=False, max_length=128)
    password_confirm = serializers.CharField(
        write_only=True, trim_whitespace=False, required=False, allow_blank=True, default=""
    )

    def validate_username(self, value: str) -> str:
        clean = value.strip()
        if not USERNAME_RE.match(clean):
            raise serializers.ValidationError(
                "Username harus 3-30 karakter dan hanya boleh huruf, angka, titik, garis bawah, atau strip."
            )
        if User.objects.filter(username__iexact=clean).exists():
            raise serializers.ValidationError("Username ini sudah digunakan.")
        return clean

    def validate_email(self, value: str) -> str:
        clean = value.strip().lower()
        if clean and User.objects.filter(email__iexact=clean).exists():
            raise serializers.ValidationError("Email ini sudah terdaftar.")
        return clean

    def validate(self, attrs: dict) -> dict:
        pw = attrs.get("password", "")
        pw_confirm = attrs.get("password_confirm", "")
        if pw_confirm and pw != pw_confirm:
            raise serializers.ValidationError({"password_confirm": "Konfirmasi password tidak cocok."})

        candidate_user = User(
            username=attrs.get("username", ""),
            email=attrs.get("email", ""),
            first_name=attrs.get("first_name", ""),
        )
        try:
            validate_password(pw, user=candidate_user)
        except DjangoValidationError as exc:
            raise serializers.ValidationError({"password": list(exc.messages)})
        return attrs

    def create(self, validated_data: dict):
        validated_data.pop("password_confirm", None)
        password = validated_data.pop("password")
        uname = validated_data["username"]
        owner_set = getattr(settings, "OWNER_USERNAMES", set())
        make_staff = uname.strip().lower() in owner_set
        user = User.objects.create_user(
            username=uname,
            email=validated_data.get("email", ""),
            first_name=validated_data.get("first_name", "").strip(),
            password=password,
            is_staff=make_staff,
        )
        return user


class LoginSerializer(serializers.Serializer):
    username = serializers.CharField(max_length=150, trim_whitespace=True)
    password = serializers.CharField(write_only=True, trim_whitespace=False, max_length=128)
    client_ip = serializers.CharField(max_length=64, required=False, allow_blank=True, default="")


class UserSerializer(serializers.ModelSerializer):
    is_owner = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ["id", "username", "email", "first_name", "date_joined", "last_login", "is_owner"]
        read_only_fields = fields

    def get_is_owner(self, obj) -> bool:
        return is_owner_user(obj)
