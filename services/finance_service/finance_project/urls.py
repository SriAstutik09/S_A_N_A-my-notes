from django.urls import include, path
from ledger.views import health_view

urlpatterns = [
    path("health/", health_view, name="health"),
    path("api/finance/", include("ledger.urls")),
]
