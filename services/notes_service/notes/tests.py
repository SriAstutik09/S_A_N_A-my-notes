from __future__ import annotations

import time
import jwt
from django.conf import settings
from django.test import TestCase
from rest_framework.test import APIClient

from .models import Note


def make_jwt(user_id: int, aud: str = "notes_service", exp_offset: int = 60) -> str:
    now = int(time.time())
    return jwt.encode(
        {"iss": "web", "aud": aud, "user_id": user_id, "iat": now, "exp": now + exp_offset},
        settings.INTERNAL_JWT_SECRET,
        algorithm="HS256",
    )


class NotesServiceTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.token_u1 = make_jwt(user_id=101)
        self.token_u2 = make_jwt(user_id=202)

    def _auth(self, token: str) -> dict:
        return {"HTTP_AUTHORIZATION": f"Bearer {token}"}

    def test_crud_search_filter_and_pagination(self):
        for i in range(11):
            cat = "idea" if i % 2 == 0 else "daily"
            res = self.client.post(
                "/api/notes/",
                {"title": f"Catatan Ke-{i}", "content": f"Isi rahasia nomor {i}", "category": cat, "user_id": 9999},
                format="json",
                **self._auth(self.token_u1),
            )
            self.assertEqual(res.status_code, 201)
            # Pastikan user_id di body (9999) diabaikan dan tetap memakai user_id token (101)
            self.assertEqual(res.json()["user_id"], 101)
            self.assertFalse(res.json()["is_edited"])

        # Pagination default 9 item per halaman
        list_res = self.client.get("/api/notes/", **self._auth(self.token_u1))
        self.assertEqual(list_res.status_code, 200)
        self.assertEqual(list_res.json()["count"], 11)
        self.assertEqual(len(list_res.json()["results"]), 9)
        self.assertTrue(list_res.json()["has_next"])

        # Filter kategori + pencarian
        idea_res = self.client.get("/api/notes/?category=idea&q=Ke-4", **self._auth(self.token_u1))
        self.assertEqual(idea_res.json()["count"], 1)
        self.assertEqual(idea_res.json()["results"][0]["title"], "Catatan Ke-4")

    def test_user_isolation_returns_404_for_other_users_notes(self):
        create_res = self.client.post(
            "/api/notes/",
            {"title": "Milik User 1", "content": "Sangat pribadi", "category": "daily"},
            format="json",
            **self._auth(self.token_u1),
        )
        note_id = create_res.json()["id"]

        # User 2 tidak bisa melihat, mengedit, soft-delete, restore, maupun hapus permanen
        self.assertEqual(self.client.get(f"/api/notes/{note_id}/", **self._auth(self.token_u2)).status_code, 404)
        self.assertEqual(
            self.client.patch(
                f"/api/notes/{note_id}/", {"title": "Bajak"}, format="json", **self._auth(self.token_u2)
            ).status_code,
            404,
        )
        self.assertEqual(
            self.client.post(f"/api/notes/{note_id}/soft-delete/", **self._auth(self.token_u2)).status_code,
            404,
        )
        self.assertEqual(
            self.client.delete(f"/api/notes/{note_id}/permanent/", **self._auth(self.token_u2)).status_code,
            404,
        )

    def test_soft_delete_restore_preserve_edited_status_and_permanent_delete_rule(self):
        c_res = self.client.post(
            "/api/notes/",
            {"title": "Catatan Awal", "content": "Belum diedit", "category": "task"},
            format="json",
            **self._auth(self.token_u1),
        )
        note_id = c_res.json()["id"]
        self.assertFalse(c_res.json()["is_edited"])

        # Hapus permanen sebelum masuk sampah harus ditolak (400)
        perm_fail = self.client.delete(f"/api/notes/{note_id}/permanent/", **self._auth(self.token_u1))
        self.assertEqual(perm_fail.status_code, 400)

        # Soft delete & restore pada catatan yang belum pernah diedit TIDAK boleh memunculkan is_edited=True
        sd_res = self.client.post(f"/api/notes/{note_id}/soft-delete/", **self._auth(self.token_u1))
        self.assertEqual(sd_res.status_code, 200)
        self.assertTrue(sd_res.json()["is_deleted"])
        self.assertFalse(sd_res.json()["is_edited"])

        rs_res = self.client.post(f"/api/notes/{note_id}/restore/", **self._auth(self.token_u1))
        self.assertEqual(rs_res.status_code, 200)
        self.assertFalse(rs_res.json()["is_deleted"])
        self.assertFalse(rs_res.json()["is_edited"])

        # Sekarang edit catatan -> is_edited menjadi True
        ed_res = self.client.patch(
            f"/api/notes/{note_id}/",
            {"title": "Catatan Diedit"},
            format="json",
            **self._auth(self.token_u1),
        )
        self.assertEqual(ed_res.status_code, 200)
        self.assertTrue(ed_res.json()["is_edited"])
        edited_ts = ed_res.json()["updated_at"]

        # Soft delete & restore kembali -> updated_at tetap persis edited_ts!
        self.client.post(f"/api/notes/{note_id}/soft-delete/", **self._auth(self.token_u1))
        rs_res2 = self.client.post(f"/api/notes/{note_id}/restore/", **self._auth(self.token_u1))
        self.assertEqual(rs_res2.json()["updated_at"], edited_ts)

        # Pindahkan lagi ke sampah lalu hapus permanen
        self.client.post(f"/api/notes/{note_id}/soft-delete/", **self._auth(self.token_u1))
        perm_ok = self.client.delete(f"/api/notes/{note_id}/permanent/", **self._auth(self.token_u1))
        self.assertEqual(perm_ok.status_code, 200)
        self.assertFalse(Note.objects.filter(pk=note_id).exists())
