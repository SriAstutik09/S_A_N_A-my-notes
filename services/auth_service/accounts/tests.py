from __future__ import annotations

import time
import jwt
from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

User = get_user_model()


def make_jwt(aud: str = "auth_service", user_id: int | None = None, exp_offset: int = 60, secret: str | None = None) -> str:
    now = int(time.time())
    payload = {
        "iss": "web",
        "aud": aud,
        "iat": now,
        "exp": now + exp_offset,
    }
    if user_id is not None:
        payload["user_id"] = user_id
    return jwt.encode(payload, secret or settings.INTERNAL_JWT_SECRET, algorithm="HS256")


class AuthServiceTests(TestCase):
    def setUp(self):
        self.client = APIClient()

    def _headers(self, token: str) -> dict:
        return {"HTTP_AUTHORIZATION": f"Bearer {token}"}

    def test_health_endpoint(self):
        res = self.client.get("/health/")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()["status"], "ok")

    def test_register_and_login_require_internal_service_jwt(self):
        res_no_token = self.client.post("/api/auth/register/", {"username": "ayu", "password": "PasswordKuat123!"}, format="json")
        self.assertEqual(res_no_token.status_code, 401)

        wrong_aud = make_jwt(aud="notes_service")
        res_wrong_aud = self.client.post(
            "/api/auth/register/",
            {"username": "ayu", "password": "PasswordKuat123!"},
            format="json",
            **self._headers(wrong_aud),
        )
        self.assertEqual(res_wrong_aud.status_code, 403)

        expired = make_jwt(aud="auth_service", exp_offset=-30)
        res_expired = self.client.post(
            "/api/auth/login/",
            {"username": "ayu", "password": "PasswordKuat123!"},
            format="json",
            **self._headers(expired),
        )
        self.assertEqual(res_expired.status_code, 401)

    def test_register_hashes_password_and_login_succeeds(self):
        svc_token = make_jwt(aud="auth_service")
        res = self.client.post(
            "/api/auth/register/",
            {
                "username": "nabila",
                "email": "nabila@example.com",
                "first_name": "Nabila Putri",
                "password": "BukuCatatan2026!",
                "password_confirm": "BukuCatatan2026!",
            },
            format="json",
            **self._headers(svc_token),
        )
        self.assertEqual(res.status_code, 201)
        user = User.objects.get(username="nabila")
        self.assertNotEqual(user.password, "BukuCatatan2026!")
        self.assertTrue(user.check_password("BukuCatatan2026!"))

        # Login berhasil
        res_login = self.client.post(
            "/api/auth/login/",
            {"username": "NABILA", "password": "BukuCatatan2026!"},
            format="json",
            **self._headers(svc_token),
        )
        self.assertEqual(res_login.status_code, 200)
        self.assertEqual(res_login.json()["id"], user.id)

    def test_me_reads_user_id_strictly_from_jwt(self):
        u1 = User.objects.create_user(username="user_satu", password="BukuCatatan2026!")
        u2 = User.objects.create_user(username="user_dua", password="BukuCatatan2026!")

        token_u1 = make_jwt(aud="auth_service", user_id=u1.id)
        # Meskipun query param mengirim user_id milik u2, service wajib hanya memakai user_id dari JWT
        res = self.client.get(f"/api/auth/me/?user_id={u2.id}", **self._headers(token_u1))
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()["id"], u1.id)
        self.assertEqual(res.json()["username"], "user_satu")

    def test_login_rate_limiting_blocks_brute_force(self):
        User.objects.create_user(username="ratelimit_user", password="BukuCatatan2026!")
        svc_token = make_jwt(aud="auth_service")

        for _ in range(5):
            r = self.client.post(
                "/api/auth/login/",
                {"username": "ratelimit_user", "password": "SalahPassword123!", "client_ip": "10.0.0.9"},
                format="json",
                **self._headers(svc_token),
            )
            self.assertEqual(r.status_code, 401)

        blocked = self.client.post(
            "/api/auth/login/",
            {"username": "ratelimit_user", "password": "BukuCatatan2026!", "client_ip": "10.0.0.9"},
            format="json",
            **self._headers(svc_token),
        )
        self.assertEqual(blocked.status_code, 429)

    def test_owner_users_endpoint_only_accessible_by_owner_and_hides_passwords(self):
        svc_token = make_jwt(aud="auth_service")
        # Owner (username NurAlami sesuai OWNER_USERNAMES)
        r_owner = self.client.post(
            "/api/auth/register/",
            {
                "username": "NurAlami",
                "first_name": "Sri Astutik Nur Alami",
                "password": "BukuCatatan2026!",
                "password_confirm": "BukuCatatan2026!",
            },
            format="json",
            **self._headers(svc_token),
        )
        self.assertEqual(r_owner.status_code, 201)
        self.assertTrue(r_owner.json()["is_owner"])
        owner_id = r_owner.json()["id"]

        # Teman biasa
        r_friend = self.client.post(
            "/api/auth/register/",
            {
                "username": "teman_dinda",
                "first_name": "Dinda",
                "password": "BukuCatatan2026!",
                "password_confirm": "BukuCatatan2026!",
            },
            format="json",
            **self._headers(svc_token),
        )
        self.assertEqual(r_friend.status_code, 201)
        self.assertFalse(r_friend.json()["is_owner"])
        friend_id = r_friend.json()["id"]

        # Teman biasa TIDAK BISA mengakses daftar user (403)
        friend_jwt = make_jwt(aud="auth_service", user_id=friend_id)
        res_forbidden = self.client.get("/api/auth/owner/users/", **self._headers(friend_jwt))
        self.assertEqual(res_forbidden.status_code, 403)

        # Owner BISA melihat jumlah pemakai & daftar username tanpa ada field password
        owner_jwt = make_jwt(aud="auth_service", user_id=owner_id)
        res_ok = self.client.get("/api/auth/owner/users/", **self._headers(owner_jwt))
        self.assertEqual(res_ok.status_code, 200)
        payload = res_ok.json()
        self.assertEqual(payload["summary"]["total_users"], 2)
        usernames = [item["username"] for item in payload["results"]]
        self.assertIn("NurAlami", usernames)
        self.assertIn("teman_dinda", usernames)
        for item in payload["results"]:
            self.assertNotIn("password", item)
