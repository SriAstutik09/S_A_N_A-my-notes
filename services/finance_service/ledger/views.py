from __future__ import annotations

from collections import defaultdict
from datetime import datetime, time
from decimal import Decimal
from zoneinfo import ZoneInfo

from django.core.paginator import Paginator
from django.db import connection, transaction as db_transaction
from django.db.models import F, Sum
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.dateparse import parse_date
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from .jwt_utils import require_user_jwt
from .models import PurgedLedgerBucket, Transaction
from .serializers import TransactionSerializer

WIB_TZ = ZoneInfo("Asia/Jakarta")
VALID_TYPES = {c[0] for c in Transaction.TYPE_CHOICES}
VALID_CATEGORIES = {c[0] for c in Transaction.CATEGORY_CHOICES}


def health_view(_request):
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
        return JsonResponse({"status": "ok", "service": "finance_service"}, status=200)
    except Exception as exc:
        return JsonResponse({"status": "error", "service": "finance_service", "detail": str(exc)}, status=503)


def paginate_queryset(queryset, request, default_size: int = 12):
    try:
        page_num = max(1, int(request.query_params.get("page", 1)))
    except (TypeError, ValueError):
        page_num = 1
    try:
        page_size = min(50, max(1, int(request.query_params.get("page_size", default_size))))
    except (TypeError, ValueError):
        page_size = default_size

    paginator = Paginator(queryset, page_size)
    page_obj = paginator.get_page(page_num)
    return {
        "count": paginator.count,
        "page": page_obj.number,
        "page_size": page_size,
        "total_pages": paginator.num_pages,
        "has_next": page_obj.has_next(),
        "has_previous": page_obj.has_previous(),
        "next_page": page_obj.next_page_number() if page_obj.has_next() else None,
        "previous_page": page_obj.previous_page_number() if page_obj.has_previous() else None,
        "results": TransactionSerializer(page_obj.object_list, many=True).data,
    }


def _recent_six_month_keys(now_wib: datetime) -> list[str]:
    keys: list[str] = []
    year = now_wib.year
    month = now_wib.month
    for _ in range(6):
        keys.append(f"{year:04d}-{month:02d}")
        month -= 1
        if month == 0:
            month = 12
            year -= 1
    keys.reverse()
    return keys


