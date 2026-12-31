from django.urls import include, path
from notes.views import health_view

urlpatterns = [
    path("health/", health_view, name="health"),
    path("api/notes/", include("notes.urls")),
]
