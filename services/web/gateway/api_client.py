from __future__ import annotations

from dataclasses import dataclass
import time
from typing import Any

import jwt
import requests
from django.conf import settings
from django.utils.translation import gettext as _


SERVICE_URLS = {
    "auth_service": lambda: settings.AUTH_SERVICE_URL,
    "notes_service": lambda: settings.NOTES_SERVICE_URL,
    "finance_service": lambda: settings.FINANCE_SERVICE_URL,
}


@dataclass
class ServiceResponse:
    ok: bool
    status_code: int
    data: Any
    service_unavailable: bool = False
    error_message: str = ""


def create_internal_jwt(audience: str, user_id: int | None = None, ttl_seconds: int = 60) -> str:
    now = int(time.time())
    payload: dict[str, Any] = {
        "iss": "web",
        "aud": audience,
        "iat": now,
        "exp": now + ttl_seconds,
    }
    if user_id is not None:
        payload["user_id"] = int(user_id)
    return jwt.encode(payload, settings.INTERNAL_JWT_SECRET, algorithm="HS256")


def call_service(
    service_name: str,
    method: str,
    path: str,
    *,
    user_id: int | None = None,
    params: dict | None = None,
    json_body: dict | None = None,
) -> ServiceResponse:
    if service_name not in SERVICE_URLS:
        raise ValueError(f"Service tidak dikenal: {service_name}")

    base_url = SERVICE_URLS[service_name]()
    url = f"{base_url}/{path.lstrip('/')}"
    token = create_internal_jwt(audience=service_name, user_id=user_id, ttl_seconds=60)
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/json",
    }

    try:
        resp = requests.request(
            method=method.upper(),
            url=url,
            headers=headers,
            params=params,
            json=json_body,
            timeout=settings.INTERNAL_API_TIMEOUT,
        )
    except requests.Timeout:
        return ServiceResponse(
            ok=False,
            status_code=504,
            data={},
            service_unavailable=True,
            error_message=_("Layanan sedang sibuk (batas waktu habis). Silakan coba sesaat lagi."),
        )
    except requests.RequestException:
        return ServiceResponse(
            ok=False,
            status_code=503,
            data={},
            service_unavailable=True,
            error_message=_("Layanan sedang tidak dapat dihubungi sementara waktu. Halaman lain tetap dapat digunakan."),
        )

    if resp.status_code == 204 or not resp.content:
        parsed: Any = {}
    else:
        try:
            parsed = resp.json()
        except ValueError:
            parsed = {"detail": _("Respons layanan tidak valid.")}

    is_ok = 200 <= resp.status_code < 300
    err_msg = ""
    if not is_ok and isinstance(parsed, dict):
        err_msg = str(parsed.get("detail") or "")

    return ServiceResponse(
        ok=is_ok,
        status_code=resp.status_code,
        data=parsed,
        service_unavailable=resp.status_code >= 502,
        error_message=err_msg,
    )
