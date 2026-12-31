from django.urls import path
from .views import (
    FinanceSummaryAPIView,
    TransactionDetailUpdateAPIView,
    TransactionListCreateAPIView,
    TransactionPermanentDeleteAPIView,
    TransactionRestoreAPIView,
    TransactionSoftDeleteAPIView,
    TransactionTrashListAPIView,
)

urlpatterns = [
    path("summary/", FinanceSummaryAPIView.as_view(), name="finance-summary"),
    path("transactions/", TransactionListCreateAPIView.as_view(), name="transaction-list-create"),
    path("trash/", TransactionTrashListAPIView.as_view(), name="transaction-trash-list"),
    path("transactions/<int:pk>/", TransactionDetailUpdateAPIView.as_view(), name="transaction-detail-update"),
    path("transactions/<int:pk>/soft-delete/", TransactionSoftDeleteAPIView.as_view(), name="transaction-soft-delete"),
    path("transactions/<int:pk>/restore/", TransactionRestoreAPIView.as_view(), name="transaction-restore"),
    path(
        "transactions/<int:pk>/permanent/",
        TransactionPermanentDeleteAPIView.as_view(),
        name="transaction-permanent-delete",
    ),
]