class FinanceSummaryAPIView(APIView):
    @require_user_jwt
    def get(self, request):
        user_id = request.jwt_user_id

        # Semua transaksi milik user (baik di daftar aktif maupun yang dipindahkan ke Sampah)
        # ditambah akumulasi transaksi yang riwayatnya sudah dihapus permanen tetap dihitung
        # agar uang yang sudah terpakai tidak kembali ke saldo semula saat list dihapus.
        all_tx_qs = Transaction.objects.filter(user_id=user_id)
        active_qs = all_tx_qs.filter(is_deleted=False)
        purged_qs = PurgedLedgerBucket.objects.filter(user_id=user_id)

        income_agg = all_tx_qs.filter(transaction_type=Transaction.TYPE_INCOME).aggregate(total=Sum("amount"))
        expense_agg = all_tx_qs.filter(transaction_type=Transaction.TYPE_EXPENSE).aggregate(total=Sum("amount"))

        purged_inc_agg = purged_qs.filter(transaction_type=Transaction.TYPE_INCOME).aggregate(
            total=Sum("total_amount")
        )
        purged_exp_agg = purged_qs.filter(transaction_type=Transaction.TYPE_EXPENSE).aggregate(
            total=Sum("total_amount")
        )

        total_income: Decimal = (income_agg["total"] or Decimal("0.00")) + (
            purged_inc_agg["total"] or Decimal("0.00")
        )
        total_expense: Decimal = (expense_agg["total"] or Decimal("0.00")) + (
            purged_exp_agg["total"] or Decimal("0.00")
        )
        balance: Decimal = total_income - total_expense

        # Komposisi pengeluaran per kategori (gabungan transaksi + arsip permanen)
        exp_cat_totals: dict[str, Decimal] = defaultdict(lambda: Decimal("0.00"))
        for row in (
            all_tx_qs.filter(transaction_type=Transaction.TYPE_EXPENSE)
            .values("category")
            .annotate(total=Sum("amount"))
        ):
            exp_cat_totals[row["category"]] += row["total"] or Decimal("0.00")
        for row in (
            purged_qs.filter(transaction_type=Transaction.TYPE_EXPENSE)
            .values("category")
            .annotate(total=Sum("total_amount"))
        ):
            exp_cat_totals[row["category"]] += row["total"] or Decimal("0.00")

        expense_by_category = []
        for cat_code, amt in sorted(exp_cat_totals.items(), key=lambda kv: kv[1], reverse=True):
            if amt <= Decimal("0.00"):
                continue
            pct = float((amt / total_expense * Decimal("100")) if total_expense > 0 else Decimal("0"))
            expense_by_category.append(
                {
                    "category": cat_code,
                    "amount": f"{amt:.2f}",
                    "percentage": round(pct, 1),
                }
            )

        # Komposisi pemasukan per kategori
        inc_cat_totals: dict[str, Decimal] = defaultdict(lambda: Decimal("0.00"))
        for row in (
            all_tx_qs.filter(transaction_type=Transaction.TYPE_INCOME)
            .values("category")
            .annotate(total=Sum("amount"))
        ):
            inc_cat_totals[row["category"]] += row["total"] or Decimal("0.00")
        for row in (
            purged_qs.filter(transaction_type=Transaction.TYPE_INCOME)
            .values("category")
            .annotate(total=Sum("total_amount"))
        ):
            inc_cat_totals[row["category"]] += row["total"] or Decimal("0.00")

        income_by_category = []
        for cat_code, amt in sorted(inc_cat_totals.items(), key=lambda kv: kv[1], reverse=True):
            if amt <= Decimal("0.00"):
                continue
            pct = float((amt / total_income * Decimal("100")) if total_income > 0 else Decimal("0"))
            income_by_category.append(
                {
                    "category": cat_code,
                    "amount": f"{amt:.2f}",
                    "percentage": round(pct, 1),
                }
            )

        # Grafik pemasukan vs pengeluaran per bulan dalam zona WIB
        now_wib = timezone.now().astimezone(WIB_TZ)
        month_keys = _recent_six_month_keys(now_wib)
        monthly_buckets: dict[str, dict[str, Decimal]] = defaultdict(
            lambda: {"income": Decimal("0.00"), "expense": Decimal("0.00")}
        )
        for tx_type, amt, created_dt in all_tx_qs.values_list("transaction_type", "amount", "created_at"):
            local_dt = created_dt.astimezone(WIB_TZ)
            m_key = f"{local_dt.year:04d}-{local_dt.month:02d}"
            monthly_buckets[m_key][tx_type] += amt or Decimal("0.00")
            if m_key not in month_keys:
                month_keys.append(m_key)

        for tx_type, m_key, amt in purged_qs.values_list("transaction_type", "month_key", "total_amount"):
            monthly_buckets[m_key][tx_type] += amt or Decimal("0.00")
            if m_key not in month_keys:
                month_keys.append(m_key)

        month_keys = sorted(set(month_keys))[-6:]
        monthly_chart = [
            {
                "month": mk,
                "income": f"{monthly_buckets[mk]['income']:.2f}",
                "expense": f"{monthly_buckets[mk]['expense']:.2f}",
            }
            for mk in month_keys
        ]

        return Response(
            {
                "total_income": f"{total_income:.2f}",
                "total_expense": f"{total_expense:.2f}",
                "balance": f"{balance:.2f}",
                "active_count": active_qs.count(),
                "trash_count": all_tx_qs.filter(is_deleted=True).count(),
                "monthly_chart": monthly_chart,
                "expense_by_category": expense_by_category,
                "income_by_category": income_by_category,
            },
            status=status.HTTP_200_OK,
        )


