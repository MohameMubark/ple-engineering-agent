"""
End-to-end synthetic engineering task test (local, no network/model calls).

Creates synthetic input files (Excel estimate + rates + PDF specification) and
verifies the agent can autonomously:
  1. Read the instruction through a session
  2. Inspect source files (Excel + PDF) through container tools
  3. Extract quantities and match unit prices
  4. Generate markdown, JSON, and DOCX deliverables in the session directory
  5. Write the deliverables to the requested task paths
  6. Verify outputs and return a final summary

Uses a scripted model client and LocalSession; only synthetic data is used.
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


def _find_estimate(messages):
    for message in reversed(messages):
        if message.get("role") != "tool":
            continue
        try:
            payload = json.loads(message.get("content") or "{}")
        except ValueError:
            continue
        if not isinstance(payload, dict):
            continue
        for entry in payload.values():
            if not isinstance(entry, dict) or "sheets" not in entry:
                continue
            for rows in entry["sheets"].values():
                if rows and any(
                    str(c).strip().lower() == "quantity" for c in rows[0] if c
                ):
                    return entry
    return None


class ScriptedE2EModel:
    def __init__(self):
        self.step = 0

    async def chat_with_tools(self, messages, tools, session=None, tool_choice="auto"):
        self.step += 1
        names = {t.name for t in tools}
        if self.step == 1:
            return {
                "role": "assistant",
                "content": "",
                "tool_calls": [
                    _tool_call("excel_reader", {"action": "read_all", "target": "."})
                ],
            }
        if self.step == 2:
            return {
                "role": "assistant",
                "content": "",
                "tool_calls": [
                    _tool_call(
                        "pdf_reader",
                        {"action": "extract_text_and_tables", "target": "."},
                    )
                ],
            }
        if self.step == 3:
            estimate = _find_estimate(messages)
            assert estimate is not None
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
        if self.step == 4:
            tool_payload = json.loads(messages[-1]["content"])
            quantities = tool_payload.get("quantities") or {}
            assert quantities
            rows = [
                f"- {v.get('item')}: {v.get('description')} — {v.get('quantity')}"
                f" {v.get('unit')} @ {v.get('unit_rate')}"
                for v in quantities.values()
            ]
            memo = "# Section 2 Drainage Estimate Review\n\n" + "\n".join(rows) + "\n"
            summary_json = {
                "quantities_reviewed": len(quantities),
                "adjustments": [],
                "findings": [
                    "Synthetic review generated from source estimate workbook"
                ],
            }
            findings = [
                {
                    "heading": "Quantities and Rates",
                    "body": "\n".join(rows),
                }
            ]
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
                            "content": json.dumps(summary_json, indent=2),
                            "format": "json",
                        },
                    ),
                    _tool_call(
                        "word_generator",
                        {
                            "action": "generate_report",
                            "title": "Section 2 Drainage Estimate Review",
                            "executive_summary": "Synthetic estimate review.",
                            "findings": findings,
                            "recommendations": [
                                "Verify quantities against drawings",
                                "Confirm unit rates against the schedule",
                            ],
                            "output_path": "engineering_report.docx",
                        },
                    ),
                ],
            }
        return {
            "role": "assistant",
            "content": (
                "Review complete. Wrote section2_review.md,"
                " adjustments_summary.json, and engineering_report.docx."
            ),
            "tool_calls": [],
        }


def create_synthetic_task_dir(task_dir: str):
    os.makedirs(task_dir, exist_ok=True)

    import openpyxl

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Estimate"
    ws.append(["Item", "Description", "Quantity", "Unit", "Unit Rate", "Total"])
    ws.append(["2.01", "Excavation", 1000, "CY", 12.50, 12500])
    ws.append(["2.04", "36 inch RCP", 870, "LF", 172.00, 149640])
    ws.append(["2.06", "48 inch RCP", 687, "LF", 258.00, 177246])
    ws.append(["2.08", "60 inch RCP", 1334, "LF", 372.00, 496248])
    ws.append(["2.35", "Manhole 48 inch", 14, "EA", 6400.00, 89600])
    ws.append(["2.45", "Outlet control structure", 1, "EA", 28000.00, 28000])
    wb.save(os.path.join(task_dir, "estimate.xlsx"))

    wb2 = openpyxl.Workbook()
    ws2 = wb2.active
    ws2.title = "Unit Cost Schedule"
    ws2.append(["Item", "Description", "Unit Rate", "Unit"])
    ws2.append(["2.01", "Excavation", 12.50, "CY"])
    ws2.append(["2.04", "36 inch RCP", 172.00, "LF"])
    ws2.append(["2.06", "48 inch RCP", 258.00, "LF"])
    ws2.append(["2.08", "60 inch RCP", 372.00, "LF"])
    ws2.append(["2.35", "Manhole 60 inch", 8750.00, "EA"])
    ws2.append(["2.38", "Additional depth > 10 ft", 685.00, "VF"])
    ws2.append(["2.03", "30 inch RCP", 138.00, "LF"])
    ws2.append(["3.05", "Aggregate Base 6 inch", 9.25, "SY"])
    wb2.save(os.path.join(task_dir, "rates.xlsx"))

    try:
        from reportlab.lib.pagesizes import letter
        from reportlab.pdfgen import canvas

        pdf_path = os.path.join(task_dir, "specification.pdf")
        c = canvas.Canvas(pdf_path, pagesize=letter)
        c.drawString(100, 750, "Drainage Specification - Section 2")
        c.drawString(100, 730, "Project: Synthetic Test Project")
        c.drawString(100, 710, "Date: 2026-12-04")
        c.drawString(100, 690, "Notes:")
        c.drawString(100, 670, "- Manholes shall be 60 inch diameter per Sheet C-8")
        c.drawString(100, 650, "- 30 inch RCP required from outlet headwall to Phase 2 connection")
        c.drawString(100, 630, "- Access road shall be aggregate base only, 6 inch thickness")
        c.drawString(100, 610, "- All quantities to be verified against construction drawings")
        c.save()
    except ImportError:
        print("  [WARNING] reportlab not installed; skipping PDF creation")

    print(f"Synthetic task files created in {task_dir}")


async def run_end_to_end_test():
    task_dir = os.path.abspath("tests/synthetic_e2e")
    shutil.rmtree(task_dir, ignore_errors=True)
    create_synthetic_task_dir(task_dir)

    instruction = """
    Review the Section 2 drainage engineer's estimate against the specification.

    Tasks:
    1. Read the Excel estimate file and extract all quantities and unit rates.
    2. Match unit prices against the Unit Cost Schedule.
    3. Read the specification PDF.
    4. Generate a Word report documenting findings.
    5. Write the review memo, adjustment summary JSON, and Word report.

    Required deliverables:
    - section2_review.md
    - adjustments_summary.json
    - engineering_report.docx
    """

    session = LocalSession(
        instruction=instruction,
        workdir=task_dir,
        timeout_sec=300,
    )
    agent = PLEEngineeringAgent(
        config=AgentConfig(
            time_budget_sec=300,
            max_correction_passes=3,
            max_tool_calls=30,
        ),
        model=ScriptedE2EModel(),
    )

    print("\n=== Starting End-to-End Agent Test ===")
    print(f"Task directory: {task_dir}\n")

    summary = await agent.run(session)
    print("=== Final Summary ===")
    print(summary)
    print()

    required = [
        "section2_review.md",
        "adjustments_summary.json",
        "engineering_report.docx",
    ]
    missing = []
    for name in required:
        path = os.path.join(task_dir, name)
        if not os.path.isfile(path) or os.path.getsize(path) == 0:
            missing.append(name)
        else:
            print(f"OK: {name} ({os.path.getsize(path)} bytes)")

    # Validate the generated docx opens and has content.
    docx_ok = False
    if "engineering_report.docx" not in missing:
        try:
            from docx import Document

            doc = Document(os.path.join(task_dir, "engineering_report.docx"))
            docx_ok = any(p.text.strip() for p in doc.paragraphs)
        except Exception as exc:  # noqa: BLE001
            print(f"DOCX validation failed: {exc}")

    pdf_read = any("Tool call: pdf_reader" in line for line in session.logs)

    print("\n=== Test Summary ===")
    print(f"  Required: {sorted(required)}")
    print(f"  Missing: {sorted(missing) if missing else 'None'}")
    print(f"  PDF reader used: {pdf_read}")
    print(f"  DOCX valid: {docx_ok}")
    print(f"  Tool calls: {agent._tool_call_count}")
    print(f"  Session usage frames: {len(session.usages)}")

    if missing or not docx_ok or not pdf_read:
        print("\nTEST FAILED: Not all deliverables were produced and verified.")
        return False
    print("\nTEST PASSED: All deliverables produced and verified locally.")
    return True


if __name__ == "__main__":
    success = asyncio.run(run_end_to_end_test())
    sys.exit(0 if success else 1)
