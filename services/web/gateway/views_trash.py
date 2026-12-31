from __future__ import annotations

from django.contrib import messages
from django.http import Http404
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.translation import gettext as _
from django.views.decorators.http import require_POST

from .api_client import call_service
from .decorators import session_login_required


@session_login_required
def trash_view(request):
    user_id = request.session["user_id"]
    active_tab = (request.GET.get("tab") or "notes").strip().lower()
    if active_tab not in ("notes", "finance"):
        active_tab = "notes"

    notes_page = (request.GET.get("notes_page") or "1").strip()
    finance_page = (request.GET.get("finance_page") or "1").strip()

    notes_resp = call_service(
        "notes_service",
        "GET",
        "/api/notes/trash/",
        user_id=user_id,
        params={"page": notes_page, "page_size": 20},
    )
    finance_resp = call_service(
        "finance_service",
        "GET",
        "/api/finance/trash/",
        user_id=user_id,
        params={"page": finance_page, "page_size": 20},
    )

    notes_trash = {"count": 0, "results": [], "page": 1, "total_pages": 1, "has_next": False, "has_previous": False}
    finance_trash = {"count": 0, "results": [], "page": 1, "total_pages": 1, "has_next": False, "has_previous": False}

    notes_down = False
    finance_down = False

    if notes_resp.ok and isinstance(notes_resp.data, dict):
        notes_trash.update(notes_resp.data)
    elif notes_resp.service_unavailable:
        notes_down = True
        messages.error(request, _("Layanan Catatan sedang tidak dapat dihubungi sementara waktu."))

    if finance_resp.ok and isinstance(finance_resp.data, dict):
        finance_trash.update(finance_resp.data)
    elif finance_resp.service_unavailable:
        finance_down = True
        messages.error(request, _("Layanan Keuangan sedang tidak dapat dihubungi sementara waktu."))

    return render(
        request,
        "trash/index.html",
        {
            "page_section": "trash",
            "active_tab": active_tab,
            "notes_trash": notes_trash,
            "finance_trash": finance_trash,
            "notes_down": notes_down,
            "finance_down": finance_down,
        },
    )


@session_login_required
@require_POST
def note_restore_view(request, note_id: int):
    user_id = request.session["user_id"]
    resp = call_service("notes_service", "POST", f"/api/notes/{note_id}/restore/", user_id=user_id)
    if resp.status_code == 404:
        raise Http404(_("Catatan tidak ditemukan di Sampah."))
    if resp.ok:
        messages.success(request, _("Catatan berhasil dipulihkan ke Catatan Harian."))
        return redirect("notes_list")
    if resp.service_unavailable:
        messages.error(request, resp.error_message)
    else:
        messages.error(request, _("Gagal memulihkan catatan."))
    return redirect(f"{reverse('trash')}?tab=notes")


@session_login_required
@require_POST
def note_permanent_delete_view(request, note_id: int):
    user_id = request.session["user_id"]
    resp = call_service("notes_service", "DELETE", f"/api/notes/{note_id}/permanent/", user_id=user_id)
    if resp.status_code == 404:
        raise Http404(_("Catatan tidak ditemukan."))
    if resp.ok:
        messages.success(request, _("Catatan telah dihapus secara permanen."))
    elif resp.service_unavailable:
        messages.error(request, resp.error_message)
    else:
        messages.error(request, resp.error_message or _("Gagal menghapus catatan secara permanen."))
    return redirect(f"{reverse('trash')}?tab=notes")


@session_login_required
@require_POST
def transaction_restore_view(request, tx_id: int):
    user_id = request.session["user_id"]
    resp = call_service("finance_service", "POST", f"/api/finance/transactions/{tx_id}/restore/", user_id=user_id)
    if resp.status_code == 404:
        raise Http404(_("Transaksi tidak ditemukan di Sampah."))
    if resp.ok:
        messages.success(request, _("Transaksi berhasil dipulihkan ke daftar Keuangan."))
        return redirect("finance_dashboard")
    if resp.service_unavailable:
        messages.error(request, resp.error_message)
    else:
        messages.error(request, _("Gagal memulihkan transaksi."))
    return redirect(f"{reverse('trash')}?tab=finance")


@session_login_required
@require_POST
def transaction_permanent_delete_view(request, tx_id: int):
    user_id = request.session["user_id"]
    resp = call_service("finance_service", "DELETE", f"/api/finance/transactions/{tx_id}/permanent/", user_id=user_id)
    if resp.status_code == 404:
        raise Http404(_("Transaksi tidak ditemukan."))
    if resp.ok:
        messages.success(request, _("Transaksi telah dihapus secara permanen."))
    elif resp.service_unavailable:
        messages.error(request, resp.error_message)
    else:
        messages.error(request, resp.error_message or _("Gagal menghapus transaksi secara permanen."))
    return redirect(f"{reverse('trash')}?tab=finance")
