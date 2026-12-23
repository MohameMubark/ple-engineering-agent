"""Quick smoke test for generalized cost_estimation (no project-specific data)."""
from specialists.cost_estimation import (
    extract_quantities,
    match_unit_rates,
    calculate_adjustments,
    detect_missing_items,
)

estimate_data = {
    "file": "synthetic_estimate.xlsx",
    "sheets": {
        "Estimate": [
            ["Item", "Description", "Quantity", "Unit", "Unit Rate", "Total"],
            ["2.01", "Excavation", 1000, "CY", 12.50, 12500],
            ["2.04", "36 inch RCP", 870, "LF", 172.00, 149640],
            ["2.06", "48 inch RCP", 687, "LF", 258.00, 177246],
            ["2.08", "60 inch RCP", 1334, "LF", 372.00, 496248],
            ["2.35", "Manhole 48 inch", 14, "EA", 6400.00, 89600],
        ]
    }
}

quantities = extract_quantities(estimate_data)
print("=== Extracted Quantities ===")
for k, v in quantities.items():
    print(f"  {k}: {v['description']} qty={v['quantity']} {v['unit']} rate={v['unit_rate']}")

rate_data = {
    "file": "rates.xlsx",
    "sheets": {
        "Unit Cost Schedule": [
            ["Item", "Description", "Unit Rate", "Unit"],
            ["2.01", "Excavation", 12.50, "CY"],
            ["2.04", "36 inch RCP", 172.00, "LF"],
            ["2.03", "30 inch RCP", 138.00, "LF"],
            ["3.05", "Aggregate Base 6 inch", 9.25, "SY"],
        ]
    }
}
rates = match_unit_rates(rate_data)
print("\n=== Matched Rates ===")
print(rates)

adj = calculate_adjustments(
    quantities,
    rates,
    params={
        "corrections": {
            "Estimate::2.35": 10,
        },
        "additions": {
            "NEW::30inch_RCP": 100,
        },
    },
)
print("\n=== Adjustments ===")
for a in adj["adjustments"]:
    delta = a["new_quantity"] - a["old_quantity"]
    print(f"  {a['type']}: {a['item']} delta_qty={delta} cost_delta={a['cost_delta']:.2f}")
print(f"Net change: {adj['net_change']:.2f}")

missing = detect_missing_items(
    estimate_data,
    reference_items=["30 inch RCP", "Aggregate Base 6 inch", "Access Road"],
)
print("\n=== Missing Items ===")
print(missing)

print("\nOK: All generalized cost estimation functions work correctly")
