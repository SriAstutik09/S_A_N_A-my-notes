from __future__ import annotations

from django.contrib import messages
from django.http import Http404
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.translation import gettext as _
from django.views.decorators.http import require_POST

from .api_client import call_service
from .decorators import session_login_required

NOTE_CATEGORIES = ["daily", "idea", "task", "other"]


@session_login_required
def notes_list_view(request):
    user_id = request.session["user_id"]

    q = (request.GET.get("q") or "").strip()
    category = (request.GET.get("category") or "").strip().lower()
    date_from = (request.GET.get("date_from") or "").strip()
    date_to = (request.GET.get("date_to") or "").strip()
    page = (request.GET.get("page") or "1").strip()

    params = {"page": page, "page_size": 9}
    if q:
        params["q"] = q
    if category in NOTE_CATEGORIES:
        params["category"] = category
    if date_from:
        params["date_from"] = date_from
    if date_to:
        params["date_to"] = date_to

    resp = call_service("notes_service", "GET", "/api/notes/", user_id=user_id, params=params)
    notes_payload = {
        "count": 0,
        "page": 1,
        "total_pages": 1,
        "has_next": False,
        "has_previous": False,
        "next_page": None,
        "previous_page": None,
        "results": [],
        "trash_count": 0,
    }
    service_down = False
    if resp.ok and isinstance(resp.data, dict):
        notes_payload.update(resp.data)
    elif resp.service_unavailable:
        service_down = True
        messages.error(request, resp.error_message)

    return render(
        request,
        "notes/index.html",
        {
            "page_section": "notes",
            "notes_data": notes_payload,
            "notes": notes_payload["results"],
            "note_categories": NOTE_CATEGORIES,
            "filters": {
                "q": q,
                "category": category if category in NOTE_CATEGORIES else "",
                "date_from": date_from,
                "date_to": date_to,
            },
            "service_down": service_down,
        },
    )


@session_login_required
@require_POST
def note_create_view(request):
    user_id = request.session["user_id"]
    title = (request.POST.get("title") or "").strip()
    content = request.POST.get("content") or ""
    category = (request.POST.get("category") or "daily").strip().lower()
    if category not in NOTE_CATEGORIES:
        category = "daily"

    if not title or not content.strip():
        messages.error(request, _("Judul dan isi catatan wajib diisi."))
        return redirect("notes_list")

    resp = call_service(
        "notes_service",
        "POST",
        "/api/notes/",
        user_id=user_id,
        json_body={"title": title, "content": content, "category": category},
    )
    if resp.ok:
        messages.success(request, _("Catatan baru berhasil disimpan."))
    elif resp.service_unavailable:
        messages.error(request, resp.error_message)
    else:
        messages.error(request, _("Gagal menyimpan catatan. Periksa kembali isian Anda."))
    return redirect("notes_list")


@session_login_required
def note_edit_view(request, note_id: int):
    user_id = request.session["user_id"]

    if request.method == "GET":
        resp = call_service("notes_service", "GET", f"/api/notes/{note_id}/", user_id=user_id)
        if resp.status_code == 404:
            raise Http404(_("Catatan tidak ditemukan."))
        if resp.service_unavailable:
            messages.error(request, resp.error_message)
            return redirect("notes_list")
        return render(
            request,
            "notes/edit.html",
            {
                "page_section": "notes",
                "note": resp.data,
                "note_categories": NOTE_CATEGORIES,
            },
        )

    if request.method == "POST":
        title = (request.POST.get("title") or "").strip()
        content = request.POST.get("content") or ""
        category = (request.POST.get("category") or "daily").strip().lower()
        if category not in NOTE_CATEGORIES:
            category = "daily"

        if not title or not content.strip():
            messages.error(request, _("Judul dan isi catatan tidak boleh kosong."))
            return redirect("notes_list")

        resp = call_service(
            "notes_service",
            "PUT",
            f"/api/notes/{note_id}/",
            user_id=user_id,
            json_body={"title": title, "content": content, "category": category},
        )
        if resp.status_code == 404:
            raise Http404(_("Catatan tidak ditemukan."))
        if resp.ok:
            messages.success(request, _("Catatan berhasil diperbarui."))
        elif resp.service_unavailable:
            messages.error(request, resp.error_message)
        else:
            messages.error(request, _("Gagal memperbarui catatan."))
        return redirect("notes_list")

    return redirect(reverse("notes_list"))


@session_login_required
@require_POST
def note_soft_delete_view(request, note_id: int):
    user_id = request.session["user_id"]
    resp = call_service("notes_service", "POST", f"/api/notes/{note_id}/soft-delete/", user_id=user_id)
    if resp.status_code == 404:
        raise Http404(_("Catatan tidak ditemukan."))
    if resp.ok:
        messages.info(request, _("Dipindahkan ke Sampah"))
    elif resp.service_unavailable:
        messages.error(request, resp.error_message)
    else:
        messages.error(request, _("Gagal memindahkan catatan ke Sampah."))
    return redirect("notes_list")
