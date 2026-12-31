from __future__ import annotations

from django.conf import settings


class DefaultIndonesianLocaleMiddleware:
    """
    Pastikan bahasa default selalu Indonesia ('id') saat pengguna pertama kali membuka aplikasi,
    meskipun header Accept-Language browser berbahasa lain, kecuali pengguna sudah memilih bahasa.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        cookie_name = settings.LANGUAGE_COOKIE_NAME
        chosen_lang = request.COOKIES.get(cookie_name) or request.session.get("ui_lang")
        if chosen_lang not in ("id", "en"):
            request.COOKIES[cookie_name] = "id"
        else:
            request.COOKIES[cookie_name] = chosen_lang
        return self.get_response(request)