class TransactionListCreateAPIView(APIView):
    @require_user_jwt
    def get(self, request):
        qs = Transaction.objects.filter(user_id=request.jwt_user_id, is_deleted=False)

        tx_type = (request.query_params.get("transaction_type") or "").strip().lower()
        if tx_type in VALID_TYPES:
            qs = qs.filter(transaction_type=tx_type)

        category = (request.query_params.get("category") or "").strip().lower()
        if category in VALID_CATEGORIES:
            qs = qs.filter(category=category)

        q = (request.query_params.get("q") or "").strip()
        if q:
            qs = qs.filter(description__icontains=q)

        date_from_raw = (request.query_params.get("date_from") or "").strip()
        if date_from_raw:
            d_from = parse_date(date_from_raw)
            if d_from:
                start_dt = datetime.combine(d_from, time.min, tzinfo=WIB_TZ)
                qs = qs.filter(created_at__gte=start_dt)

        date_to_raw = (request.query_params.get("date_to") or "").strip()
        if date_to_raw:
            d_to = parse_date(date_to_raw)
            if d_to:
                end_dt = datetime.combine(d_to, time.max, tzinfo=WIB_TZ)
                qs = qs.filter(created_at__lte=end_dt)

        qs = qs.order_by("-created_at", "-id")
        return Response(paginate_queryset(qs, request, default_size=12), status=status.HTTP_200_OK)

    @require_user_jwt
    def post(self, request):
        serializer = TransactionSerializer(data=request.data)
        if not serializer.is_valid():
            return Response({"errors": serializer.errors}, status=status.HTTP_400_BAD_REQUEST)
        tx = serializer.save(user_id=request.jwt_user_id)
        return Response(TransactionSerializer(tx).data, status=status.HTTP_201_CREATED)


class TransactionDetailUpdateAPIView(APIView):
    @require_user_jwt
    def get(self, request, pk: int):
        tx = get_object_or_404(Transaction, pk=pk, user_id=request.jwt_user_id, is_deleted=False)
        return Response(TransactionSerializer(tx).data, status=status.HTTP_200_OK)

    @require_user_jwt
    def put(self, request, pk: int):
        return self._update(request, pk, partial=False)

    @require_user_jwt
    def patch(self, request, pk: int):
        return self._update(request, pk, partial=True)

    def _update(self, request, pk: int, partial: bool):
        tx = get_object_or_404(Transaction, pk=pk, user_id=request.jwt_user_id, is_deleted=False)
        serializer = TransactionSerializer(tx, data=request.data, partial=partial)
        if not serializer.is_valid():
            return Response({"errors": serializer.errors}, status=status.HTTP_400_BAD_REQUEST)
        updated = serializer.save(user_id=request.jwt_user_id)
        return Response(TransactionSerializer(updated).data, status=status.HTTP_200_OK)


class TransactionSoftDeleteAPIView(APIView):
    @require_user_jwt
    def post(self, request, pk: int):
        tx = get_object_or_404(Transaction, pk=pk, user_id=request.jwt_user_id, is_deleted=False)
        tx.soft_delete()
        return Response(TransactionSerializer(tx).data, status=status.HTTP_200_OK)


class TransactionTrashListAPIView(APIView):
    @require_user_jwt
    def get(self, request):
        qs = Transaction.objects.filter(user_id=request.jwt_user_id, is_deleted=True).order_by("-deleted_at", "-id")
        return Response(paginate_queryset(qs, request, default_size=20), status=status.HTTP_200_OK)


class TransactionRestoreAPIView(APIView):
    @require_user_jwt
    def post(self, request, pk: int):
        tx = get_object_or_404(Transaction, pk=pk, user_id=request.jwt_user_id, is_deleted=True)
        tx.restore()
        return Response(TransactionSerializer(tx).data, status=status.HTTP_200_OK)


class TransactionPermanentDeleteAPIView(APIView):
    @require_user_jwt
    def delete(self, request, pk: int):
        tx = get_object_or_404(Transaction, pk=pk, user_id=request.jwt_user_id)
        if not tx.is_deleted:
            return Response(
                {"detail": "Hapus permanen hanya berlaku untuk transaksi yang sudah berada di Sampah."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        local_dt = tx.created_at.astimezone(WIB_TZ)
        m_key = f"{local_dt.year:04d}-{local_dt.month:02d}"

        with db_transaction.atomic():
            bucket, created = PurgedLedgerBucket.objects.select_for_update().get_or_create(
                user_id=tx.user_id,
                transaction_type=tx.transaction_type,
                category=tx.category,
                month_key=m_key,
                defaults={"total_amount": tx.amount},
            )
            if not created:
                PurgedLedgerBucket.objects.filter(pk=bucket.pk).update(
                    total_amount=F("total_amount") + tx.amount
                )
            tx.delete()

        return Response({"deleted": True, "id": pk}, status=status.HTTP_200_OK)
