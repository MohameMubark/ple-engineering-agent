"""Local synthetic test of the model-driven agent loop over a session interface.

Uses a scripted model client (no network, no paid calls) and a LocalSession
backed by a temporary directory that mimics the task container.
"""
import asyncio
import json
import os
import shutil
import sys
import uuid

sys.path.insert(0, ".")
sys.path.insert(0, "tests")

from ple_agent import PLEEngineeringAgent, AgentConfig
from local_session import LocalSession


def _tool_call(name, args):
    return {
        "id": str(uuid.uuid4()),
        "type": "function",
        "function": {"name": name, "arguments": json.dumps(args)},
    }


class ScriptedEstimateModel:
    """Deterministic model stand-in driving the agent through tool calls."""

    def __init__(self):
        self.step = 0

    async def chat_with_tools(self, messages, tools, session=None, tool_choice="auto"):
        self.step += 1
        tool_names = {t.name for t in tools}
        if self.step == 1:
            assert "excel_reader" in tool_names
            return {
                "role": "assistant",
                "content": "",
                "tool_calls": [
                    _tool_call("excel_reader", {"action": "read_all", "target": "."})
                ],
            }
        if self.step == 2:
            tool_payload = json.loads(messages[-1]["content"])
            estimate = None
            for entry in tool_payload.values():
                if not isinstance(entry, dict):
                    continue
                for rows in (entry.get("sheets") or {}).values():
                    if rows and any(
                        str(c).strip().lower() == "quantity" for c in rows[0] if c
                    ):
                        estimate = entry
                        break
                if estimate:
                    break
            assert estimate is not None, "excel_reader did not return an estimate"
            return {
                "role": "assistant",
                "content": "",
                "tool_calls": [
                    _tool_call(
                        "cost_estimation",
                        {
                            "action": "extract_quantities_and_rates",
                            "estimate_data": estimate,
                        },
                    )
                ],
            }
        if self.step == 3:
            result = json.loads(messages[-1]["content"])
            quantities = result.get("quantities") or {}
            assert quantities, "cost_estimation returned no quantities"
            rows = []
            for key, item in quantities.items():
                rows.append(
                    f"| {item.get('item')} | {item.get('description')} |"
                    f" {item.get('quantity')} | {item.get('unit')} |"
                    f" {item.get('unit_rate')} | {item.get('total')} |"
                )
            memo = (
                "# Estimate Review\n\n"
                "## Extracted Quantities and Rates\n\n"
                "| Item | Description | Qty | Unit | Rate | Total |\n"
                "|---|---|---|---|---|---|\n" + "\n".join(rows) + "\n"
            )
            adjustments = {
                "item_count": len(quantities),
                "items": [
                    {
                        "item": v.get("item"),
                        "quantity": v.get("quantity"),
                        "unit_rate": v.get("unit_rate"),
                    }
                    for v in quantities.values()
                ],
                "adjustments": [],
                "status": "reviewed",
            }
            return {
                "role": "assistant",
                "content": "",
                "tool_calls": [
                    _tool_call(
                        "produce_deliverable",
                        {
                            "path": "section2_review.md",
                            "content": memo,
                            "format": "markdown",
                        },
                    ),
                    _tool_call(
                        "produce_deliverable",
                        {
                            "path": "adjustments_summary.json",
                            "content": json.dumps(adjustments, indent=2),
                            "format": "json",
                        },
                    ),
                ],
            }
        return {
            "role": "assistant",
            "content": (
                "Estimate reviewed. Wrote section2_review.md and"
                " adjustments_summary.json."
            ),
            "tool_calls": [],
        }


async def test_agent_loop():
    """Test the full agent loop with a synthetic task in a local session dir."""
    task_dir = os.path.abspath("tests/synthetic_task")
    shutil.rmtree(task_dir, ignore_errors=True)
    os.makedirs(task_dir, exist_ok=True)

    import openpyxl

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Estimate"
    ws.append(["Item", "Description", "Quantity", "Unit", "Unit Rate", "Total"])
    ws.append(["2.01", "Excavation", 1000, "CY", 12.50, 12500])
    ws.append(["2.04", "36 inch RCP", 870, "LF", 172.00, 149640])
    ws.append(["2.35", "Manhole 48 inch", 14, "EA", 6400.00, 89600])
    wb.save(os.path.join(task_dir, "estimate.xlsx"))

    wb2 = openpyxl.Workbook()
    ws2 = wb2.active
    ws2.title = "Unit Cost Schedule"
    ws2.append(["Item", "Description", "Unit Rate", "Unit"])
    ws2.append(["2.01", "Excavation", 12.50, "CY"])
    ws2.append(["2.04", "36 inch RCP", 172.00, "LF"])
    ws2.append(["2.03", "30 inch RCP", 138.00, "LF"])
    wb2.save(os.path.join(task_dir, "rates.xlsx"))

    instruction = """
    Review the engineer's estimate for Section 2 drainage work.
    Read the Excel estimate file, extract quantities and unit rates,
    and produce a verification memo and adjustment summary.
    Required deliverables: section2_review.md, adjustments_summary.json
    """

    session = LocalSession(
        instruction=instruction,
        workdir=task_dir,
        timeout_sec=300,
    )
    model = ScriptedEstimateModel()
    agent = PLEEngineeringAgent(
        config=AgentConfig(
            time_budget_sec=300,
            max_correction_passes=2,
            max_tool_calls=20,
        ),
        model=model,
    )

    summary = await agent.run(session)

    print("=== Final Summary ===")
    print(summary)

    required = ["section2_review.md", "adjustments_summary.json"]
    for name in required:
        path = os.path.join(task_dir, name)
        assert os.path.isfile(path), f"missing deliverable {name}"
        assert os.path.getsize(path) > 0, f"empty deliverable {name}"
        print(f"OK: {name} ({os.path.getsize(path)} bytes)")

    assert session.final_message == summary
    assert "section2_review.md" in summary
    assert "adjustments_summary.json" in summary
    assert any("Tool call: excel_reader" in line for line in session.logs)

    print("\nOK: agent loop test completed")
    return True


if __name__ == "__main__":
    ok = asyncio.run(test_agent_loop())
    sys.exit(0 if ok else 1)
