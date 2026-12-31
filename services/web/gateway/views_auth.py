from __future__ import annotations

from django.conf import settings
from django.contrib import messages
from django.db import connection
from django.http import Http404, HttpResponseNotAllowed, JsonResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import translation
from django.utils.http import url_has_allowed_host_and_scheme
from django.utils.translation import gettext as _
from django.views.decorators.http import require_POST

from .api_client import call_service
from .decorators import session_login_required


def _safe_next_url(request, fallback_name: str = "notes_list") -> str:
    candidate = request.POST.get("next") or request.GET.get("next") or ""
    if candidate and url_has_allowed_host_and_scheme(
        url=candidate,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return candidate
    return reverse(fallback_name)


def _client_ip(request) -> str:
    xff = request.META.get("HTTP_X_FORWARDED_FOR", "")
    if xff:
        return xff.split(",")[0].strip()[:64]
    return str(request.META.get("REMOTE_ADDR", ""))[:64]


def health_view(_request):
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
        return JsonResponse({"status": "ok", "service": "web"}, status=200)
    except Exception as exc:
        return JsonResponse({"status": "error", "service": "web", "detail": str(exc)}, status=503)


@require_POST
def set_language_view(request):
    lang = (request.POST.get("language") or "id").strip().lower()
    if lang not in ("id", "en"):
        lang = "id"
    next_url = _safe_next_url(request, fallback_name="notes_list")
    if not request.session.get("user_id") and next_url == reverse("notes_list"):
        referer = request.META.get("HTTP_REFERER", "")
        if "/register" in referer:
            next_url = reverse("register")
        else:
            next_url = reverse("login")

    translation.activate(lang)
    request.session["ui_lang"] = lang
    response = redirect(next_url)
    response.set_cookie(
        settings.LANGUAGE_COOKIE_NAME,
        lang,
        max_age=settings.LANGUAGE_COOKIE_AGE,
        samesite=settings.LANGUAGE_COOKIE_SAMESITE,
        secure=settings.LANGUAGE_COOKIE_SECURE,
        httponly=False,
    )
    return response


@require_POST
def set_theme_view(request):
    theme = (request.POST.get("theme") or "light").strip().lower()
    if theme not in ("light", "dark", "system"):
        theme = "system"
    next_url = _safe_next_url(request, fallback_name="notes_list")
    response = redirect(next_url)
    response.set_cookie(
        "mynotes_theme",
        theme,
        max_age=60 * 60 * 24 * 365,
        samesite="Lax",
        secure=settings.SESSION_COOKIE_SECURE,
        httponly=False,
    )
    return response


def register_view(request):
    if request.session.get("user_id"):
        return redirect("notes_list")

    form_data = {"username": "", "email": "", "first_name": ""}
    field_errors: dict[str, list[str]] = {}

    if request.method == "POST":
        username = (request.POST.get("username") or "").strip()
        email = (request.POST.get("email") or "").strip()
        first_name = (request.POST.get("first_name") or "").strip()
        password = request.POST.get("password") or ""
        password_confirm = request.POST.get("password_confirm") or ""

        form_data = {"username": username, "email": email, "first_name": first_name}

        if not username:
            field_errors.setdefault("username", []).append(_("Username wajib diisi."))
        if not password:
            field_errors.setdefault("password", []).append(_("Password wajib diisi."))
        if password != password_confirm:
            field_errors.setdefault("password_confirm", []).append(_("Konfirmasi password tidak sama."))

        if not field_errors:
            resp = call_service(
                "auth_service",
                "POST",
                "/api/auth/register/",
                json_body={
                    "username": username,
                    "email": email,
                    "first_name": first_name,
                    "password": password,
                    "password_confirm": password_confirm,
                },
            )
            if resp.ok:
                user = resp.data
                request.session.cycle_key()
                request.session["user_id"] = int(user["id"])
                request.session["username"] = user.get("username", username)
                request.session["first_name"] = user.get("first_name", first_name)
                request.session["email"] = user.get("email", email)
                request.session["is_owner"] = bool(user.get("is_owner", False))
                messages.success(request, _("Selamat datang di My Notes! Buku catatan pribadimu sudah siap."))
                return redirect("notes_list")

            if resp.service_unavailable:
                messages.error(request, resp.error_message)
            else:
                raw_errors = resp.data.get("errors", {}) if isinstance(resp.data, dict) else {}
                if isinstance(raw_errors, dict) and raw_errors:
                    for key, vals in raw_errors.items():
                        if isinstance(vals, list):
                            field_errors[key] = [str(v) for v in vals]
                        else:
                            field_errors[key] = [str(vals)]
                else:
                    messages.error(request, resp.error_message or _("Pendaftaran gagal. Periksa kembali data Anda."))

    return render(
        request,
        "auth/register.html",
        {
            "form_data": form_data,
            "field_errors": field_errors,
            "page_section": "auth",
        },
    )


def login_view(request):
    if request.session.get("user_id"):
        return redirect("notes_list")

    form_data = {"username": ""}
    next_url = request.GET.get("next", "")

    if request.method == "POST":
        username = (request.POST.get("username") or "").strip()
        password = request.POST.get("password") or ""
        next_url = request.POST.get("next", "")
        form_data["username"] = username

        if not username or not password:
            messages.error(request, _("Username dan password wajib diisi."))
        else:
            resp = call_service(
                "auth_service",
                "POST",
                "/api/auth/login/",
                json_body={
                    "username": username,
                    "password": password,
                    "client_ip": _client_ip(request),
                },
            )
            if resp.ok:
                user = resp.data
                request.session.cycle_key()
                request.session["user_id"] = int(user["id"])
                request.session["username"] = user.get("username", username)
                request.session["first_name"] = user.get("first_name", "")
                request.session["email"] = user.get("email", "")
                request.session["is_owner"] = bool(user.get("is_owner", False))
                messages.success(request, _("Selamat datang kembali!"))
                return redirect(_safe_next_url(request, fallback_name="notes_list"))

            if resp.service_unavailable:
                messages.error(request, resp.error_message)
            elif resp.status_code == 429:
                messages.error(
                    request,
                    _("Terlalu banyak percobaan login gagal. Silakan tunggu beberapa menit sebelum mencoba kembali."),
                )
            else:
                messages.error(request, _("Username atau password salah."))

    return render(
        request,
        "auth/login.html",
        {
            "form_data": form_data,
            "next_url": next_url,
            "page_section": "auth",
        },
    )


def logout_view(request):
    if request.method != "POST":
        return HttpResponseNotAllowed(["POST"])
    keep_lang = request.session.get("ui_lang")
    request.session.flush()
    if keep_lang in ("id", "en"):
        request.session["ui_lang"] = keep_lang
    messages.info(request, _("Anda telah keluar dari buku catatan."))
    return redirect("login")


@session_login_required
def owner_users_view(request):
    user_id = request.session["user_id"]
    q = (request.GET.get("q") or "").strip()
    params = {"q": q} if q else None

    resp = call_service("auth_service", "GET", "/api/auth/owner/users/", user_id=user_id, params=params)
    if resp.status_code in (403, 404):
        # Sembunyikan halaman sepenuhnya dari teman/user biasa
        raise Http404(_("Halaman tidak ditemukan."))

    payload = {
        "summary": {"total_users": 0, "active_today": 0, "total_logins": 0},
        "count": 0,
        "results": [],
    }
    service_down = False
    if resp.ok and isinstance(resp.data, dict):
        payload.update(resp.data)
    elif resp.service_unavailable:
        service_down = True
        messages.error(request, resp.error_message)

    return render(
        request,
        "owner/users.html",
        {
            "page_section": "owner_users",
            "summary": payload["summary"],
            "users_list": payload["results"],
            "filtered_count": payload["count"],
            "search_q": q,
            "service_down": service_down,
        },
    )
