"""
PLE Engineering Agent — specialists/cost_estimation/__init__.py

Generalized cost-estimation tools. These functions work on ANY estimate
structure produced by ExcelReader — no hardcoded project names, elevations,
or quantities from Desert Sage Ranch or any other specific project.
"""

from __future__ import annotations

from typing import Any


def extract_quantities(estimate_data: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """
    Extract line-item quantities from estimate data.

    Input (from ExcelReader): {
        "file": "...",
        "sheets": {
            "SheetName": [[row1...], [row2...], ...]
        }
    }

    Output: {
        "item_2.04": {"item": "2.04", "description": "...", "quantity": 870, "unit": "LF", ...},
        ...
    }

    Heuristic: looks for rows that look like BOQ lines (item number, description,
    quantity, unit, rate). Column positions are inferred from the header row.
    """
    items: dict[str, dict[str, Any]] = {}

    for sheet_name, rows in estimate_data.get("sheets", {}).items():
        if not rows or len(rows) < 2:
            continue

        header = [str(c).strip().lower() if c else "" for c in rows[0]]
        col_map = _map_columns(header)

        # Need at minimum an item/description and quantity column
        if col_map.get("item") is None and col_map.get("description") is None:
            continue

        for row in rows[1:]:
            if not row or all(c is None or str(c).strip() == "" for c in row):
                continue

            item_no = _get_cell(row, col_map, "item")
            description = _get_cell(row, col_map, "description") or ""
            quantity = _to_number(_get_cell(row, col_map, "quantity"))
            unit = _get_cell(row, col_map, "unit") or ""
            unit_rate = _to_number(_get_cell(row, col_map, "unit_rate"))
            total = _to_number(_get_cell(row, col_map, "total"))

            key = f"{sheet_name}::{item_no or description[:30]}"
            items[key] = {
                "sheet": sheet_name,
                "item": item_no,
                "description": str(description).strip(),
                "quantity": quantity,
                "unit": unit,
                "unit_rate": unit_rate,
                "total": total,
                "source_row": rows.index(row) + 1,
            }

    return items


def match_unit_rates(estimate_data: dict[str, Any]) -> dict[str, Any]:
    """
    Extract unit rate schedule from estimate data.

    Looks for a sheet containing unit prices (e.g., "Unit Cost Schedule",
    "Price Schedule", "Rates"). Returns {item_code: rate, ...}.
    """
    rates: dict[str, Any] = {}

    for sheet_name, rows in estimate_data.get("sheets", {}).items():
        if not rows or len(rows) < 2:
            continue

        header = [str(c).strip().lower() if c else "" for c in rows[0]]
        joined = " ".join(header)
        if not any(k in joined for k in ("unit", "rate", "price", "cost", "schedule")):
            continue

        col_map = _map_columns(header)
        item_col = col_map.get("item")
        if item_col is None:
            item_col = col_map.get("code")
        if item_col is None:
            item_col = col_map.get("item_no")
        rate_col = col_map.get("unit_rate")
        if rate_col is None:
            rate_col = col_map.get("rate")
        if rate_col is None:
            rate_col = col_map.get("price")

        if item_col is None or rate_col is None:
            continue

        for row in rows[1:]:
            if not row or all(c is None or str(c).strip() == "" for c in row):
                continue
            item = _get_cell(row, col_map, "item") or _get_cell(row, col_map, "code")
            rate = _to_number(_get_cell(row, col_map, "unit_rate"))
            if item is not None:
                rates[str(item).strip()] = rate

    return rates


def calculate_adjustments(
    quantities: dict[str, dict[str, Any]],
    rates: dict[str, Any],
    params: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """
    Calculate cost adjustments: (correct_quantity - original_quantity) × rate.

    params can include:
      - "corrections": {item_key: corrected_quantity}
      - "additions":   {item_key: quantity_to_add}
      - "removals":    [item_key_to_remove, ...]

    Returns a summary with per-item adjustments and net total.
    """
    params = params or {}
    corrections = params.get("corrections", {})
    additions = params.get("additions", {})
    removals = params.get("removals", [])

    adjustments: list[dict[str, Any]] = []
    net_change = 0.0

    # Corrections: change quantity of existing item
    for item_key, new_qty in corrections.items():
        original = quantities.get(item_key)
        if not original:
            continue
        old_qty = original.get("quantity") or 0
        rate = original.get("unit_rate")
        if rate is None:
            rate = rates.get(original.get("item", ""))
        if rate is None:
            continue
        delta = float(new_qty) - float(old_qty or 0)
        cost_delta = delta * float(rate)
        adjustments.append(
            {
                "item": item_key,
                "description": original.get("description", ""),
                "old_quantity": old_qty,
                "new_quantity": float(new_qty),
                "unit": original.get("unit", ""),
                "unit_rate": rate,
                "cost_delta": cost_delta,
                "type": "correction",
            }
        )
        net_change += cost_delta

    # Additions: new items not in original estimate
    for item_key, qty in additions.items():
        rate = rates.get(item_key) or rates.get(item_key.split("::")[-1])
        if rate is None:
            continue
        cost_delta = float(qty) * float(rate)
        adjustments.append(
            {
                "item": item_key,
                "description": "Added item",
                "old_quantity": 0,
                "new_quantity": float(qty),
                "unit": "",
                "unit_rate": rate,
                "cost_delta": cost_delta,
                "type": "addition",
            }
        )
        net_change += cost_delta

    # Removals
    for item_key in removals:
        original = quantities.get(item_key)
        if not original:
            continue
        qty = original.get("quantity") or 0
        rate = original.get("unit_rate")
        if rate is None:
            rate = rates.get(original.get("item", ""))
        if rate is None:
            continue
        cost_delta = -float(qty) * float(rate)
        adjustments.append(
            {
                "item": item_key,
                "description": original.get("description", ""),
                "old_quantity": qty,
                "new_quantity": 0,
                "unit": original.get("unit", ""),
                "unit_rate": rate,
                "cost_delta": cost_delta,
                "type": "removal",
            }
        )
        net_change += cost_delta

    return {
        "adjustments": adjustments,
        "net_change": net_change,
        "count": len(adjustments),
    }


def detect_missing_items(
    estimate_data: dict[str, Any],
    reference_items: list[str] | None = None,
) -> dict[str, Any]:
    """
    Detect items that appear in drawings/reference but not in the estimate.

    reference_items: list of item descriptions or codes expected to be present.
    Returns items from reference that were not found in the estimate sheets.
    """
    reference_items = reference_items or []
    found_descriptions: set[str] = set()

    for rows in estimate_data.get("sheets", {}).values():
        if not rows:
            continue
        header = [str(c).strip().lower() if c else "" for c in rows[0]]
        col_map = _map_columns(header)
        desc_col = col_map.get("description")
        if desc_col is None:
            continue
        for row in rows[1:]:
            desc = _get_cell(row, col_map, "description")
            if desc:
                found_descriptions.add(str(desc).strip().lower())

    missing = []
    for ref in reference_items:
        if str(ref).strip().lower() not in found_descriptions:
            missing.append(ref)

    return {
        "missing": missing,
        "count": len(missing),
        "searched_estimate_items": len(found_descriptions),
    }


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _map_columns(header: list[str]) -> dict[str, int | None]:
    """Guess column roles from header names.

    Two-pass approach: specific multi-word patterns first (e.g. "unit rate"
    before bare "unit") so a header like "Unit Rate" is not stolen by the
    generic "unit" rule.
    """
    mapping: dict[str, int | None] = {
        "item": None,
        "description": None,
        "quantity": None,
        "unit": None,
        "unit_rate": None,
        "total": None,
    }

    # ---- Pass 1: specific multi-word patterns ----
    for idx, name in enumerate(header):
        name_l = name.lower()
        if any(k in name_l for k in ("unit rate", "unit price")):
            mapping["unit_rate"] = idx
        elif any(k in name_l for k in ("item no", "item no.", "bid item")):
            mapping["item"] = idx
        elif any(k in name_l for k in ("work item",)) and mapping["description"] is None:
            mapping["description"] = idx

    # ---- Pass 2: single-word / generic patterns (only fill empty slots) ----
    for idx, name in enumerate(header):
        name_l = name.lower()
        if mapping["item"] is None and any(k in name_l for k in ("item", "code")):
            mapping["item"] = idx
        elif mapping["description"] is None and any(
            k in name_l for k in ("description", "desc", "spec")
        ):
            mapping["description"] = idx
        elif mapping["quantity"] is None and any(
            k in name_l for k in ("quantity", "qty", "qty.", "amount")
        ):
            mapping["quantity"] = idx
        elif mapping["unit"] is None and any(k in name_l for k in ("unit", "uom", "measure")):
            mapping["unit"] = idx
        elif mapping["unit_rate"] is None and any(
            k in name_l for k in ("rate", "price", "cost")
        ):
            mapping["unit_rate"] = idx
        elif mapping["total"] is None and any(
            k in name_l for k in ("total", "amount", "extended")
        ):
            mapping["total"] = idx
    return mapping


def _get_cell(row: list[Any], col_map: dict[str, int | None], role: str) -> Any:
    idx = col_map.get(role)
    if idx is None or idx >= len(row):
        return None
    return row[idx]


def _to_number(value: Any) -> float | None:
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    try:
        return float(str(value).replace(",", "").replace("$", "").strip())
    except (ValueError, TypeError):
        return None
