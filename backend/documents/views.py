import os

from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from backend.dev_user import get_or_create_local_user
from retrieval.vector_store import VectorStore

from .models import Document
from .serializers import DocumentSerializer


class DocumentListAPIView(APIView):
    def get(self, request):
        user = get_or_create_local_user()
        documents = Document.objects.filter(user=user).order_by("-created_at")
        serializer = DocumentSerializer(documents, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)


class DocumentDetailAPIView(APIView):
    def get(self, request, document_id):
        user = get_or_create_local_user()
        document = get_object_or_404(Document, id=document_id, user=user)
        serializer = DocumentSerializer(document)
        return Response(serializer.data, status=status.HTTP_200_OK)


class DocumentUploadAPIView(APIView):
    def post(self, request):
        user = get_or_create_local_user()
        uploaded_file = request.FILES.get("file")
        if not uploaded_file:
            return Response({"error": "file is required"}, status=status.HTTP_400_BAD_REQUEST)

        ext = os.path.splitext(uploaded_file.name)[1].lower().lstrip(".")
        if ext not in {"pdf", "txt", "md"}:
            return Response(
                {"error": "Only pdf, txt, and md files are supported"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        title = request.data.get("title") or os.path.splitext(uploaded_file.name)[0]
        document = Document.objects.create(
            user=user,
            title=title,
            file=uploaded_file,
            file_type=ext,
            file_size=uploaded_file.size,
            processed=False,
        )
        serializer = DocumentSerializer(document)
        return Response(serializer.data, status=status.HTTP_201_CREATED)


class DocumentDeleteAPIView(APIView):
    def delete(self, request, document_id):
        user = get_or_create_local_user()
        document = get_object_or_404(Document, id=document_id, user=user)

        try:
            VectorStore().delete_document_chunks(document.id)
        except Exception:
            pass

        if document.file:
            document.file.delete(save=False)
        document.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
