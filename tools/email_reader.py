"""
PLE Engineering Agent — tools/email_reader.py

Generalized email reader. Parses .eml and .msg files to extract
message content, attachments, dates, and revision history.
Uses the built-in email module (no external dependencies for .eml).
"""

from __future__ import annotations

from email import policy
from email.parser import BytesParser
from pathlib import Path
from typing import Any


class EmailReader:
    def read_directory(self, directory: str) -> dict[str, Any]:
        """Read every .eml/.msg file in a directory (recursive)."""
        results: dict[str, Any] = {}
        base = Path(directory)
        if not base.exists():
            return results
        for path in sorted(base.rglob("*")):
            if path.is_file() and path.suffix.lower() in (".eml", ".msg"):
                rel = str(path.relative_to(base))
                results[rel] = self.read_file(str(path))
        return results

    def read_file(self, file_path: str) -> dict[str, Any]:
        """Parse a single email file and extract content."""
        path = Path(file_path)
        if not path.exists():
            return {"error": "file not found", "file": file_path}

        try:
            with open(path, "rb") as f:
                msg = BytesParser(policy=policy.default).parse(f)
        except Exception as exc:  # noqa: BLE001
            return {"error": str(exc), "file": file_path}

        # Extract headers
        headers = {
            "from": msg.get("from", ""),
            "to": msg.get("to", ""),
            "cc": msg.get("cc", ""),
            "subject": msg.get("subject", ""),
            "date": msg.get("date", ""),
            "message_id": msg.get("message-id", ""),
        }

        # Extract body
        body_text = ""
        body_html = ""
        attachments: list[dict[str, Any]] = []

        for part in msg.iter_parts():
            content_type = part.get_content_type()
            disposition = part.get_content_disposition()

            if disposition == "attachment":
                filename = part.get_filename()
                payload = part.get_payload(decode=True) or b""
                attachments.append(
                    {
                        "filename": filename or "",
                        "content_type": content_type,
                        "size": len(payload),
                    }
                )
            elif content_type == "text/plain":
                body_text = part.get_content()
            elif content_type == "text/html":
                body_html = part.get_content()

        return {
            "file": file_path,
            "headers": headers,
            "body_text": body_text,
            "body_html": body_html,
            "attachments": attachments,
            "attachment_count": len(attachments),
        }
