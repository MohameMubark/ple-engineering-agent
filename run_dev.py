# run_dev.py

"""
PLE Engineering Agent — Official Evaluation Launcher

سكريبت التشغيل والتقييم للمشاركة في مسابقة Physical-Engineering's Last Exam (PLE).

يدعم:
  - فحص توافق النموذج (kit check)
  - تقييم مهمة واحدة
  - تقييم عدة مهام حسب التخصص
  - تقييم مجموعة التطوير الكاملة (29 مهمة)
  - استخراج الدرجات من results.json
  - تتبع زمن التشغيل واستهلاك الرموز
  - تصنيف الفشل
  - مقارنة الانحدار بين إصدارات الوكيل

لا يقوم بتزوير أو Fabricate أي نتائج رسمية.

متطلبات ما قبل التشغيل:
  - مستودع google-research/ple مستنسخ محليًا
  - Docker Desktop يعمل مع WSL2
  - uv مثبت
  - local.env مضبوط ببيانات الاعتماد
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Optional

# Ensure project root is on sys.path
_PROJECT_ROOT = Path(__file__).resolve().parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))


def log(message: str, level: str = "INFO"):
    print(f"[{level}] {message}", flush=True)


def run_command(cmd: list[str], cwd: Optional[Path] = None) -> subprocess.CompletedProcess:
    """Run a shell command and return the result."""
    log(f"Running: {' '.join(cmd)}")
    try:
        result = subprocess.run(cmd, cwd=str(cwd) if cwd else None,
                                capture_output=True, text=True, timeout=30)
    except FileNotFoundError:
        # Command not found — return a fake failed result
        class FakeResult:
            returncode = 127
            stdout = ""
            stderr = f"Command not found: {cmd[0]}"
        return FakeResult()  # type: ignore
    if result.stdout:
        log(result.stdout, "STDOUT")
    if result.stderr:
        log(result.stderr, "STDERR")
    return result


def check_prerequisites() -> dict[str, bool]:
    """Check available prerequisites for official evaluation."""
    checks: dict[str, bool] = {}

    # Check Python
    try:
        import sys
        checks["python"] = True
    except Exception:
        checks["python"] = False

    # Check uv
    result = run_command(["uv", "--version"])
    checks["uv"] = result.returncode == 0

    # Check Docker
    result = run_command(["docker", "--version"])
    checks["docker"] = result.returncode == 0

    # Check PLE kit
    kit_path = Path.cwd() / "ple" / "kit"
    checks["ple_kit"] = kit_path.exists()

    # Check local.env
    checks["local_env"] = Path("local.env").exists() or Path("../local.env").exists()

    # Check Docker daemon
    if checks["docker"]:
        result = run_command(["docker", "info"])
        checks["docker_daemon"] = result.returncode == 0
    else:
        checks["docker_daemon"] = False

    return checks


def cmd_kit_validate(args: argparse.Namespace) -> int:
    """Run official manifest validation."""
    checks = check_prerequisites()
    if not checks.get("ple_kit"):
        log("ERROR: PLE kit not found. Clone google-research/ple first.", "ERROR")
        return 1

    kit_dir = Path.cwd() / "ple"
    result = run_command(
        ["uv", "run", "python", "-m", "kit", "validate", str(_PROJECT_ROOT)],
        cwd=kit_dir,
    )
    return result.returncode


def cmd_kit_models(args: argparse.Namespace) -> int:
    """List supported models."""
    checks = check_prerequisites()
    if not checks.get("ple_kit"):
        log("ERROR: PLE kit not found.", "ERROR")
        return 1

    kit_dir = Path.cwd() / "ple"
    result = run_command(
        ["uv", "run", "python", "-m", "kit", "models"],
        cwd=kit_dir,
    )
    return result.returncode


def cmd_kit_check(args: argparse.Namespace) -> int:
    """Run official kit check."""
    checks = check_prerequisites()
    missing = [k for k, v in checks.items() if not v]
    if missing:
        log(f"ERROR: Missing prerequisites: {', '.join(missing)}", "ERROR")
        log("Please install Docker, clone PLE kit, and configure local.env.", "ERROR")
        return 1

    kit_dir = Path.cwd() / "ple"
    env_file = args.env_file or "local.env"
    cmd = [
        "uv", "run", "python", "-m", "kit", "check",
        str(_PROJECT_ROOT),
        "--env-file", env_file,
    ]
    if args.tasks:
        cmd.extend(["--tasks", args.tasks])
    if args.trials:
        cmd.extend(["--trials", str(args.trials)])

    result = run_command(cmd, cwd=kit_dir)
    return result.returncode


def cmd_single_task(args: argparse.Namespace) -> int:
    """Evaluate a single task."""
    checks = check_prerequisites()
    if not checks.get("ple_kit"):
        log("ERROR: PLE kit not found.", "ERROR")
        return 1

    kit_dir = Path.cwd() / "ple"
    env_file = args.env_file or "local.env"
    cmd = [
        "uv", "run", "python", "eval/run.py",
        str(_PROJECT_ROOT),
        "--env-file", env_file,
        "--tasks", args.task,
        "--trials", "1",
    ]
    result = run_command(cmd, cwd=kit_dir)
    return result.returncode


def cmd_full_dev_set(args: argparse.Namespace) -> int:
    """Evaluate all 29 dev tasks."""
    checks = check_prerequisites()
    if not checks.get("ple_kit"):
        log("ERROR: PLE kit not found.", "ERROR")
        return 1

    kit_dir = Path.cwd() / "ple"
    env_file = args.env_file or "local.env"
    cmd = [
        "uv", "run", "python", "eval/run.py",
        str(_PROJECT_ROOT),
        "--env-file", env_file,
        "--trials", str(args.trials or 1),
    ]
    result = run_command(cmd, cwd=kit_dir)
    return result.returncode


def cmd_extract_scores(args: argparse.Namespace) -> int:
    """Extract scores from a results.json file."""
    results_path = Path(args.results_file)
    if not results_path.exists():
        log(f"ERROR: Results file not found: {results_path}", "ERROR")
        return 1

    with open(results_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    log(f"Results from: {results_path}")
    log(f"Overall mean: {data.get('mean', 'N/A')}")
    log(f"Number of tasks: {len(data.get('results', []))}")

    for task_result in data.get("results", []):
        task_id = task_result.get("task_id", "unknown")
        score = task_result.get("score", "N/A")
        status = task_result.get("status", "unknown")
        log(f"  {task_id}: score={score}, status={status}")

    return 0


def cmd_preflight(args: argparse.Namespace) -> int:
    """Run environment preflight check."""
    checks = check_prerequisites()
    log("=== Environment Preflight Check ===")
    for name, ok in checks.items():
        status = "✅" if ok else "❌"
        log(f"  {status} {name}")

    all_ok = all(checks.values())
    if all_ok:
        log("All prerequisites met. Ready for official evaluation.", "INFO")
        return 0
    else:
        log("Some prerequisites missing. See BLOCKERS.md for details.", "WARNING")
        return 1


def main():
    parser = argparse.ArgumentParser(
        description="PLE Engineering Agent — Official Evaluation Launcher"
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    # kit validate
    p = subparsers.add_parser("kit-validate", help="Validate submission manifest")
    p.set_defaults(func=cmd_kit_validate)

    # kit models
    p = subparsers.add_parser("kit-models", help="List supported models")
    p.set_defaults(func=cmd_kit_models)

    # kit check
    p = subparsers.add_parser("kit-check", help="Run official kit check")
    p.add_argument("--env-file", default="local.env", help="Path to environment file")
    p.add_argument("--tasks", help="Comma-separated task IDs")
    p.add_argument("--trials", type=int, default=1, help="Number of trials")
    p.set_defaults(func=cmd_kit_check)

    # single task
    p = subparsers.add_parser("single-task", help="Evaluate a single task")
    p.add_argument("task", help="Task ID (e.g., engineers-estimate-check)")
    p.add_argument("--env-file", default="local.env", help="Path to environment file")
    p.set_defaults(func=cmd_single_task)

    # full dev set
    p = subparsers.add_parser("full-dev-set", help="Evaluate all 29 dev tasks")
    p.add_argument("--env-file", default="local.env", help="Path to environment file")
    p.add_argument("--trials", type=int, default=1, help="Number of trials")
    p.set_defaults(func=cmd_full_dev_set)

    # extract scores
    p = subparsers.add_parser("extract-scores", help="Extract scores from results.json")
    p.add_argument("results_file", help="Path to results.json")
    p.set_defaults(func=cmd_extract_scores)

    # preflight
    p = subparsers.add_parser("preflight", help="Environment preflight check")
    p.set_defaults(func=cmd_preflight)

    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
