"""
PLE Engineering Agent — tools/word_generator.py

Generalized Word document generator. Creates professional engineering
memos and reports as .docx files using python-docx.
No project-specific content is hardcoded — all content comes from parameters.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

try:
    from docx import Document  # type: ignore
    from docx.shared import Pt, Inches  # type: ignore
    from docx.enum.text import WD_ALIGN_PARAGRAPH  # type: ignore
except ImportError:  # pragma: no cover
    Document = None  # type: ignore


class WordGenerator:
    def generate_memo(
        self,
        title: str = "Engineering Memo",
        sections: list[dict[str, Any]] | None = None,
        output_path: str = "memo.docx",
    ) -> dict[str, Any]:
        """
        Generate a professional memo/document.

        sections: list of {"heading": str, "body": str, "type": "heading|body|table|bullet"}
        output_path: path where the .docx file will be written.

        Returns a dict with the output path and status.
        """
        if Document is None:
            return {"error": "python-docx not installed", "output_path": output_path}

        sections = sections or []

        doc = Document()

        # Title
        title_para = doc.add_heading(title, level=0)
        title_para.alignment = WD_ALIGN_PARAGRAPH.CENTER

        # Add a horizontal rule effect via a paragraph border
        doc.add_paragraph()

        for section in sections:
            section_type = section.get("type", "body")
            text = section.get("body", "")
            heading = section.get("heading", "")

            if section_type == "heading" and heading:
                doc.add_heading(heading, level=1)
            elif section_type == "body" and text:
                doc.add_paragraph(text)
            elif section_type == "bullet" and text:
                doc.add_paragraph(text, style="List Bullet")
            elif section_type == "table" and "data" in section:
                self._add_table(doc, section["data"], section.get("headers", []))

        # Ensure output directory exists
        out_path = Path(output_path)
        out_path.parent.mkdir(parents=True, exist_ok=True)

        doc.save(str(out_path))

        return {
            "status": "ok",
            "output_path": str(out_path),
            "sections": len(sections),
        }

    def generate_report(
        self,
        title: str,
        executive_summary: str,
        findings: list[dict[str, Any]],
        recommendations: list[str],
        output_path: str = "report.docx",
    ) -> dict[str, Any]:
        """
        Generate a formal engineering report.

        findings: list of {"heading": str, "body": str}
        recommendations: list of strings
        """
        if Document is None:
            return {"error": "python-docx not installed", "output_path": output_path}

        doc = Document()

        doc.add_heading(title, level=0)
        doc.add_paragraph()

        # Executive Summary
        doc.add_heading("Executive Summary", level=1)
        doc.add_paragraph(executive_summary)

        # Findings
        doc.add_heading("Findings", level=1)
        for finding in findings:
            doc.add_heading(finding.get("heading", "Finding"), level=2)
            doc.add_paragraph(finding.get("body", ""))

        # Recommendations
        doc.add_heading("Recommendations", level=1)
        for rec in recommendations:
            doc.add_paragraph(rec, style="List Bullet")

        out_path = Path(output_path)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        doc.save(str(out_path))

        return {
            "status": "ok",
            "output_path": str(out_path),
        }

    @staticmethod
    def _add_table(doc, data: list[list[Any]], headers: list[str] | None = None):
        """Add a table to the document."""
        if headers:
            rows = len(data) + 1
            cols = len(headers)
        else:
            rows = len(data)
            cols = len(data[0]) if data else 0

        table = doc.add_table(rows=rows, cols=cols)
        table.style = "Light Grid Accent 1"

        if headers:
            for j, h in enumerate(headers):
                table.rows[0].cells[j].text = str(h)
            for i, row in enumerate(data):
                for j, val in enumerate(row):
                    table.rows[i + 1].cells[j].text = str(val)
        else:
            for i, row in enumerate(data):
                for j, val in enumerate(row):
                    table.rows[i].cells[j].text = str(val)
