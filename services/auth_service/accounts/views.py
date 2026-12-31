from __future__ import annotations

from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

from django.conf import settings
from django.contrib.auth import authenticate, get_user_model
from django.db import connection
from django.db.models import F, Q, Sum
from django.http import JsonResponse
from django.utils import timezone
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from .jwt_utils import require_service_jwt
from .models import LoginAttempt, UserLoginStat
from .serializers import LoginSerializer, RegisterSerializer, UserSerializer, is_owner_user

User = get_user_model()
WIB_TZ = ZoneInfo("Asia/Jakarta")


def _record_user_login(user) -> None:
    now = timezone.now()
    user.last_login = now
    user.save(update_fields=["last_login"])
    stat, created = UserLoginStat.objects.get_or_create(
        user=user,
        defaults={"login_count": 1, "last_login_at": now},
    )
    if not created:
        UserLoginStat.objects.filter(pk=stat.pk).update(
            login_count=F("login_count") + 1,
            last_login_at=now,
        )


def health_view(_request):
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
        return JsonResponse({"status": "ok", "service": "auth_service"}, status=200)
    except Exception as exc:
        return JsonResponse({"status": "error", "service": "auth_service", "detail": str(exc)}, status=503)


class RegisterAPIView(APIView):
    @require_service_jwt(require_user=False)
    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        if not serializer.is_valid():
            return Response({"errors": serializer.errors}, status=status.HTTP_400_BAD_REQUEST)
        user = serializer.save()
        # Karena registrasi langsung masuk ke aplikasi, catat login pertama
        _record_user_login(user)
        return Response(UserSerializer(user).data, status=status.HTTP_201_CREATED)


class LoginAPIView(APIView):
    @require_service_jwt(require_user=False)
    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        if not serializer.is_valid():
            return Response({"errors": serializer.errors}, status=status.HTTP_400_BAD_REQUEST)

        raw_identifier = serializer.validated_data["username"].strip()
        identifier_key = raw_identifier.lower()
        password = serializer.validated_data["password"]
        client_ip = serializer.validated_data.get("client_ip", "").strip()

        window_seconds = settings.LOGIN_RATE_LIMIT_WINDOW_SECONDS
        max_attempts = settings.LOGIN_RATE_LIMIT_MAX_ATTEMPTS
        cutoff = timezone.now() - timedelta(seconds=window_seconds)

        LoginAttempt.objects.filter(created_at__lt=cutoff).delete()
        recent_failures = LoginAttempt.objects.filter(
            identifier=identifier_key,
            created_at__gte=cutoff,
        ).count()
        if client_ip:
            ip_failures = LoginAttempt.objects.filter(
                ip_address=client_ip,
                created_at__gte=cutoff,
            ).count()
            recent_failures = max(recent_failures, ip_failures)

        if recent_failures >= max_attempts:
            return Response(
                {
                    "code": "rate_limited",
                    "detail": "Terlalu banyak percobaan login yang gagal. Silakan tunggu beberapa menit lalu coba lagi.",
                    "retry_after_seconds": window_seconds,
                },
                status=status.HTTP_429_TOO_MANY_REQUESTS,
            )

        target_username = raw_identifier
        matched_user = User.objects.filter(username__iexact=raw_identifier).first()
        if matched_user is None and "@" in raw_identifier:
            matched_user = User.objects.filter(email__iexact=raw_identifier).first()
        if matched_user is not None:
            target_username = matched_user.username

        user = authenticate(request, username=target_username, password=password)
        if user is None or not user.is_active:
            LoginAttempt.objects.create(identifier=identifier_key, ip_address=client_ip)
            return Response(
                {"code": "invalid_credentials", "detail": "Username atau password tidak sesuai."},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        LoginAttempt.objects.filter(identifier=identifier_key).delete()
        _record_user_login(user)
        return Response(UserSerializer(user).data, status=status.HTTP_200_OK)


class MeAPIView(APIView):
    @require_service_jwt(require_user=True)
    def get(self, request):
        user_id = request.jwt_user_id
        user = User.objects.filter(pk=user_id, is_active=True).first()
        if user is None:
            return Response({"detail": "User tidak ditemukan."}, status=status.HTTP_404_NOT_FOUND)
        return Response(UserSerializer(user).data, status=status.HTTP_200_OK)


class OwnerUsersListAPIView(APIView):
    """
    Endpoint khusus Pemilik Aplikasi (Owner).
    Menampilkan jumlah pengguna dan daftar username yang pernah mendaftar/login
    TANPA pernah mengirim password maupun hash password.
    User biasa (teman) yang memanggil endpoint ini ditolak dengan 403.
    """

    @require_service_jwt(require_user=True)
    def get(self, request):
        caller = User.objects.filter(pk=request.jwt_user_id, is_active=True).first()
        if not is_owner_user(caller):
            return Response(
                {"detail": "Halaman ini khusus untuk pemilik aplikasi."},
                status=status.HTTP_403_FORBIDDEN,
            )

        all_users = User.objects.filter(is_active=True).select_related("login_stat")
        total_users = all_users.count()

        now_wib = timezone.now().astimezone(WIB_TZ)
        start_today_wib = datetime.combine(now_wib.date(), time.min, tzinfo=WIB_TZ)
        active_today = all_users.filter(
            Q(last_login__gte=start_today_wib) | Q(date_joined__gte=start_today_wib)
        ).count()

        stat_sum = UserLoginStat.objects.filter(user__is_active=True).aggregate(total=Sum("login_count"))["total"] or 0
        total_logins = max(stat_sum, total_users)

        q = (request.query_params.get("q") or "").strip()
        filtered_qs = all_users
        if q:
            filtered_qs = filtered_qs.filter(Q(username__icontains=q) | Q(first_name__icontains=q))

        filtered_qs = filtered_qs.order_by("-last_login", "-date_joined")

        users_payload = []
        for u in filtered_qs:
            stat = getattr(u, "login_stat", None)
            last_seen = (stat.last_login_at if stat and stat.last_login_at else None) or u.last_login or u.date_joined
            count_val = stat.login_count if stat and stat.login_count > 0 else (1 if u.last_login or u.date_joined else 0)
            users_payload.append(
                {
                    "id": u.id,
                    "username": u.username,
                    "first_name": u.first_name,
                    "is_owner": is_owner_user(u),
                    "date_joined": u.date_joined.isoformat() if u.date_joined else None,
                    "last_login": last_seen.isoformat() if last_seen else None,
                    "login_count": count_val,
                }
            )

        return Response(
            {
                "summary": {
                    "total_users": total_users,
                    "active_today": active_today,
                    "total_logins": total_logins,
                },
                "count": len(users_payload),
                "results": users_payload,
            },
            status=status.HTTP_200_OK,
        )
