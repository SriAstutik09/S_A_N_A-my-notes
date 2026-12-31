from django.urls import include, path
from accounts.views import health_view

urlpatterns = [
    path("health/", health_view, name="health"),
    path("api/auth/", include("accounts.urls")),
]
