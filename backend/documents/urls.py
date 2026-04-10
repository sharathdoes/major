from django.urls import path

from .views import (
    DocumentDeleteAPIView,
    DocumentDetailAPIView,
    DocumentListAPIView,
    DocumentUploadAPIView,
)


urlpatterns = [
    path("documents/", DocumentListAPIView.as_view(), name="document-list"),
    path("documents/upload/", DocumentUploadAPIView.as_view(), name="document-upload"),
    path("documents/<int:document_id>/", DocumentDetailAPIView.as_view(), name="document-detail"),
    path("documents/<int:document_id>/delete/", DocumentDeleteAPIView.as_view(), name="document-delete"),
]
