"""
PLE Engineering Agent — tools/calculator.py

Unit-aware calculator using Pint. Supports engineering expressions with
automatic unit conversion and dimensional consistency checks.
"""

from __future__ import annotations

from typing import Any

from pint import UnitRegistry

_ureg = UnitRegistry()
_ureg.define("USD = [currency]")
_ureg.define("LF = foot")  # linear foot
_ureg.define("SY = yard^2")  # square yard
_ureg.define("CY = yard^3")  # cubic yard
_ureg.define("EA = count")  # each
_ureg.define("VF = foot")  # vertical foot


class Calculator:
    def compute(self, expression: str, units: str | None = None) -> Any:
        """
        Evaluate a simple arithmetic expression with Pint units.
        Example: "870 * 172 * USD / LF"
        """
        try:
            result = eval(expression, {"__builtins__": {}}, {"ureg": _ureg})
            if units:
                result = result.to(units)
            return result
        except Exception as exc:  # noqa: BLE001
            return {"error": str(exc), "expression": expression}

    def convert(self, value: float, from_unit: str, to_unit: str) -> Any:
        """Convert a value from one unit to another."""
        try:
            qty = value * _ureg[from_unit]
            return qty.to(to_unit)
        except Exception as exc:  # noqa: BLE001
            return {"error": str(exc), "value": value, "from": from_unit, "to": to_unit}

    def multiply(self, quantity: float, unit: str, rate: float, rate_unit: str) -> Any:
        """Multiply quantity × rate and return cost."""
        try:
            cost = (quantity * _ureg[unit]) * (rate * _ureg[rate_unit])
            return cost
        except Exception as exc:  # noqa: BLE001
            return {"error": str(exc)}
