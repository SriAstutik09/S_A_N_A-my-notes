from __future__ import annotations

from functools import wraps
from typing import Callable

import jwt
from django.conf import settings
from rest_framework import status
from rest_framework.response import Response


def require_user_jwt(view_func: Callable) -> Callable:
    @wraps(view_func)
    def _wrapped(self_or_request, *args, **kwargs):
        request = getattr(self_or_request, "request", self_or_request)
        auth_header = request.headers.get("Authorization", "")
        if not auth_header.startswith("Bearer "):
            return Response(
                {"detail": "Token layanan internal tidak ditemukan."},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        raw_token = auth_header[7:].strip()
        try:
            payload = jwt.decode(
                raw_token,
                settings.INTERNAL_JWT_SECRET,
                algorithms=["HS256"],
                audience=settings.SERVICE_NAME,
                issuer="web",
                leeway=5,
                options={"require": ["exp", "iat", "aud", "iss", "user_id"]},
            )
        except jwt.ExpiredSignatureError:
            return Response({"detail": "Token telah kedaluwarsa."}, status=status.HTTP_401_UNAUTHORIZED)
        except jwt.InvalidAudienceError:
            return Response({"detail": "Audience token salah."}, status=status.HTTP_403_FORBIDDEN)
        except jwt.InvalidTokenError:
            return Response({"detail": "Token tidak valid."}, status=status.HTTP_401_UNAUTHORIZED)

        user_id = payload.get("user_id")
        if not isinstance(user_id, int) or isinstance(user_id, bool) or user_id <= 0:
            return Response({"detail": "Identitas user pada token tidak valid."}, status=status.HTTP_401_UNAUTHORIZED)

        request.jwt_payload = payload
        request.jwt_user_id = user_id
        return view_func(self_or_request, *args, **kwargs)

    return _wrapped
