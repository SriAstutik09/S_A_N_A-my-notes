from __future__ import annotations

import json
from decimal import Decimal, InvalidOperation
import re

from django.contrib import messages
from django.http import Http404
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.translation import get_language, gettext as _
from django.views.decorators.http import require_POST

from .api_client import call_service
from .decorators import session_login_required
from .templatetags.mynotes_tags import FINANCE_CATEGORY_LABELS, MONTHS_EN, MONTHS_ID

FINANCE_TYPES = ["income", "expense"]
FINANCE_CATEGORIES = [
    "food",
    "drink",
    "transport",
    "salary",
    "shopping",
    "bills",
    "entertainment",
    "health",
    "other",
]


def _normalize_amount_input(raw_value: str) -> str | None:
    """
    Terima input seperti '10000', '10.000', 'Rp10.000', atau '10000,50' dan ubah ke string Decimal standar.
    """
    cleaned = (raw_value or "").strip()
    if not cleaned:
        return None
    cleaned = re.sub(r"^[Rr][Pp]\s*", "", cleaned).strip()

    if "," in cleaned and "." in cleaned:
        # Format Indonesia: 1.250.000,50
        cleaned = cleaned.replace(".", "").replace(",", ".")
    elif "," in cleaned:
        cleaned = cleaned.replace(",", ".")
    elif cleaned.count(".") > 1:
        cleaned = cleaned.replace(".", "")
    elif "." in cleaned:
        left, right = cleaned.split(".", 1)
        # Jika tepat 3 digit di belakang titik (misal 10.000 atau 5.000), anggap pemisah ribuan Rupiah
        if len(right) == 3 and left.isdigit() and right.isdigit():
            cleaned = left + right

    try:
        dec = Decimal(cleaned)
    except InvalidOperation:
        return None

    if dec <= Decimal("0"):
        return None
    return f"{dec.quantize(Decimal('0.01'))}"


def _format_month_label(month_key: str, lang: str) -> str:
    try:
        year_s, month_s = month_key.split("-")
        m_idx = int(month_s)
        m_list = MONTHS_EN if lang == "en" else MONTHS_ID
        short_m = m_list[m_idx][:3]
        return f"{short_m} {year_s[2:]}"
    except Exception:
        return month_key


@session_login_required
def finance_dashboard_view(request):
    user_id = request.session["user_id"]
    lang = (get_language() or "id")[:2].lower()

    tx_type = (request.GET.get("transaction_type") or "").strip().lower()
    category = (request.GET.get("category") or "").strip().lower()
    q = (request.GET.get("q") or "").strip()
    date_from = (request.GET.get("date_from") or "").strip()
    date_to = (request.GET.get("date_to") or "").strip()
    page = (request.GET.get("page") or "1").strip()

    params = {"page": page, "page_size": 12}
    if tx_type in FINANCE_TYPES:
        params["transaction_type"] = tx_type
    if category in FINANCE_CATEGORIES:
        params["category"] = category
    if q:
        params["q"] = q
    if date_from:
        params["date_from"] = date_from
    if date_to:
        params["date_to"] = date_to

    summary_resp = call_service("finance_service", "GET", "/api/finance/summary/", user_id=user_id)
    list_resp = call_service("finance_service", "GET", "/api/finance/transactions/", user_id=user_id, params=params)

    summary_data = {
        "total_income": "0.00",
        "total_expense": "0.00",
        "balance": "0.00",
        "active_count": 0,
        "trash_count": 0,
        "monthly_chart": [],
        "expense_by_category": [],
        "income_by_category": [],
    }
    tx_payload = {
        "count": 0,
        "page": 1,
        "total_pages": 1,
        "has_next": False,
        "has_previous": False,
        "next_page": None,
        "previous_page": None,
        "results": [],
    }

    service_down = False
    if summary_resp.ok and isinstance(summary_resp.data, dict):
        summary_data.update(summary_resp.data)
    elif summary_resp.service_unavailable:
        service_down = True

    if list_resp.ok and isinstance(list_resp.data, dict):
        tx_payload.update(list_resp.data)
    elif list_resp.service_unavailable:
        service_down = True

    if service_down:
        messages.error(
            request,
            summary_resp.error_message
            or list_resp.error_message
            or _("Layanan Keuangan sedang tidak dapat dihubungi sementara waktu."),
        )

    # Siapkan data grafik bulanan & kategori dengan label sesuai bahasa aktif
    max_monthly = Decimal("1")
    for item in summary_data["monthly_chart"]:
        inc = Decimal(str(item.get("income", "0")))
        exp = Decimal(str(item.get("expense", "0")))
        if inc > max_monthly:
            max_monthly = inc
        if exp > max_monthly:
            max_monthly = exp

    monthly_bars = []
    for item in summary_data["monthly_chart"]:
        inc = Decimal(str(item.get("income", "0")))
        exp = Decimal(str(item.get("expense", "0")))
        monthly_bars.append(
            {
                "month": item["month"],
                "label": _format_month_label(item["month"], lang),
                "income": str(inc),
                "expense": str(exp),
                "income_pct": round(float(inc / max_monthly * 100), 1) if inc > 0 else 0,
                "expense_pct": round(float(exp / max_monthly * 100), 1) if exp > 0 else 0,
            }
        )

    palette = ["#EC4899", "#A855F7", "#F472B6", "#C084FC", "#FB7185", "#818CF8", "#F59E0B", "#10B981", "#94A3B8"]
    category_breakdown = []
    for idx, row in enumerate(summary_data["expense_by_category"]):
        cat_code = row.get("category", "other")
        label_fn = FINANCE_CATEGORY_LABELS.get(cat_code)
        category_breakdown.append(
            {
                "code": cat_code,
                "label": str(label_fn()) if label_fn else cat_code,
                "amount": row.get("amount", "0.00"),
                "percentage": row.get("percentage", 0.0),
                "color": palette[idx % len(palette)],
            }
        )

    return render(
        request,
        "finance/index.html",
        {
            "page_section": "finance",
            "summary": summary_data,
            "tx_data": tx_payload,
            "transactions": tx_payload["results"],
            "finance_categories": FINANCE_CATEGORIES,
            "monthly_bars": monthly_bars,
            "category_breakdown": category_breakdown,
            "chart_json": json.dumps(
                {
                    "monthly": monthly_bars,
                    "categories": category_breakdown,
                }
            ),
            "filters": {
                "transaction_type": tx_type if tx_type in FINANCE_TYPES else "",
                "category": category if category in FINANCE_CATEGORIES else "",
                "q": q,
                "date_from": date_from,
                "date_to": date_to,
            },
            "service_down": service_down,
        },
    )


