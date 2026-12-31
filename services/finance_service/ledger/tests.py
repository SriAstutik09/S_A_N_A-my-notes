from __future__ import annotations

from datetime import timedelta
import time
import jwt
from django.conf import settings
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from .models import PurgedLedgerBucket, Transaction


def make_jwt(user_id: int, aud: str = "finance_service", exp_offset: int = 60) -> str:
    now = int(time.time())
    return jwt.encode(
        {"iss": "web", "aud": aud, "user_id": user_id, "iat": now, "exp": now + exp_offset},
        settings.INTERNAL_JWT_SECRET,
        algorithm="HS256",
    )


class FinanceServiceTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.token_u1 = make_jwt(user_id=11)
        self.token_u2 = make_jwt(user_id=22)

    def _auth(self, token: str) -> dict:
        return {"HTTP_AUTHORIZATION": f"Bearer {token}"}

    def test_empty_summary_returns_zero(self):
        res = self.client.get("/api/finance/summary/", **self._auth(self.token_u1))
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data["total_income"], "0.00")
        self.assertEqual(data["total_expense"], "0.00")
        self.assertEqual(data["balance"], "0.00")

    def test_spent_balance_stays_reduced_when_moved_to_trash_or_permanently_deleted(self):
        # Pengeluaran Rp5.000 (Makanan) hari ini + Rp5.000 (Minuman) besok = Total Pengeluaran Rp10.000
        r1 = self.client.post(
            "/api/finance/transactions/",
            {
                "transaction_type": "expense",
                "amount": "5000.00",
                "description": "Makan siang nasi uduk",
                "category": "food",
            },
            format="json",
            **self._auth(self.token_u1),
        )
        self.assertEqual(r1.status_code, 201)
        tx1_id = r1.json()["id"]

        r2 = self.client.post(
            "/api/finance/transactions/",
            {
                "transaction_type": "expense",
                "amount": "5000.00",
                "description": "Es teh manis besok",
                "category": "drink",
            },
            format="json",
            **self._auth(self.token_u1),
        )
        self.assertEqual(r2.status_code, 201)
        tx2_id = r2.json()["id"]
        tomorrow = timezone.now() + timedelta(days=1)
        Transaction.objects.filter(pk=tx2_id).update(created_at=tomorrow, updated_at=tomorrow)

        # Pemasukan Rp50.000 milik user 1 & transaksi Rp999.000 milik user 2 (tidak boleh tercampur)
        self.client.post(
            "/api/finance/transactions/",
            {
                "transaction_type": "income",
                "amount": "50000.00",
                "description": "Bonus freelance",
                "category": "salary",
            },
            format="json",
            **self._auth(self.token_u1),
        )
        self.client.post(
            "/api/finance/transactions/",
            {
                "transaction_type": "expense",
                "amount": "999000.00",
                "description": "Transaksi User 2",
                "category": "shopping",
            },
            format="json",
            **self._auth(self.token_u2),
        )

        summary = self.client.get("/api/finance/summary/", **self._auth(self.token_u1)).json()
        self.assertEqual(summary["total_expense"], "10000.00")
        self.assertEqual(summary["total_income"], "50000.00")
        self.assertEqual(summary["balance"], "40000.00")
        self.assertEqual(summary["active_count"], 3)

        # 1. Pindahkan salah satu pengeluaran Rp5.000 ke Sampah:
        #    List aktif berkurang, NAMUN nominal uang terpakai & sisa saldo TETAP Rp10.000 & Rp40.000!
        sd = self.client.post(f"/api/finance/transactions/{tx1_id}/soft-delete/", **self._auth(self.token_u1))
        self.assertEqual(sd.status_code, 200)

        active_list = self.client.get("/api/finance/transactions/", **self._auth(self.token_u1)).json()
        self.assertEqual(active_list["count"], 2)

        summary_in_trash = self.client.get("/api/finance/summary/", **self._auth(self.token_u1)).json()
        self.assertEqual(summary_in_trash["total_expense"], "10000.00")
        self.assertEqual(summary_in_trash["balance"], "40000.00")
        self.assertEqual(summary_in_trash["active_count"], 2)
        self.assertEqual(summary_in_trash["trash_count"], 1)

        # 2. Pulihkan dari Sampah -> kembali ke list aktif & tidak terhitung ganda
        rs = self.client.post(f"/api/finance/transactions/{tx1_id}/restore/", **self._auth(self.token_u1))
        self.assertEqual(rs.status_code, 200)
        self.assertFalse(rs.json()["is_edited"])

        summary_restored = self.client.get("/api/finance/summary/", **self._auth(self.token_u1)).json()
        self.assertEqual(summary_restored["total_expense"], "10000.00")
        self.assertEqual(summary_restored["balance"], "40000.00")
        self.assertEqual(summary_restored["active_count"], 3)

        # 3. Pindahkan lagi ke Sampah lalu Hapus Permanen (list sudah tidak ada sama sekali):
        #    Baris Transaction terhapus dari database, namun uang terpakai & sisa saldo TETAP Rp10.000 & Rp40.000!
        self.client.post(f"/api/finance/transactions/{tx1_id}/soft-delete/", **self._auth(self.token_u1))
        perm = self.client.delete(f"/api/finance/transactions/{tx1_id}/permanent/", **self._auth(self.token_u1))
        self.assertEqual(perm.status_code, 200)
        self.assertFalse(Transaction.objects.filter(pk=tx1_id).exists())
        self.assertTrue(PurgedLedgerBucket.objects.filter(user_id=11, category="food").exists())

        summary_after_purge = self.client.get("/api/finance/summary/", **self._auth(self.token_u1)).json()
        self.assertEqual(summary_after_purge["total_expense"], "10000.00")
        self.assertEqual(summary_after_purge["balance"], "40000.00")
        self.assertEqual(summary_after_purge["trash_count"], 0)

    def test_amount_must_be_positive_and_user_isolation(self):
        bad = self.client.post(
            "/api/finance/transactions/",
            {"transaction_type": "expense", "amount": "0", "description": "Nol", "category": "other"},
            format="json",
            **self._auth(self.token_u1),
        )
        self.assertEqual(bad.status_code, 400)

        good = self.client.post(
            "/api/finance/transactions/",
            {"transaction_type": "income", "amount": "25000", "description": "Uang saku", "category": "other"},
            format="json",
            **self._auth(self.token_u1),
        )
        tx_id = good.json()["id"]

        self.assertEqual(
            self.client.get(f"/api/finance/transactions/{tx_id}/", **self._auth(self.token_u2)).status_code,
            404,
        )
        self.assertEqual(
            self.client.post(
                f"/api/finance/transactions/{tx_id}/soft-delete/", **self._auth(self.token_u2)
            ).status_code,
            404,
        )
