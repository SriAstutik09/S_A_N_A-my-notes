from __future__ import annotations

from datetime import datetime, time
from zoneinfo import ZoneInfo

from django.core.paginator import Paginator
from django.db import connection
from django.db.models import Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.utils.dateparse import parse_date
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from .jwt_utils import require_user_jwt
from .models import Note
from .serializers import NoteSerializer

WIB_TZ = ZoneInfo("Asia/Jakarta")
VALID_CATEGORIES = {c[0] for c in Note.CATEGORY_CHOICES}


def health_view(_request):
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
        return JsonResponse({"status": "ok", "service": "notes_service"}, status=200)
    except Exception as exc:
        return JsonResponse({"status": "error", "service": "notes_service", "detail": str(exc)}, status=503)


def paginate_queryset(queryset, request, default_size: int = 9):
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
        "results": NoteSerializer(page_obj.object_list, many=True).data,
    }


class NoteListCreateAPIView(APIView):
    @require_user_jwt
    def get(self, request):
        qs = Note.objects.filter(user_id=request.jwt_user_id, is_deleted=False)

        q = (request.query_params.get("q") or "").strip()
        if q:
            qs = qs.filter(Q(title__icontains=q) | Q(content__icontains=q))

        category = (request.query_params.get("category") or "").strip().lower()
        if category in VALID_CATEGORIES:
            qs = qs.filter(category=category)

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
        data = paginate_queryset(qs, request, default_size=9)
        data["trash_count"] = Note.objects.filter(user_id=request.jwt_user_id, is_deleted=True).count()
        return Response(data, status=status.HTTP_200_OK)

    @require_user_jwt
    def post(self, request):
        serializer = NoteSerializer(data=request.data)
        if not serializer.is_valid():
            return Response({"errors": serializer.errors}, status=status.HTTP_400_BAD_REQUEST)
        # Paksa user_id dari JWT token, tidak pernah dari body request
        note = serializer.save(user_id=request.jwt_user_id)
        return Response(NoteSerializer(note).data, status=status.HTTP_201_CREATED)


class NoteDetailUpdateAPIView(APIView):
    @require_user_jwt
    def get(self, request, pk: int):
        note = get_object_or_404(Note, pk=pk, user_id=request.jwt_user_id, is_deleted=False)
        return Response(NoteSerializer(note).data, status=status.HTTP_200_OK)

    @require_user_jwt
    def put(self, request, pk: int):
        return self._update(request, pk, partial=False)

    @require_user_jwt
    def patch(self, request, pk: int):
        return self._update(request, pk, partial=True)

    def _update(self, request, pk: int, partial: bool):
        note = get_object_or_404(Note, pk=pk, user_id=request.jwt_user_id, is_deleted=False)
        serializer = NoteSerializer(note, data=request.data, partial=partial)
        if not serializer.is_valid():
            return Response({"errors": serializer.errors}, status=status.HTTP_400_BAD_REQUEST)
        updated_note = serializer.save(user_id=request.jwt_user_id)
        return Response(NoteSerializer(updated_note).data, status=status.HTTP_200_OK)


class NoteSoftDeleteAPIView(APIView):
    @require_user_jwt
    def post(self, request, pk: int):
        note = get_object_or_404(Note, pk=pk, user_id=request.jwt_user_id, is_deleted=False)
        note.soft_delete()
        return Response(NoteSerializer(note).data, status=status.HTTP_200_OK)


class NoteTrashListAPIView(APIView):
    @require_user_jwt
    def get(self, request):
        qs = Note.objects.filter(user_id=request.jwt_user_id, is_deleted=True).order_by("-deleted_at", "-id")
        data = paginate_queryset(qs, request, default_size=20)
        return Response(data, status=status.HTTP_200_OK)


class NoteRestoreAPIView(APIView):
    @require_user_jwt
    def post(self, request, pk: int):
        note = get_object_or_404(Note, pk=pk, user_id=request.jwt_user_id, is_deleted=True)
        note.restore()
        return Response(NoteSerializer(note).data, status=status.HTTP_200_OK)


class NotePermanentDeleteAPIView(APIView):
    @require_user_jwt
    def delete(self, request, pk: int):
        note = get_object_or_404(Note, pk=pk, user_id=request.jwt_user_id)
        if not note.is_deleted:
            return Response(
                {"detail": "Hapus permanen hanya berlaku untuk catatan yang sudah berada di Sampah."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        note.delete()
        return Response({"deleted": True, "id": pk}, status=status.HTTP_200_OK)