@session_login_required
@require_POST
def transaction_create_view(request):
    user_id = request.session["user_id"]
    tx_type = (request.POST.get("transaction_type") or "expense").strip().lower()
    if tx_type not in FINANCE_TYPES:
        tx_type = "expense"

    amount_norm = _normalize_amount_input(request.POST.get("amount") or "")
    description = (request.POST.get("description") or "").strip()
    category = (request.POST.get("category") or "other").strip().lower()
    if category not in FINANCE_CATEGORIES:
        category = "other"

    if not amount_norm:
        messages.error(request, _("Nominal transaksi wajib diisi dan harus lebih besar dari Rp0."))
        return redirect("finance_dashboard")
    if not description:
        messages.error(request, _("Keterangan transaksi wajib diisi."))
        return redirect("finance_dashboard")

    resp = call_service(
        "finance_service",
        "POST",
        "/api/finance/transactions/",
        user_id=user_id,
        json_body={
            "transaction_type": tx_type,
            "amount": amount_norm,
            "description": description,
            "category": category,
        },
    )
    if resp.ok:
        messages.success(request, _("Transaksi berhasil dicatat."))
    elif resp.service_unavailable:
        messages.error(request, resp.error_message)
    else:
        messages.error(request, _("Gagal menyimpan transaksi. Periksa kembali nominal dan keterangan."))
    return redirect("finance_dashboard")


@session_login_required
def transaction_edit_view(request, tx_id: int):
    user_id = request.session["user_id"]

    if request.method == "GET":
        resp = call_service("finance_service", "GET", f"/api/finance/transactions/{tx_id}/", user_id=user_id)
        if resp.status_code == 404:
            raise Http404(_("Transaksi tidak ditemukan."))
        if resp.service_unavailable:
            messages.error(request, resp.error_message)
            return redirect("finance_dashboard")
        return render(
            request,
            "finance/edit.html",
            {
                "page_section": "finance",
                "tx": resp.data,
                "finance_categories": FINANCE_CATEGORIES,
            },
        )

    if request.method == "POST":
        tx_type = (request.POST.get("transaction_type") or "expense").strip().lower()
        if tx_type not in FINANCE_TYPES:
            tx_type = "expense"
        amount_norm = _normalize_amount_input(request.POST.get("amount") or "")
        description = (request.POST.get("description") or "").strip()
        category = (request.POST.get("category") or "other").strip().lower()
        if category not in FINANCE_CATEGORIES:
            category = "other"

        if not amount_norm or not description:
            messages.error(request, _("Nominal (> 0) dan keterangan transaksi wajib diisi."))
            return redirect("finance_dashboard")

        resp = call_service(
            "finance_service",
            "PUT",
            f"/api/finance/transactions/{tx_id}/",
            user_id=user_id,
            json_body={
                "transaction_type": tx_type,
                "amount": amount_norm,
                "description": description,
                "category": category,
            },
        )
        if resp.status_code == 404:
            raise Http404(_("Transaksi tidak ditemukan."))
        if resp.ok:
            messages.success(request, _("Transaksi berhasil diperbarui."))
        elif resp.service_unavailable:
            messages.error(request, resp.error_message)
        else:
            messages.error(request, _("Gagal memperbarui transaksi."))
        return redirect("finance_dashboard")

    return redirect(reverse("finance_dashboard"))


@session_login_required
@require_POST
def transaction_soft_delete_view(request, tx_id: int):
    user_id = request.session["user_id"]
    resp = call_service("finance_service", "POST", f"/api/finance/transactions/{tx_id}/soft-delete/", user_id=user_id)
    if resp.status_code == 404:
        raise Http404(_("Transaksi tidak ditemukan."))
    if resp.ok:
        messages.info(request, _("Dipindahkan ke Sampah"))
    elif resp.service_unavailable:
        messages.error(request, resp.error_message)
    else:
        messages.error(request, _("Gagal memindahkan transaksi ke Sampah."))
    return redirect("finance_dashboard")
