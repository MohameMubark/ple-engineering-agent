"""
PLE Engineering Agent — tools/excel_reader.py

Generalized Excel reader. Extracts sheets, tables, and cell values from any
workbook. No project-specific column names or values are hardcoded.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import openpyxl


class ExcelReader:
    def read_directory(self, directory: str) -> dict[str, Any]:
        """Read every .xlsx/.xls file in a directory (recursive)."""
        results: dict[str, Any] = {}
        base = Path(directory)
        if not base.exists():
            return results
        for path in sorted(base.rglob("*")):
            if path.is_file() and path.suffix.lower() in (".xlsx", ".xls"):
                rel = str(path.relative_to(base))
                results[rel] = self.read_file(str(path))
        return results

    def read_file(self, file_path: str, sheet_name: str | None = None) -> dict[str, Any]:
        """Read a single workbook into a dict of sheet_name -> rows."""
        workbook = openpyxl.load_workbook(file_path, data_only=True)
        sheets: dict[str, Any] = {}
        target_sheets = [sheet_name] if sheet_name else workbook.sheetnames
        for name in target_sheets:
            if name in workbook.sheetnames:
                sheet = workbook[name]
                sheets[name] = self._sheet_to_rows(sheet)
        workbook.close()
        return {"file": file_path, "sheets": sheets}

    def extract_table(
        self,
        file_path: str,
        sheet_name: str | None = None,
        table_range: str | None = None,
    ) -> list[list[Any]]:
        """Extract a rectangular range as list of rows."""
        workbook = openpyxl.load_workbook(file_path, data_only=True)
        sheet = workbook[sheet_name] if sheet_name else workbook.active
        if table_range:
            rows = sheet[table_range]
        else:
            rows = sheet.iter_rows(values_only=True)
        data = [[cell for cell in row] for row in rows]
        workbook.close()
        return data

    @staticmethod
    def _sheet_to_rows(sheet) -> list[list[Any]]:
        return [[cell for cell in row] for row in sheet.iter_rows(values_only=True)]
