"""
Test-only local implementation of the taskbridge.Session interface.

Used by the synthetic unit tests to run PLEEngineeringAgent against a local
directory instead of a remote task container. It is NOT used in production:
serve.py always uses the official taskbridge.Session over WebSocket.
"""

from __future__ import annotations

import asyncio
import base64
import os
import re
import shutil
import subprocess
import time
from pathlib import Path
from typing import Any


class LocalTaskError(RuntimeError):
    pass


def _find_bash() -> str | None:
    if os.name == "nt":
        for candidate in (
            r"C:\Program Files\Git\bin\bash.exe",
            r"C:\Program Files\Git\usr\bin\bash.exe",
            r"C:\Program Files (x86)\Git\bin\bash.exe",
        ):
            if os.path.isfile(candidate):
                return candidate
        return None
    return shutil.which("bash") or "/bin/sh"


class LocalSession:
    def __init__(
        self,
        instruction: str,
        workdir: str = ".",
        timeout_sec: float | None = None,
        mcp_servers: list[dict[str, Any]] | None = None,
    ):
        self.instruction = instruction
        self._win_workdir = os.path.abspath(workdir)
        os.makedirs(self._win_workdir, exist_ok=True)
        if os.name == "nt":
            drive, rest = os.path.splitdrive(self._win_workdir)
            self.workdir = "/" + drive[0].lower() + rest.replace("\\", "/")
        else:
            self.workdir = self._win_workdir
        self.limits: dict[str, Any] = {"agent_timeout_sec": timeout_sec}
        self.mcp_servers = mcp_servers or []
        self.deadline = time.monotonic() + timeout_sec if timeout_sec else None
        self.final_message = ""
        self.cancelled = asyncio.Event()
        self.logs: list[str] = []
        self.usages: list[dict[str, Any]] = []
        self.exec_calls: list[str] = []
        self._bash = _find_bash()

    def time_left(self) -> float | None:
        return None if self.deadline is None else self.deadline - time.monotonic()

    def _to_local(self, path: str) -> str:
        if os.name != "nt":
            return path
        m = re.match(r"^/([A-Za-z])/(.*)$", path)
        if m:
            return m.group(1).upper() + ":\\" + m.group(2).replace("/", "\\")
        if path.startswith("/") and len(path) == 1:
            return self._win_workdir
        return os.path.join(self._win_workdir, path.replace("/", "\\"))

    async def exec(self, command: str, timeout_sec: int = 120) -> dict[str, Any]:
        self.exec_calls.append(command)
        if self._bash:
            argv = [self._bash, "-c", command]
            use_shell = False
        else:
            argv = command
            use_shell = True
        try:
            proc = subprocess.run(
                argv,
                shell=use_shell,
                cwd=self._win_workdir,
                capture_output=True,
                timeout=timeout_sec,
            )
        except subprocess.TimeoutExpired as exc:
            out = (exc.stdout or b"") + (exc.stderr or b"")
            return {
                "exit_code": 124,
                "output": out.decode("utf-8", "replace"),
                "truncated": False,
                "timed_out": True,
            }
        output = proc.stdout.decode("utf-8", "replace") + proc.stderr.decode(
            "utf-8", "replace"
        )
        return {
            "exit_code": proc.returncode,
            "output": output,
            "truncated": False,
            "timed_out": False,
        }

    async def read_result(self, path: str) -> dict[str, Any]:
        try:
            target = Path(self._to_local(path))
            if not target.is_file():
                return {"ok": False, "error": f"not a regular file: {path}"}
            data = target.read_bytes()
            if len(data) > 10_000_000:
                return {
                    "ok": True,
                    "content_b64": base64.b64encode(data[:10_000_000]).decode(),
                    "size": len(data),
                    "truncated": True,
                }
            return {
                "ok": True,
                "content_b64": base64.b64encode(data).decode(),
                "size": len(data),
                "truncated": False,
            }
        except OSError as exc:
            return {"ok": False, "error": str(exc)}

    async def read_file(self, path: str) -> bytes:
        result = await self.read_result(path)
        if not result.get("ok"):
            raise LocalTaskError(str(result.get("error")))
        if result.get("truncated"):
            raise LocalTaskError(f"{path} is too large")
        return base64.b64decode(result["content_b64"])

    async def write_file(self, path: str, data: bytes | str, append: bool = False) -> int:
        raw = data.encode("utf-8") if isinstance(data, str) else bytes(data)
        target = Path(self._to_local(path))
        target.parent.mkdir(parents=True, exist_ok=True)
        mode = "ab" if append else "wb"
        with open(target, mode) as fh:
            fh.write(raw)
        return target.stat().st_size

    async def http(self, *args, **kwargs):
        raise LocalTaskError("http is not supported by LocalSession")

    async def log(self, text: str) -> None:
        self.logs.append(text)

    async def usage(self, model: str = "", input_tokens: int = 0,
                    output_tokens: int = 0, cache_read_tokens: int = 0) -> None:
        self.usages.append(
            {
                "model": model,
                "input_tokens": input_tokens,
                "output_tokens": output_tokens,
                "cache_read_tokens": cache_read_tokens,
            }
        )
