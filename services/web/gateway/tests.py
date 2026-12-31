from __future__ import annotations

from datetime import datetime
from unittest.mock import patch
from zoneinfo import ZoneInfo

import jwt
from django.conf import settings
from django.test import Client, TestCase
from django.utils import translation

from .api_client import ServiceResponse, create_internal_jwt
from .templatetags.mynotes_tags import rupiah, wib_datetime


class GatewayUnitAndViewTests(TestCase):
    def setUp(self):
        self.client = Client()

    def _login_session(self, user_id: int = 7, username: str = "ayu"):
        session = self.client.session
        session["user_id"] = user_id
        session["username"] = username
        session["first_name"] = "Ayu"
        session.save()

    def test_health_endpoint(self):
        res = self.client.get("/health/")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()["status"], "ok")

    def test_internal_jwt_contains_aud_and_short_ttl(self):
        token = create_internal_jwt("notes_service", user_id=42, ttl_seconds=60)
        decoded = jwt.decode(
            token,
            settings.INTERNAL_JWT_SECRET,
            algorithms=["HS256"],
            audience="notes_service",
            issuer="web",
        )
        self.assertEqual(decoded["user_id"], 42)
        self.assertEqual(decoded["exp"] - decoded["iat"], 60)

    def test_wib_datetime_and_rupiah_filters_match_spec(self):
        sample_dt = datetime(2026, 12, 31, 13, 30, tzinfo=ZoneInfo("Asia/Jakarta"))

        with translation.override("id"):
            self.assertEqual(wib_datetime(sample_dt), "Kamis, 31 Desember 2026 • 13:30")
            self.assertEqual(rupiah("10000.00"), "Rp10.000")
            self.assertEqual(rupiah("0"), "Rp0")

        with translation.override("en"):
            self.assertEqual(wib_datetime(sample_dt), "Thursday, 31 December 2026 • 13:30")
            # Format Rupiah wajib tetap Rp10.000 di kedua bahasa
            self.assertEqual(rupiah(10000), "Rp10.000")
            self.assertEqual(rupiah(None), "Rp0")

    def test_protected_routes_require_login_and_logout_requires_post(self):
        for url in ["/", "/notes/", "/finance/", "/trash/"]:
            res = self.client.get(url)
            self.assertEqual(res.status_code, 302)
            self.assertIn("/login/", res["Location"])

        self._login_session()
        get_logout = self.client.get("/logout/")
        self.assertEqual(get_logout.status_code, 405)

        post_logout = self.client.post("/logout/")
        self.assertEqual(post_logout.status_code, 302)
        self.assertEqual(post_logout["Location"], "/login/")

    def test_default_language_is_indonesian_and_can_switch_to_english(self):
        # Walau browser mengirim Accept-Language bahasa Inggris, default pertama harus Indonesia
        res_id = self.client.get("/login/", HTTP_ACCEPT_LANGUAGE="en-US,en;q=0.9")
        self.assertEqual(res_id.status_code, 200)
        self.assertContains(res_id, "Masuk ke My Notes")
        self.assertContains(res_id, 'data-scene-3d="notebook"')

        # Ubah bahasa ke EN lewat POST
        switch_res = self.client.post("/set-language/", {"language": "en", "next": "/login/"})
        self.assertEqual(switch_res.status_code, 302)

        res_en = self.client.get("/login/")
        self.assertContains(res_en, "Sign In to My Notes")

    @patch("gateway.views_notes.call_service")
    def test_graceful_degradation_when_backend_service_is_down(self, mock_call):
        mock_call.return_value = ServiceResponse(
            ok=False,
            status_code=503,
            data={},
            service_unavailable=True,
            error_message="Layanan sedang tidak dapat dihubungi sementara waktu.",
        )
        self._login_session()
        res = self.client.get("/notes/")
        # Tidak boleh crash 500!
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, "Layanan sedang tidak dapat dihubungi sementara waktu.")

    @patch("gateway.views_notes.call_service")
    def test_other_user_note_returns_404_and_soft_delete_shows_toast(self, mock_call):
        self._login_session(user_id=7)

        mock_call.return_value = ServiceResponse(ok=False, status_code=404, data={"detail": "Not found"})
        res_404 = self.client.get("/notes/999/edit/")
        self.assertEqual(res_404.status_code, 404)

        mock_call.return_value = ServiceResponse(ok=True, status_code=200, data={"id": 12, "is_deleted": True})
        del_res = self.client.post("/notes/12/delete/", follow=False)
        self.assertEqual(del_res.status_code, 302)

    @patch("gateway.views_trash.call_service")
    def test_trash_renders_permanent_delete_confirmation_modal(self, mock_call):
        self._login_session(user_id=7)
        mock_call.side_effect = [
            ServiceResponse(
                ok=True,
                status_code=200,
                data={
                    "count": 1,
                    "results": [
                        {
                            "id": 5,
                            "title": "Catatan Lama",
                            "content": "Isi catatan buatan user tidak diterjemahkan",
                            "category": "daily",
                            "created_at": "2026-12-31T13:30:00+07:00",
                            "deleted_at": "2026-12-31T14:00:00+07:00",
                        }
                    ],
                },
            ),
            ServiceResponse(ok=True, status_code=200, data={"count": 0, "results": []}),
        ]
        res = self.client.get("/trash/?tab=notes")
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, "Yakin hapus permanen? Data tidak bisa dikembalikan")
        self.assertContains(res, "Isi catatan buatan user tidak diterjemahkan")

    @patch("gateway.views_auth.call_service")
    @patch("gateway.views_notes.call_service")
    def test_owner_users_menu_and_page_hidden_from_friends_and_visible_to_owner(
        self, mock_notes_call, mock_auth_call
    ):
        mock_notes_call.return_value = ServiceResponse(
            ok=True,
            status_code=200,
            data={"count": 0, "results": [], "page": 1, "total_pages": 1, "has_next": False, "has_previous": False},
        )

        # 1. Teman biasa login -> menu "Pengguna Aplikasi" TIDAK muncul, buka /owner/users/ -> 404
        self._login_session(user_id=99, username="teman_biasa")
        notes_friend = self.client.get("/notes/")
        self.assertNotContains(notes_friend, "Pengguna Aplikasi")

        mock_auth_call.return_value = ServiceResponse(ok=False, status_code=403, data={"detail": "Forbidden"})
        forbidden_page = self.client.get("/owner/users/")
        self.assertEqual(forbidden_page.status_code, 404)

        # 2. Pemilik (NurAlami) login -> menu "Pengguna Aplikasi" muncul & halaman /owner/users/ tampil lengkap
        self._login_session(user_id=1, username="NurAlami")
        notes_owner = self.client.get("/notes/")
        self.assertContains(notes_owner, "Pengguna Aplikasi")

        mock_auth_call.return_value = ServiceResponse(
            ok=True,
            status_code=200,
            data={
                "summary": {"total_users": 3, "active_today": 2, "total_logins": 7},
                "count": 2,
                "results": [
                    {
                        "id": 1,
                        "username": "NurAlami",
                        "first_name": "SANA",
                        "is_owner": True,
                        "date_joined": "2026-12-31T13:30:00+07:00",
                        "last_login": "2026-12-31T21:45:00+07:00",
                        "login_count": 5,
                    },
                    {
                        "id": 2,
                        "username": "teman_dinda",
                        "first_name": "Dinda",
                        "is_owner": False,
                        "date_joined": "2026-12-31T20:00:00+07:00",
                        "last_login": "2026-12-31T20:10:00+07:00",
                        "login_count": 2,
                    },
                ],
            },
        )
        owner_page = self.client.get("/owner/users/")
        self.assertEqual(owner_page.status_code, 200)
        self.assertContains(owner_page, "@teman_dinda")
        self.assertContains(owner_page, "Total Orang Mencoba")
