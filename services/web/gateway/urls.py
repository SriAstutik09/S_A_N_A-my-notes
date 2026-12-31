from django.urls import path
from django.views.generic.base import RedirectView

from .views_auth import (
    health_view,
    login_view,
    logout_view,
    owner_users_view,
    register_view,
    set_language_view,
    set_theme_view,
)
from .views_finance import (
    finance_dashboard_view,
    transaction_create_view,
    transaction_edit_view,
    transaction_soft_delete_view,
)
from .views_notes import note_create_view, note_edit_view, note_soft_delete_view, notes_list_view
from .views_trash import (
    note_permanent_delete_view,
    note_restore_view,
    transaction_permanent_delete_view,
    transaction_restore_view,
    trash_view,
)

urlpatterns = [
    path("favicon.ico", RedirectView.as_view(url="/static/img/favicon.svg?v=2", permanent=False), name="favicon"),
    path("health/", health_view, name="health"),
    path("set-language/", set_language_view, name="set_language"),
    path("set-theme/", set_theme_view, name="set_theme"),
    # Auth
    path("register/", register_view, name="register"),
    path("login/", login_view, name="login"),
    path("logout/", logout_view, name="logout"),
    # Notes (default home + /S_A_N_A/ + /notes/)
    path("", notes_list_view, name="home"),
    path("S_A_N_A/", notes_list_view, name="sana_home"),
    path("notes/", notes_list_view, name="notes_list"),
    path("notes/create/", note_create_view, name="note_create"),
    path("notes/<int:note_id>/edit/", note_edit_view, name="note_edit"),
    path("notes/<int:note_id>/delete/", note_soft_delete_view, name="note_delete"),
    # Finance
    path("finance/", finance_dashboard_view, name="finance_dashboard"),
    path("finance/create/", transaction_create_view, name="transaction_create"),
    path("finance/<int:tx_id>/edit/", transaction_edit_view, name="transaction_edit"),
    path("finance/<int:tx_id>/delete/", transaction_soft_delete_view, name="transaction_delete"),
    # Trash
    path("trash/", trash_view, name="trash"),
    path("trash/notes/<int:note_id>/restore/", note_restore_view, name="note_restore"),
    path("trash/notes/<int:note_id>/permanent-delete/", note_permanent_delete_view, name="note_permanent_delete"),
    path("trash/finance/<int:tx_id>/restore/", transaction_restore_view, name="transaction_restore"),
    path("trash/finance/<int:tx_id>/permanent-delete/",
        transaction_permanent_delete_view,
        name="transaction_permanent_delete",
    ),
    # Owner Only — Statistik & Daftar Pengguna
    path("owner/users/", owner_users_view, name="owner_users"),
]
