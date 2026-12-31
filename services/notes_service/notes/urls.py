from django.urls import path
from .views import (
    NoteDetailUpdateAPIView,
    NoteListCreateAPIView,
    NotePermanentDeleteAPIView,
    NoteRestoreAPIView,
    NoteSoftDeleteAPIView,
    NoteTrashListAPIView,
)

urlpatterns = [
    path("", NoteListCreateAPIView.as_view(), name="note-list-create"),
    path("trash/", NoteTrashListAPIView.as_view(), name="note-trash-list"),
    path("<int:pk>/", NoteDetailUpdateAPIView.as_view(), name="note-detail-update"),
    path("<int:pk>/soft-delete/", NoteSoftDeleteAPIView.as_view(), name="note-soft-delete"),
    path("<int:pk>/restore/", NoteRestoreAPIView.as_view(), name="note-restore"),
    path("<int:pk>/permanent/", NotePermanentDeleteAPIView.as_view(), name="note-permanent-delete"),
]
