from django.contrib import admin

from .models import Document, DocumentChunk


@admin.register(Document)
class DocumentAdmin(admin.ModelAdmin):
    list_display = ("id", "title", "user", "file_type", "processed", "chunk_count", "created_at")
    list_filter = ("file_type", "processed")
    search_fields = ("title", "user__username")


@admin.register(DocumentChunk)
class DocumentChunkAdmin(admin.ModelAdmin):
    list_display = ("id", "document", "chunk_index", "embedding_id", "created_at")
    search_fields = ("document__title", "embedding_id")
