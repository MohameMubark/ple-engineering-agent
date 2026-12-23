"""
PLE Engineering Agent — tools/pdf_reader.py

Generalized PDF reader. Extracts text and tables from any PDF using pdfplumber.
No project-specific content is hardcoded.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pdfplumber


class PDFReader:
    def extract_directory(self, directory: str) -> dict[str, Any]:
        """Extract text + tables from every PDF in a directory (recursive)."""
        results: dict[str, Any] = {}
        base = Path(directory)
        if not base.exists():
            return results
        for path in sorted(base.rglob("*")):
            if path.is_file() and path.suffix.lower() == ".pdf":
                rel = str(path.relative_to(base))
                results[rel] = self.extract_file(str(path))
        return results

    def extract_file(self, file_path: str) -> dict[str, Any]:
        """Extract all text and tables from a single PDF."""
        pages: list[dict[str, Any]] = []
        with pdfplumber.open(file_path) as pdf:
            for i, page in enumerate(pdf.pages):
                pages.append(
                    {
                        "page": i + 1,
                        "text": page.extract_text() or "",
                        "tables": page.extract_tables() or [],
                    }
                )
        return {"file": file_path, "pages": pages}
