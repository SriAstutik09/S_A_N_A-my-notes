from __future__ import annotations

from functools import wraps
from typing import Callable

import jwt
from django.conf import settings
from rest_framework import status
from rest_framework.response import Response


def decode_internal_jwt(request, require_user: bool = False) -> tuple[dict | None, Response | None]:
    auth_header = request.headers.get("Authorization", "")
    if not auth_header.startswith("Bearer "):
        return None, Response(
            {"detail": "Token layanan internal tidak ditemukan."},
            status=status.HTTP_401_UNAUTHORIZED,
        )

    raw_token = auth_header[7:].strip()
    if not raw_token:
        return None, Response(
            {"detail": "Token layanan internal kosong."},
            status=status.HTTP_401_UNAUTHORIZED,
        )

    try:
        payload = jwt.decode(
            raw_token,
            settings.INTERNAL_JWT_SECRET,
            algorithms=["HS256"],
            audience=settings.SERVICE_NAME,
            issuer="web",
            leeway=5,
            options={"require": ["exp", "iat", "aud", "iss"]},
        )
    except jwt.ExpiredSignatureError:
        return None, Response(
            {"detail": "Token layanan internal telah kedaluwarsa."},
            status=status.HTTP_401_UNAUTHORIZED,
        )
    except jwt.InvalidAudienceError:
        return None, Response(
            {"detail": "Audience token tidak sesuai untuk service ini."},
            status=status.HTTP_403_FORBIDDEN,
        )
    except jwt.InvalidTokenError:
        return None, Response(
            {"detail": "Token layanan internal tidak valid."},
            status=status.HTTP_401_UNAUTHORIZED,
        )

    if require_user:
        user_id = payload.get("user_id")
        if not isinstance(user_id, int) or isinstance(user_id, bool) or user_id <= 0:
            return None, Response(
                {"detail": "Token tidak memuat identitas user yang valid."},
                status=status.HTTP_401_UNAUTHORIZED,
            )

    return payload, None


def require_service_jwt(require_user: bool = False) -> Callable:
    def decorator(view_func: Callable) -> Callable:
        @wraps(view_func)
        def _wrapped(self_or_request, *args, **kwargs):
            request = getattr(self_or_request, "request", self_or_request)
            payload, error_response = decode_internal_jwt(request, require_user=require_user)
            if error_response is not None:
                return error_response
            request.jwt_payload = payload
            request.jwt_user_id = payload.get("user_id")
            return view_func(self_or_request, *args, **kwargs)

        return _wrapped

    return decorator
