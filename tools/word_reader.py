"""
PLE Engineering Agent — tools/word_reader.py

Generalized Word document reader. Extracts paragraphs, tables, headings,
and metadata from any .docx file using python-docx.
No project-specific content is hardcoded.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

try:
    from docx import Document  # type: ignore
except ImportError:  # pragma: no cover
    Document = None  # type: ignore


class WordReader:
    def read_directory(self, directory: str) -> dict[str, Any]:
        """Read every .docx file in a directory (recursive)."""
        results: dict[str, Any] = {}
        base = Path(directory)
        if not base.exists():
            return results
        for path in sorted(base.rglob("*")):
            if path.is_file() and path.suffix.lower() == ".docx":
                rel = str(path.relative_to(base))
                results[rel] = self.read_file(str(path))
        return results

    def read_file(self, file_path: str) -> dict[str, Any]:
        """Extract all content from a single Word document."""
        if Document is None:
            return {"error": "python-docx not installed", "file": file_path}

        try:
            doc = Document(file_path)
        except Exception as exc:  # noqa: BLE001
            return {"error": str(exc), "file": file_path}

        paragraphs: list[dict[str, Any]] = []
        for i, para in enumerate(doc.paragraphs):
            if para.text.strip():
                paragraphs.append(
                    {
                        "index": i,
                        "text": para.text,
                        "style": para.style.name if para.style else "Normal",
                    }
                )

        tables: list[dict[str, Any]] = []
        for ti, table in enumerate(doc.tables):
            table_data: list[list[str]] = []
            for row in table.rows:
                table_data.append([cell.text for cell in row.cells])
            tables.append(
                {
                    "index": ti,
                    "rows": table_data,
                }
            )

        # Core properties
        cp = doc.core_properties
        metadata = {
            "title": cp.title or "",
            "author": cp.author or "",
            "subject": cp.subject or "",
            "created": str(cp.created) if cp.created else "",
            "modified": str(cp.modified) if cp.modified else "",
        }

        return {
            "file": file_path,
            "paragraphs": paragraphs,
            "tables": tables,
            "metadata": metadata,
            "paragraph_count": len(paragraphs),
            "table_count": len(tables),
        }
