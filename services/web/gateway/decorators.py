from __future__ import annotations

from functools import wraps
from urllib.parse import quote

from django.shortcuts import redirect
from django.urls import reverse


def session_login_required(view_func):
    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        user_id = request.session.get("user_id")
        if not isinstance(user_id, int) or user_id <= 0:
            login_url = reverse("login")
            next_path = request.get_full_path()
            if next_path and next_path != "/":
                return redirect(f"{login_url}?next={quote(next_path)}")
            return redirect(login_url)
        return view_func(request, *args, **kwargs)

    return _wrapped
