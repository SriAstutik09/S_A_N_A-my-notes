from __future__ import annotations

from datetime import timedelta

from django.conf import settings
from django.contrib.auth import authenticate, get_user_model
from django.db import connection
from django.http import JsonResponse
from django.utils import timezone
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from .jwt_utils import require_service_jwt
from .models import LoginAttempt
from .serializers import LoginSerializer, RegisterSerializer, UserSerializer

User = get_user_model()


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

        # Bersihkan catatan kedaluwarsa secara berkala & hitung percobaan gagal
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

        # Dukung login dengan username (case-insensitive) atau email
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
        user.last_login = timezone.now()
        user.save(update_fields=["last_login"])
        return Response(UserSerializer(user).data, status=status.HTTP_200_OK)


class MeAPIView(APIView):
    @require_service_jwt(require_user=True)
    def get(self, request):
        # Ambil user_id MURNI dari JWT, tidak pernah dari URL atau query/body
        user_id = request.jwt_user_id
        user = User.objects.filter(pk=user_id, is_active=True).first()
        if user is None:
            return Response({"detail": "User tidak ditemukan."}, status=status.HTTP_404_NOT_FOUND)
        return Response(UserSerializer(user).data, status=status.HTTP_200_OK)
