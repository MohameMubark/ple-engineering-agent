"""
PLE Engineering Agent — tools/cad_reader.py

Generalized CAD/BIM reader. Placeholder for IFC/DWG/DXF reading.
Install ifcopenshell to enable real IFC parsing.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any


class CADReader:
    def read_directory(self, directory: str) -> dict[str, Any]:
        """Scan a directory for CAD/BIM files and summarize them."""
        results: dict[str, Any] = {"files": [], "ifc_models": []}
        base = Path(directory)
        if not base.exists():
            return results
        for path in sorted(base.rglob("*")):
            if not path.is_file():
                continue
            ext = path.suffix.lower()
            rel = str(path.relative_to(base))
            results["files"].append({"path": rel, "type": ext, "bytes": path.stat().st_size})
            if ext == ".ifc":
                results["ifc_models"].append(rel)
        return results

    def read_ifc(self, file_path: str) -> dict[str, Any]:
        """Read a single IFC file (requires ifcopenshell)."""
        try:
            import ifcopenshell  # type: ignore

            model = ifcopenshell.open(file_path)
            return {
                "file": file_path,
                "schema": model.schema,
                "elements_by_type": {
                    e: len(model.by_type(e)) for e in ["IfcBuilding", "IfcSpace", "IfcPipeSegment", "IfcCableSegment"]
                },
            }
        except ImportError:
            return {"error": "ifcopenshell not installed", "file": file_path}
        except Exception as exc:  # noqa: BLE001
            return {"error": str(exc), "file": file_path}
