from django.urls import path
from .views import LoginAPIView, MeAPIView, OwnerUsersListAPIView, RegisterAPIView

urlpatterns = [
    path("register/", RegisterAPIView.as_view(), name="auth-register"),
    path("login/", LoginAPIView.as_view(), name="auth-login"),
    path("me/", MeAPIView.as_view(), name="auth-me"),
    path("owner/users/", OwnerUsersListAPIView.as_view(), name="auth-owner-users"),
]
