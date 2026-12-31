from __future__ import annotations

from datetime import datetime
from decimal import Decimal, InvalidOperation
from zoneinfo import ZoneInfo

from django import template
from django.utils.dateparse import parse_datetime
from django.utils.translation import get_language, gettext as _

register = template.Library()

WIB_TZ = ZoneInfo("Asia/Jakarta")

DAYS_ID = ["Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu", "Minggu"]
DAYS_EN = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]

MONTHS_ID = [
    "",
    "Januari",
    "Februari",
    "Maret",
    "April",
    "Mei",
    "Juni",
    "Juli",
    "Agustus",
    "September",
    "Oktober",
    "November",
    "Desember",
]
MONTHS_EN = [
    "",
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
]

NOTE_CATEGORY_LABELS = {
    "daily": lambda: _("Harian"),
    "idea": lambda: _("Ide"),
    "task": lambda: _("Tugas"),
    "other": lambda: _("Lainnya"),
}

FINANCE_CATEGORY_LABELS = {
    "food": lambda: _("Makanan"),
    "drink": lambda: _("Minuman"),
    "transport": lambda: _("Transportasi"),
    "salary": lambda: _("Gaji"),
    "shopping": lambda: _("Belanja"),
    "bills": lambda: _("Tagihan"),
    "entertainment": lambda: _("Hiburan"),
    "health": lambda: _("Kesehatan"),
    "other": lambda: _("Lainnya"),
}


def _to_wib_datetime(value) -> datetime | None:
    if not value:
        return None
    dt: datetime | None = None
    if isinstance(value, datetime):
        dt = value
    elif isinstance(value, str):
        dt = parse_datetime(value)
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=WIB_TZ)
    else:
        dt = dt.astimezone(WIB_TZ)
    return dt


@register.filter(name="wib_datetime")
def wib_datetime(value) -> str:
    """
    Format waktu otomatis dalam zona WIB (Asia/Jakarta):
    ID: Kamis, 31 Desember 2026 • 13:30
    EN: Thursday, 31 December 2026 • 13:30
    """
    dt = _to_wib_datetime(value)
    if dt is None:
        return ""

    lang = (get_language() or "id")[:2].lower()
    weekday_idx = dt.weekday()
    if lang == "en":
        day_name = DAYS_EN[weekday_idx]
        month_name = MONTHS_EN[dt.month]
    else:
        day_name = DAYS_ID[weekday_idx]
        month_name = MONTHS_ID[dt.month]

    return f"{day_name}, {dt.day} {month_name} {dt.year} • {dt.strftime('%H:%M')}"


@register.filter(name="was_edited")
def was_edited(updated_at, created_at) -> bool:
    u_dt = _to_wib_datetime(updated_at)
    c_dt = _to_wib_datetime(created_at)
    if u_dt is None or c_dt is None:
        return False
    return u_dt > c_dt


@register.filter(name="rupiah")
def rupiah(value) -> str:
    """
    Format angka ke Rupiah: Rp10.000 (atau Rp0 jika kosong/nol, -Rp10.000 jika negatif).
    """
    if value in (None, ""):
        return "Rp0"
    try:
        dec = Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError):
        return "Rp0"

    sign = "-" if dec < 0 else ""
    abs_val = abs(dec)
    quantized = abs_val.quantize(Decimal("0.01"))
    whole = int(quantized)
    cents = int((quantized - Decimal(whole)) * 100)

    whole_formatted = f"{whole:,}".replace(",", ".")
    if cents > 0:
        return f"{sign}Rp{whole_formatted},{cents:02d}"
    return f"{sign}Rp{whole_formatted}"


@register.filter(name="note_category_label")
def note_category_label(code: str) -> str:
    fn = NOTE_CATEGORY_LABELS.get(str(code or "").lower())
    return str(fn()) if fn else str(code)


@register.filter(name="finance_category_label")
def finance_category_label(code: str) -> str:
    fn = FINANCE_CATEGORY_LABELS.get(str(code or "").lower())
    return str(fn()) if fn else str(code)
