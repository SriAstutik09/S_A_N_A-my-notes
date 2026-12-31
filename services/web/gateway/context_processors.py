from __future__ import annotations

from django.conf import settings
from django.utils.translation import get_language


def ui_preferences(request) -> dict:
    lang = (get_language() or "id")[:2].lower()
    if lang not in ("id", "en"):
        lang = "id"

    theme_cookie = request.COOKIES.get("mynotes_theme", "system")
    if theme_cookie not in ("light", "dark", "system"):
        theme_cookie = "system"

    user_id = request.session.get("user_id")
    current_user = None
    if user_id:
        uname = request.session.get("username", "")
        session_owner = request.session.get("is_owner")
        is_owner = (
            bool(session_owner)
            if session_owner is not None
            else (uname.strip().lower() in getattr(settings, "OWNER_USERNAMES", set()))
        )
        current_user = {
            "id": user_id,
            "username": uname,
            "first_name": request.session.get("first_name", ""),
            "email": request.session.get("email", ""),
            "is_owner": is_owner,
        }

    return {
        "current_lang": lang,
        "current_theme": theme_cookie,
        "current_user": current_user,
        "is_logged_in": bool(user_id),
    }
