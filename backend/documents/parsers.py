from pathlib import Path

from PyPDF2 import PdfReader


class DocumentParser:
    @staticmethod
    def parse_document(file_path: str, file_type: str) -> str:
        normalized = (file_type or Path(file_path).suffix.lstrip(".")).lower()

        if normalized == "pdf":
            return DocumentParser._parse_pdf(file_path)
        if normalized in {"txt", "md"}:
            return Path(file_path).read_text(encoding="utf-8", errors="ignore")
        raise ValueError(f"Unsupported file type: {normalized}")

    @staticmethod
    def _parse_pdf(file_path: str) -> str:
        reader = PdfReader(file_path)
        pages = [page.extract_text() or "" for page in reader.pages]
        return "\n".join(pages).strip()
