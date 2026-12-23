"""
PLE Engineering Agent — ple_agent.py

Main agent entry point implementing the **Model-driven Agent Loop** over the
official PLE serve protocol (docs/protocol.md).

Architecture (official PLE):

  Harness Container         PLE Evaluator          Task Container
  ----------------          -------------          --------------
  serve.py + taskbridge     WebSocket Protocol     Project files
  Agent Loop  <============>  <==================>   Engineering tools (MCP)
  Model Client                                            MCP servers
  Planner / Executor
  Reviewer / Memory

All file and shell operations go through the task session:
  session.exec / read_file / write_file / http / log / usage

The LLM (via the evaluator-injected model endpoint) acts as Engineering Manager:
  1. Understand the task
  2. Discover available files and tools
  3. Identify constraints and required deliverables from the instruction
  4. Create an engineering execution plan
  5. Call appropriate tools
  6. Inspect tool results
  7. Revise the plan
  8. Perform calculations and create deliverables in the task container
  9. Independently review results
  10. Correct verified defects
  11. Complete before timeout

No task-specific routing. No hardcoded project data. The same harness
supports all engineering disciplines.

Model integration uses evaluator-injected environment variables:
  MODEL_API, MODEL_NAME, MODEL_BASE_URL, MODEL_API_KEY

Secret credentials (MODEL_PROXY_URL, MODEL_PROXY_KEY, HF_TOKEN, judge keys)
are kept OUTSIDE the submission repository.
"""

from __future__ import annotations

import asyncio
import base64
import hashlib
import json
import logging
import os
import posixpath
import re
import shlex
import shutil
import sys
import tempfile
import time
import uuid
from dataclasses import dataclass
from typing import Any, Optional

# Ensure project root is on sys.path
_PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

import taskbridge  # Official protocol plumbing (copied from sample_submissions)

# Core modules
from core.types import (
    ReviewIssue,
    ReviewResult,
)
from core.memory import TaskMemory

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("ple-agent")

# Largest JSON tool result text passed back to the model in one message.
MAX_TOOL_RESULT_CHARS = 60_000
# Largest shell output text passed back to the model in one message.
MAX_EXEC_OUTPUT_CHARS = 30_000
# Largest text file preview returned by the read_file tool.
MAX_READ_PREVIEW_CHARS = 40_000


@dataclass
class AgentConfig:
    max_correction_passes: int = 2
    max_tool_calls: int = 80
    max_turns: int = 80
    model_id: str = "gemini-4-argon"
    # Only used by local test sessions that have no evaluator deadline.
    time_budget_sec: Optional[float] = None


@dataclass
class ToolSchema:
    name: str
    description: str
    parameters: dict[str, Any]  # JSON Schema


@dataclass
class ToolCall:
    name: str
    arguments: dict[str, Any]
    call_id: str


@dataclass
class ToolResult:
    call_id: str
    success: bool
    result: Any
    error: Optional[str] = None


def _clip_middle(text: str, limit: int) -> str:
    """Clips `text` to at most `limit` chars, keeping head and tail."""
    if len(text) <= limit:
        return text
    head = int(limit * 0.6)
    tail = limit - head - 40
    return (
        text[:head]
        + "\n...[middle omitted to fit context]...\n"
        + text[-max(tail, 0):]
    )


class ModelClient:
    """
    Client for the model endpoint using evaluator-injected environment
    variables:

      MODEL_API      - provider identifier (e.g., "google-cloud")
      MODEL_NAME     - model identifier (e.g., "gemini-4-argon")
      MODEL_BASE_URL - base URL for the API endpoint (ends with /v1)
      MODEL_API_KEY  - API key for authentication

    These are injected by the official PLE harness at runtime. They are
    NOT part of the submission repository.
    """

    def __init__(self, config: AgentConfig):
        self.config = config
        self.model_api = os.environ.get("MODEL_API", "google-cloud")
        self.model_name = os.environ.get("MODEL_NAME", config.model_id)
        self.model_base_url = os.environ.get("MODEL_BASE_URL", "").rstrip("/")
        self.model_api_key = os.environ.get("MODEL_API_KEY", "")
        self.token_usage: dict[str, int] = {
            "input": 0,
            "output": 0,
            "cache_read": 0,
            "total": 0,
        }
        self._has_credentials = bool(self.model_base_url and self.model_api_key)

    def has_credentials(self) -> bool:
        return self._has_credentials

    def record_usage(
        self,
        input_tokens: int,
        output_tokens: int,
        cache_read_tokens: int = 0,
    ):
        self.token_usage["input"] += input_tokens
        self.token_usage["output"] += output_tokens
        self.token_usage["cache_read"] += cache_read_tokens
        self.token_usage["total"] += input_tokens + output_tokens

    async def _log(self, session: Any, text: str):
        log = getattr(session, "log", None)
        if callable(log):
            try:
                await log(text[:20000])
            except Exception:  # noqa: BLE001
                pass

    async def chat_with_tools(
        self,
        messages: list[dict[str, Any]],
        tools: list[ToolSchema],
        session: Any = None,
        tool_choice: str = "auto",
    ) -> dict[str, Any]:
        """
        Send a chat completion request with tool definitions.
        Returns a dict: {"role": "assistant", "content": str, "tool_calls": [...]}.
        """
        if not self._has_credentials:
            await self._log(
                session,
                "No model credentials configured (MODEL_BASE_URL/MODEL_API_KEY);"
                " cannot call the model.",
            )
            return {
                "role": "assistant",
                "content": (
                    "No model endpoint is configured for this harness, so no"
                    " task work was performed."
                ),
            }

        from openai import AsyncOpenAI  # type: ignore

        openai_tools = []
        for t in tools:
            params = t.parameters if isinstance(t.parameters, dict) else {}
            if params.get("type") != "object":
                params = {"type": "object", "properties": {}, **params}
            params.setdefault("properties", {})
            openai_tools.append(
                {
                    "type": "function",
                    "function": {
                        "name": t.name[:64],
                        "description": (t.description or t.name)[:1024],
                        "parameters": params,
                    },
                }
            )

        client = AsyncOpenAI(
            base_url=self.model_base_url,
            api_key=self.model_api_key,
            timeout=900.0,
            max_retries=0,
        )
        last_exc: Optional[BaseException] = None
        try:
            for attempt in range(2):
                if session is not None and self._session_cancelled(session):
                    raise taskbridge.Cancelled()
                try:
                    kwargs: dict[str, Any] = {
                        "model": self.model_name,
                        "messages": messages,
                    }
                    if openai_tools:
                        kwargs["tools"] = openai_tools
                        kwargs["tool_choice"] = tool_choice
                    response = await client.chat.completions.create(**kwargs)
                    return await self._parse_response(response, session)
                except asyncio.CancelledError:
                    raise
                except taskbridge.Cancelled:
                    raise
                except Exception as exc:  # noqa: BLE001
                    last_exc = exc
                    logger.warning(
                        "Model call failed (attempt %d): %s: %s",
                        attempt + 1,
                        type(exc).__name__,
                        exc,
                    )
                    await self._log(
                        session,
                        f"Model call failed (attempt {attempt + 1}/2):"
                        f" {type(exc).__name__}: {exc}"[:2000],
                    )
                    if attempt == 0:
                        await asyncio.sleep(2.0)
            detail = (
                f"{type(last_exc).__name__}: {last_exc}" if last_exc else "unknown"
            )
            return {
                "role": "assistant",
                "content": f"Model call failed after retry: {detail}",
            }
        finally:
            try:
                await client.close()
            except Exception:  # noqa: BLE001
                pass

    @staticmethod
    def _session_cancelled(session: Any) -> bool:
        ev = getattr(session, "cancelled", None)
        return bool(ev is not None and getattr(ev, "is_set", lambda: False)())

    async def _parse_response(self, response: Any, session: Any) -> dict[str, Any]:
        try:
            choice = response.choices[0]
            msg = choice.message
        except Exception as exc:  # noqa: BLE001
            raise RuntimeError(f"Malformed model response: {exc}") from exc

        usage = getattr(response, "usage", None)
        if usage is not None:
            prompt = getattr(usage, "prompt_tokens", 0) or 0
            completion = getattr(usage, "completion_tokens", 0) or 0
            cached = 0
            details = getattr(usage, "prompt_tokens_details", None)
            if details is not None:
                cached = getattr(details, "cached_tokens", 0) or 0
            try:
                prompt_i, completion_i, cached_i = (
                    max(0, int(prompt)),
                    max(0, int(completion)),
                    max(0, int(cached)),
                )
            except (TypeError, ValueError):
                prompt_i = completion_i = cached_i = 0
            if prompt_i or completion_i or cached_i:
                self.record_usage(prompt_i, completion_i, cached_i)
                usage_fn = getattr(session, "usage", None) if session else None
                if callable(usage_fn):
                    try:
                        await usage_fn(
                            model=self.model_name,
                            input_tokens=prompt_i,
                            output_tokens=completion_i,
                            cache_read_tokens=cached_i,
                        )
                    except Exception as exc:  # noqa: BLE001
                        logger.warning("Could not report usage: %s", exc)

        tool_calls = []
        for tc in getattr(msg, "tool_calls", None) or []:
            fn = getattr(tc, "function", None)
            if fn is None:
                continue
            tool_calls.append(
                {
                    "id": getattr(tc, "id", None) or str(uuid.uuid4()),
                    "type": "function",
                    "function": {
                        "name": getattr(fn, "name", "") or "",
                        "arguments": getattr(fn, "arguments", None) or "{}",
                    },
                }
            )
        return {
            "role": "assistant",
            "content": getattr(msg, "content", None) or "",
            "tool_calls": tool_calls,
        }


class ToolRegistry:
    """
    Dynamic tool registry with JSON schemas.
    Tools are discovered and registered at runtime.
    """

    def __init__(self):
        self._tools: dict[str, ToolSchema] = {}
        self._handlers: dict[str, Any] = {}

    def register(self, name: str, schema: ToolSchema, handler: Any):
        self._tools[name] = schema
        self._handlers[name] = handler

    def has(self, name: str) -> bool:
        return name in self._tools

    def get_schemas(self) -> list[ToolSchema]:
        return list(self._tools.values())

    def get_handler(self, name: str) -> Optional[Any]:
        return self._handlers.get(name)

    def list_names(self) -> list[str]:
        return list(self._tools.keys())


class PLEEngineeringAgent:
    """
    PLE Engineering Agent — Model-driven execution loop.

    Responsibilities:
      1. Understand the task from the protocol task message
      2. Discover files (through session.exec/read_file) and MCP tools
      3. Plan, execute, verify, repair
      4. Produce deliverables inside the task container through session.write_file
    """

    def __init__(
        self,
        config: AgentConfig | None = None,
        model: Any | None = None,
    ):
        self.config = config or AgentConfig()
        self.memory = TaskMemory()
        self.model = model if model is not None else ModelClient(self.config)
        self.registry = ToolRegistry()
        self.session: Any = None
        self._start_time: Optional[float] = None
        self._tool_call_count = 0
        self._turns = 0
        self._deliverables: dict[str, dict[str, Any]] = {}
        self._written_files: dict[str, dict[str, Any]] = {}
        self._file_cache: dict[str, str] = {}
        self._tempdir: Optional[str] = None
        self._mcp_clients: list[Any] = []

        # Register built-in tools (lazy imports to avoid circular deps)
        self._register_builtin_tools()

    # ------------------------------------------------------------------
    # Tool registration
    # ------------------------------------------------------------------
    def _register_builtin_tools(self):
        """Register built-in engineering tools with JSON schemas."""

        # Shell execution inside the task container
        self.registry.register(
            "exec",
            ToolSchema(
                name="exec",
                description=(
                    "Run a bash command inside the task container (in the task"
                    " workdir). Returns exit_code, output, truncated, timed_out."
                ),
                parameters={
                    "type": "object",
                    "properties": {
                        "command": {
                            "type": "string",
                            "description": "Shell command to run",
                        },
                        "timeout_sec": {
                            "type": "number",
                            "description": "Timeout in seconds (default 120, max 600)",
                        },
                    },
                    "required": ["command"],
                },
            ),
            self._handle_exec,
        )

        # Direct text file read from the task container
        self.registry.register(
            "read_file",
            ToolSchema(
                name="read_file",
                description=(
                    "Read a file from the task container. Text files return their"
                    " content; binary files return metadata only. Relative paths"
                    " resolve against the task workdir."
                ),
                parameters={
                    "type": "object",
                    "properties": {
                        "path": {
                            "type": "string",
                            "description": "File path in the task container",
                        },
                    },
                    "required": ["path"],
                },
            ),
            self._handle_read_file,
        )

        # Direct text file write into the task container
        self.registry.register(
            "write_file",
            ToolSchema(
                name="write_file",
                description=(
                    "Write a text file into the task container (creates parent"
                    " directories). Use content_b64 for binary data. Relative"
                    " paths resolve against the task workdir."
                ),
                parameters={
                    "type": "object",
                    "properties": {
                        "path": {
                            "type": "string",
                            "description": "Destination path in the task container",
                        },
                        "content": {
                            "type": "string",
                            "description": "UTF-8 text content",
                        },
                        "content_b64": {
                            "type": "string",
                            "description": "Base64-encoded binary content (alternative to content)",
                        },
                        "append": {
                            "type": "boolean",
                            "description": "Append instead of overwrite (default false)",
                        },
                    },
                    "required": ["path"],
                },
            ),
            self._handle_write_file,
        )

        # Excel reader
        self.registry.register(
            "excel_reader",
            ToolSchema(
                name="excel_reader",
                description=(
                    "Read Excel workbooks (.xlsx/.xls) in the task container and"
                    " extract sheets, tables, and cell values."
                ),
                parameters={
                    "type": "object",
                    "properties": {
                        "action": {
                            "type": "string",
                            "enum": ["read_all", "read_file", "extract_table"],
                            "description": "Operation to perform",
                        },
                        "target": {
                            "type": "string",
                            "description": "Directory or file path in the task container",
                        },
                        "sheet_name": {
                            "type": "string",
                            "description": "Specific sheet name (for read_file/extract_table)",
                        },
                        "table_range": {
                            "type": "string",
                            "description": "Cell range (e.g., 'A1:Z100')",
                        },
                    },
                    "required": ["action", "target"],
                },
            ),
            self._handle_excel_reader,
        )

        # PDF reader
        self.registry.register(
            "pdf_reader",
            ToolSchema(
                name="pdf_reader",
                description="Extract text and tables from PDF documents in the task container.",
                parameters={
                    "type": "object",
                    "properties": {
                        "action": {
                            "type": "string",
                            "enum": ["extract_text_and_tables", "extract_file"],
                            "description": "Operation to perform",
                        },
                        "target": {
                            "type": "string",
                            "description": "Directory or file path in the task container",
                        },
                    },
                    "required": ["action", "target"],
                },
            ),
            self._handle_pdf_reader,
        )

        # Calculator
        self.registry.register(
            "calculator",
            ToolSchema(
                name="calculator",
                description="Perform unit-aware engineering calculations.",
                parameters={
                    "type": "object",
                    "properties": {
                        "action": {
                            "type": "string",
                            "enum": ["compute", "convert_units", "multiply"],
                            "description": "Calculation to perform",
                        },
                        "expression": {
                            "type": "string",
                            "description": "Arithmetic expression (for compute)",
                        },
                        "value": {
                            "type": "number",
                            "description": "Value to convert",
                        },
                        "from_unit": {
                            "type": "string",
                            "description": "Source unit",
                        },
                        "to_unit": {
                            "type": "string",
                            "description": "Target unit",
                        },
                        "quantity": {
                            "type": "number",
                            "description": "Quantity (for multiply)",
                        },
                        "unit": {
                            "type": "string",
                            "description": "Unit of quantity",
                        },
                        "rate": {
                            "type": "number",
                            "description": "Rate (for multiply)",
                        },
                        "rate_unit": {
                            "type": "string",
                            "description": "Unit of rate",
                        },
                    },
                    "required": ["action"],
                },
            ),
            self._handle_calculator,
        )

        # Cost estimation
        self.registry.register(
            "cost_estimation",
            ToolSchema(
                name="cost_estimation",
                description=(
                    "Extract quantities, match unit rates, calculate adjustments,"
                    " detect missing items."
                ),
                parameters={
                    "type": "object",
                    "properties": {
                        "action": {
                            "type": "string",
                            "enum": [
                                "extract_quantities_and_rates",
                                "calculate_adjustments",
                                "detect_missing_items",
                            ],
                            "description": "Cost estimation operation",
                        },
                        "estimate_data": {
                            "type": "object",
                            "description": "Estimate data from excel_reader",
                        },
                        "quantities": {
                            "type": "object",
                            "description": "Quantities from extract step",
                        },
                        "rates": {
                            "type": "object",
                            "description": "Unit rates from extract step",
                        },
                        "params": {
                            "type": "object",
                            "description": "Additional parameters",
                        },
                    },
                    "required": ["action"],
                },
            ),
            self._handle_cost_estimation,
        )

        # Word reader
        self.registry.register(
            "word_reader",
            ToolSchema(
                name="word_reader",
                description=(
                    "Read Word documents (.docx) in the task container and extract"
                    " paragraphs, tables, and metadata."
                ),
                parameters={
                    "type": "object",
                    "properties": {
                        "action": {
                            "type": "string",
                            "enum": ["read_all", "read_file"],
                            "description": "Operation to perform",
                        },
                        "target": {
                            "type": "string",
                            "description": "Directory or file path in the task container",
                        },
                    },
                    "required": ["action", "target"],
                },
            ),
            self._handle_word_reader,
        )

        # Word generator
        self.registry.register(
            "word_generator",
            ToolSchema(
                name="word_generator",
                description=(
                    "Generate professional engineering memos and reports as .docx"
                    " files inside the task container."
                ),
                parameters={
                    "type": "object",
                    "properties": {
                        "action": {
                            "type": "string",
                            "enum": ["generate_memo", "generate_report"],
                            "description": "Document type to generate",
                        },
                        "title": {
                            "type": "string",
                            "description": "Document title",
                        },
                        "executive_summary": {
                            "type": "string",
                            "description": "Executive summary (for generate_report)",
                        },
                        "findings": {
                            "type": "array",
                            "description": "Findings list of {heading, body} (for generate_report)",
                        },
                        "recommendations": {
                            "type": "array",
                            "description": "List of recommendation strings (for generate_report)",
                        },
                        "sections": {
                            "type": "array",
                            "description": "Document sections (for generate_memo)",
                        },
                        "output_path": {
                            "type": "string",
                            "description": "Output .docx path inside task container",
                        },
                    },
                    "required": ["action", "title", "output_path"],
                },
            ),
            self._handle_word_generator,
        )

        # Email reader
        self.registry.register(
            "email_reader",
            ToolSchema(
                name="email_reader",
                description="Parse email files (.eml/.msg) and extract content, attachments, dates.",
                parameters={
                    "type": "object",
                    "properties": {
                        "action": {
                            "type": "string",
                            "enum": ["read_all", "read_file"],
                            "description": "Operation to perform",
                        },
                        "target": {
                            "type": "string",
                            "description": "Directory or file path in the task container",
                        },
                    },
                    "required": ["action", "target"],
                },
            ),
            self._handle_email_reader,
        )

        # CAD / IFC reader
        self.registry.register(
            "cad_reader",
            ToolSchema(
                name="cad_reader",
                description="Scan CAD/BIM files and read IFC models in the task container.",
                parameters={
                    "type": "object",
                    "properties": {
                        "action": {
                            "type": "string",
                            "enum": ["read_directory", "read_ifc"],
                            "description": "Operation to perform",
                        },
                        "target": {
                            "type": "string",
                            "description": "Directory or file path in the task container",
                        },
                    },
                    "required": ["action", "target"],
                },
            ),
            self._handle_cad_reader,
        )

        # Deliverable producer
        self.registry.register(
            "produce_deliverable",
            ToolSchema(
                name="produce_deliverable",
                description=(
                    "Write the final content of a deliverable file at the exact"
                    " path required by the task. Use format markdown/json/text for"
                    " text deliverables, or content_b64 for binary files."
                ),
                parameters={
                    "type": "object",
                    "properties": {
                        "path": {
                            "type": "string",
                            "description": "Deliverable path (exact filename required by the task)",
                        },
                        "content": {
                            "type": "string",
                            "description": "Text content of the deliverable",
                        },
                        "content_b64": {
                            "type": "string",
                            "description": "Base64-encoded binary content (alternative to content)",
                        },
                        "format": {
                            "type": "string",
                            "enum": ["text", "json", "markdown"],
                            "description": "Content format",
                            "default": "text",
                        },
                    },
                    "required": ["path"],
                },
            ),
            self._handle_produce_deliverable,
        )

    # ------------------------------------------------------------------
    # Session / path helpers
    # ------------------------------------------------------------------
    def _resolve_path(self, path: Any) -> str:
        """Resolves a path against the task workdir (POSIX semantics)."""
        raw = str(path or ".").strip() or "."
        if raw.startswith("/"):
            resolved = posixpath.normpath(raw)
        else:
            base = str(getattr(self.session, "workdir", "/") or "/")
            resolved = posixpath.normpath(posixpath.join(base, raw))
        if resolved.startswith("//"):
            resolved = "/" + resolved.lstrip("/")
        return resolved

    def _ensure_tempdir(self) -> str:
        if self._tempdir is None:
            self._tempdir = tempfile.mkdtemp(prefix="ple-agent-")
        return self._tempdir

    async def _log(self, text: str):
        log = getattr(self.session, "log", None) if self.session else None
        if callable(log):
            try:
                await log(str(text)[:20000])
            except Exception:  # noqa: BLE001
                pass
        logger.info("%s", str(text)[:2000])

    async def _container_entries(self, target: str) -> tuple[str, str, list[str]]:
        """Lists regular files under `target` in the task container.

        Returns (resolved_path, kind, files) where kind is one of
        "__DIR__", "__FILE__", "__MISSING__".
        """
        resolved = self._resolve_path(target)
        q = shlex.quote(resolved)
        cmd = (
            f"if [ -d {q} ]; then echo __DIR__; "
            f"find {q} -type f 2>/dev/null | head -n 400; "
            f"elif [ -e {q} ]; then echo __FILE__; printf '%s\\n' {q}; "
            "else echo __MISSING__; fi"
        )
        try:
            result = await self.session.exec(cmd, timeout_sec=60)
        except taskbridge.Cancelled:
            raise
        except asyncio.CancelledError:
            raise
        except Exception:
            return resolved, "__MISSING__", []
        lines = [
            ln.strip()
            for ln in str(result.get("output") or "").splitlines()
            if ln.strip()
        ]
        kind = lines[0] if lines else "__MISSING__"
        if kind == "__DIR__":
            files = [ln for ln in lines[1:] if ln.startswith("/")]
        elif kind == "__FILE__":
            files = lines[1:2]
        else:
            return resolved, "__MISSING__", []
        return resolved, kind, files

    async def _local_copy(self, container_path: str) -> str:
        """Fetches a container file via read_file into a local temp cache."""
        cached = self._file_cache.get(container_path)
        if cached and os.path.isfile(cached):
            return cached
        result = await self.session.read_result(container_path)
        if not result.get("ok"):
            raise RuntimeError(
                str(result.get("error") or f"could not read {container_path}")
            )
        if result.get("truncated"):
            raise RuntimeError(
                f"{container_path} is {result.get('size')} bytes, too large for"
                " a single read_file request"
            )
        try:
            data = base64.b64decode(result.get("content_b64") or "")
        except Exception as exc:  # noqa: BLE001
            raise RuntimeError(f"invalid base64 for {container_path}: {exc}") from exc
        tempdir = self._ensure_tempdir()
        digest = hashlib.sha1(container_path.encode("utf-8")).hexdigest()[:12]
        safe = re.sub(r"[^A-Za-z0-9._-]", "_", posixpath.basename(container_path)) or "file"
        local = os.path.join(tempdir, f"{digest}_{safe}")
        with open(local, "wb") as fh:
            fh.write(data)
        self._file_cache[container_path] = local
        return local

    async def _fetch_matching(
        self, target: str, extensions: set[str]
    ) -> dict[str, dict[str, Any]]:
        """Materializes files under target with matching extensions.

        Returns {relative_path: {"container_path": ..., "local": ...}} or
        {"__error__": {"error": ...}} when the target is missing.
        """
        resolved, kind, files = await self._container_entries(target)
        if kind == "__MISSING__":
            return {"__error__": {"error": f"Path not found in task container: {target}"}}
        base = resolved if kind == "__DIR__" else posixpath.dirname(resolved) or "/"
        out: dict[str, dict[str, Any]] = {}
        for file_path in files:
            ext = posixpath.splitext(file_path)[1].lower()
            if ext not in extensions:
                continue
            rel = posixpath.relpath(file_path, base)
            try:
                local = await self._local_copy(file_path)
                out[rel] = {"container_path": file_path, "local": local}
            except taskbridge.Cancelled:
                raise
            except asyncio.CancelledError:
                raise
            except Exception as exc:  # noqa: BLE001
                out[rel] = {"container_path": file_path, "error": str(exc)}
        return out

    # ------------------------------------------------------------------
    # Tool handlers (built-in)
    # ------------------------------------------------------------------
    async def _handle_exec(self, args: dict[str, Any]) -> Any:
        command = args.get("command")
        if not isinstance(command, str) or not command.strip():
            return {"error": "Missing required parameter: command"}
        timeout = args.get("timeout_sec", 120)
        try:
            timeout_i = int(float(timeout))
        except (TypeError, ValueError):
            timeout_i = 120
        timeout_i = max(1, min(timeout_i, 600))
        try:
            result = await self.session.exec(command, timeout_sec=timeout_i)
        except taskbridge.TaskError as exc:
            return {"error": str(exc)}
        output = str(result.get("output") or "")
        clipped = _clip_middle(output, MAX_EXEC_OUTPUT_CHARS)
        return {
            "exit_code": result.get("exit_code"),
            "output": clipped,
            "truncated": bool(result.get("truncated")) or clipped != output,
            "timed_out": bool(result.get("timed_out")),
        }

    async def _handle_read_file(self, args: dict[str, Any]) -> Any:
        path = args.get("path")
        if not isinstance(path, str) or not path.strip():
            return {"error": "Missing required parameter: path"}
        resolved = self._resolve_path(path)
        try:
            result = await self.session.read_result(resolved)
        except taskbridge.TaskError as exc:
            return {"error": str(exc), "path": resolved}
        if not result.get("ok"):
            return {
                "error": str(result.get("error") or "read failed"),
                "path": resolved,
            }
        if result.get("truncated"):
            return {
                "error": "File is too large to read in one request",
                "path": resolved,
                "size": result.get("size"),
            }
        try:
            data = base64.b64decode(result.get("content_b64") or "")
        except Exception as exc:  # noqa: BLE001
            return {"error": f"Invalid file payload: {exc}", "path": resolved}
        if b"\x00" in data[:4096]:
            return {
                "path": resolved,
                "size": len(data),
                "binary": True,
                "message": (
                    "Binary file. Use excel_reader, pdf_reader, word_reader or"
                    " exec to inspect it, or read it with an MCP tool."
                ),
            }
        text = data.decode("utf-8", "replace")
        clipped = _clip_middle(text, MAX_READ_PREVIEW_CHARS)
        return {
            "path": resolved,
            "size": len(data),
            "text": clipped,
            "truncated": clipped != text,
        }

    async def _read_write_payload(
        self, args: dict[str, Any], allow_append: bool = True
    ) -> tuple[Optional[bytes], Optional[str], bool]:
        """Decodes text/base64 content from write tool args."""
        content_b64 = args.get("content_b64")
        if content_b64 is not None:
            if not isinstance(content_b64, str):
                return None, "content_b64 must be base64 text", False
            try:
                data = base64.b64decode(content_b64, validate=True)
            except Exception:  # noqa: BLE001
                return None, "content_b64 is not valid base64", False
        else:
            content = args.get("content")
            if content is None:
                return None, "Missing required parameter: content (or content_b64)", False
            if isinstance(content, (dict, list)):
                text = json.dumps(content, ensure_ascii=False, indent=2)
            else:
                text = str(content)
            data = text.encode("utf-8")
        append = bool(args.get("append")) if allow_append else False
        return data, None, append

    async def _handle_write_file(self, args: dict[str, Any]) -> Any:
        path = args.get("path")
        if not isinstance(path, str) or not path.strip():
            return {"error": "Missing required parameter: path"}
        data, err, append = await self._read_write_payload(args)
        if err or data is None:
            return {"error": err or "no content"}
        resolved = self._resolve_path(path)
        try:
            size = await self.session.write_file(resolved, data, append=append)
        except taskbridge.TaskError as exc:
            return {"error": str(exc), "path": resolved}
        self._written_files[resolved] = {"size": size, "tool": "write_file"}
        return {"status": "ok", "path": resolved, "size": size}

    async def _handle_produce_deliverable(self, args: dict[str, Any]) -> Any:
        """Write deliverable content to its path inside the task container."""
        path = args.get("path")
        if not isinstance(path, str) or not path.strip():
            return {"error": "Missing required parameter: path"}
        data, err, _ = await self._read_write_payload(args, allow_append=False)
        if err or data is None:
            return {"error": err or "no content"}
        resolved = self._resolve_path(path)
        try:
            size = await self.session.write_file(resolved, data)
        except taskbridge.TaskError as exc:
            return {"error": str(exc), "path": resolved}
        info = {"size": size, "tool": "produce_deliverable"}
        self._deliverables[resolved] = info
        self._written_files[resolved] = info
        return {"status": "ok", "path": resolved, "size": size}

    async def _handle_excel_reader(self, args: dict[str, Any]) -> Any:
        from tools.excel_reader import ExcelReader

        reader = ExcelReader()
        action = args.get("action") or "read_all"
        target = args.get("target") or "."
        try:
            if action == "read_all":
                files = await self._fetch_matching(target, {".xlsx", ".xls"})
                if "__error__" in files:
                    return files["__error__"]
                results: dict[str, Any] = {}
                for rel, entry in files.items():
                    if "error" in entry:
                        results[rel] = {"error": entry["error"], "file": entry["container_path"]}
                        continue
                    try:
                        data = reader.read_file(entry["local"])
                        data["file"] = entry["container_path"]
                        results[rel] = data
                    except Exception as exc:  # noqa: BLE001
                        results[rel] = {
                            "error": f"{type(exc).__name__}: {exc}",
                            "file": entry["container_path"],
                        }
                if not results:
                    return {"files": {}, "message": f"No .xlsx/.xls files found under {target}"}
                return results
            resolved = self._resolve_path(target)
            local = await self._local_copy(resolved)
            if action == "read_file":
                data = reader.read_file(local, args.get("sheet_name"))
                data["file"] = resolved
                return data
            if action == "extract_table":
                rows = reader.extract_table(
                    local, args.get("sheet_name"), args.get("table_range")
                )
                return {"file": resolved, "rows": rows}
            return {"error": f"Unknown action: {action}"}
        except taskbridge.Cancelled:
            raise
        except asyncio.CancelledError:
            raise
        except Exception as exc:  # noqa: BLE001
            return {"error": f"{type(exc).__name__}: {exc}", "target": target}

    async def _handle_pdf_reader(self, args: dict[str, Any]) -> Any:
        from tools.pdf_reader import PDFReader

        reader = PDFReader()
        action = args.get("action")
        target = args.get("target", ".")
        try:
            if action == "extract_text_and_tables":
                files = await self._fetch_matching(target, {".pdf"})
                if "__error__" in files:
                    return files["__error__"]
                results: dict[str, Any] = {}
                for rel, entry in files.items():
                    if "error" in entry:
                        results[rel] = {"error": entry["error"], "file": entry["container_path"]}
                        continue
                    try:
                        data = reader.extract_file(entry["local"])
                        data["file"] = entry["container_path"]
                        results[rel] = data
                    except Exception as exc:  # noqa: BLE001
                        results[rel] = {
                            "error": f"{type(exc).__name__}: {exc}",
                            "file": entry["container_path"],
                        }
                if not results:
                    return {"files": {}, "message": f"No .pdf files found under {target}"}
                return results
            if action == "extract_file":
                resolved = self._resolve_path(target)
                local = await self._local_copy(resolved)
                data = reader.extract_file(local)
                data["file"] = resolved
                return data
            return {"error": f"Unknown action: {action}"}
        except taskbridge.Cancelled:
            raise
        except asyncio.CancelledError:
            raise
        except Exception as exc:  # noqa: BLE001
            return {"error": f"{type(exc).__name__}: {exc}", "target": target}

    async def _handle_calculator(self, args: dict[str, Any]) -> Any:
        from tools.calculator import Calculator

        calc = Calculator()
        action = args.get("action")
        if action == "compute":
            return calc.compute(args.get("expression"), args.get("units"))
        if action == "convert_units":
            return calc.convert(
                args.get("value"), args.get("from_unit"), args.get("to_unit")
            )
        if action == "multiply":
            return calc.multiply(
                args.get("quantity"),
                args.get("unit"),
                args.get("rate"),
                args.get("rate_unit"),
            )
        return {"error": f"Unknown action: {action}"}

    async def _handle_cost_estimation(self, args: dict[str, Any]) -> Any:
        from specialists.cost_estimation import (
            extract_quantities,
            match_unit_rates,
            calculate_adjustments,
            detect_missing_items,
        )

        action = args.get("action")
        if action == "extract_quantities_and_rates":
            ed = args.get("estimate_data", {})
            if not isinstance(ed, dict):
                return {"error": "estimate_data must be an object from excel_reader"}
            return {
                "quantities": extract_quantities(ed),
                "rates": match_unit_rates(ed),
            }
        if action == "calculate_adjustments":
            return calculate_adjustments(
                args.get("quantities", {}),
                args.get("rates", {}),
                args.get("params", {}),
            )
        if action == "detect_missing_items":
            return detect_missing_items(
                args.get("estimate_data", {}),
                args.get("params", {}).get("reference_items", []),
            )
        return {"error": f"Unknown action: {action}"}

    async def _handle_word_reader(self, args: dict[str, Any]) -> Any:
        from tools.word_reader import WordReader

        reader = WordReader()
        action = args.get("action")
        target = args.get("target", ".")
        try:
            if action == "read_all":
                files = await self._fetch_matching(target, {".docx"})
                if "__error__" in files:
                    return files["__error__"]
                results: dict[str, Any] = {}
                for rel, entry in files.items():
                    if "error" in entry:
                        results[rel] = {"error": entry["error"], "file": entry["container_path"]}
                        continue
                    data = reader.read_file(entry["local"])
                    data["file"] = entry["container_path"]
                    results[rel] = data
                if not results:
                    return {"files": {}, "message": f"No .docx files found under {target}"}
                return results
            if action == "read_file":
                resolved = self._resolve_path(target)
                local = await self._local_copy(resolved)
                data = reader.read_file(local)
                data["file"] = resolved
                return data
            return {"error": f"Unknown action: {action}"}
        except taskbridge.Cancelled:
            raise
        except asyncio.CancelledError:
            raise
        except Exception as exc:  # noqa: BLE001
            return {"error": f"{type(exc).__name__}: {exc}", "target": target}

    async def _handle_word_generator(self, args: dict[str, Any]) -> Any:
        from tools.word_generator import WordGenerator

        action = args.get("action")
        output_path = args.get("output_path") or "memo.docx"
        resolved = self._resolve_path(output_path)
        tempdir = self._ensure_tempdir()
        local_out = os.path.join(tempdir, f"generated_{uuid.uuid4().hex[:10]}.docx")
        gen = WordGenerator()
        if action == "generate_memo":
            res = gen.generate_memo(
                title=args.get("title", "Engineering Memo"),
                sections=args.get("sections", []),
                output_path=local_out,
            )
        elif action == "generate_report":
            res = gen.generate_report(
                title=args.get("title", "Engineering Report"),
                executive_summary=args.get("executive_summary", ""),
                findings=args.get("findings", []),
                recommendations=args.get("recommendations", []),
                output_path=local_out,
            )
        else:
            return {"error": f"Unknown action: {action}"}
        if not isinstance(res, dict) or res.get("error"):
            return res if isinstance(res, dict) else {"error": "generation failed"}
        try:
            with open(local_out, "rb") as fh:
                data = fh.read()
            size = await self.session.write_file(resolved, data)
        except taskbridge.TaskError as exc:
            return {"error": str(exc), "output_path": resolved}
        finally:
            try:
                os.remove(local_out)
            except OSError:
                pass
        info = {"size": size, "tool": "word_generator"}
        self._deliverables[resolved] = info
        self._written_files[resolved] = info
        return {"status": "ok", "output_path": resolved, "size": size}

    async def _handle_email_reader(self, args: dict[str, Any]) -> Any:
        from tools.email_reader import EmailReader

        reader = EmailReader()
        action = args.get("action")
        target = args.get("target", ".")
        try:
            if action == "read_all":
                files = await self._fetch_matching(target, {".eml", ".msg"})
                if "__error__" in files:
                    return files["__error__"]
                results: dict[str, Any] = {}
                for rel, entry in files.items():
                    if "error" in entry:
                        results[rel] = {"error": entry["error"], "file": entry["container_path"]}
                        continue
                    data = reader.read_file(entry["local"])
                    data["file"] = entry["container_path"]
                    results[rel] = data
                if not results:
                    return {"files": {}, "message": f"No .eml/.msg files found under {target}"}
                return results
            if action == "read_file":
                resolved = self._resolve_path(target)
                local = await self._local_copy(resolved)
                data = reader.read_file(local)
                data["file"] = resolved
                return data
            return {"error": f"Unknown action: {action}"}
        except taskbridge.Cancelled:
            raise
        except asyncio.CancelledError:
            raise
        except Exception as exc:  # noqa: BLE001
            return {"error": f"{type(exc).__name__}: {exc}", "target": target}

    async def _handle_cad_reader(self, args: dict[str, Any]) -> Any:
        from tools.cad_reader import CADReader

        reader = CADReader()
        action = args.get("action")
        target = args.get("target", ".")
        try:
            if action == "read_directory":
                resolved = self._resolve_path(target)
                q = shlex.quote(resolved)
                cmd = (
                    f"if [ -d {q} ]; then echo __DIR__; "
                    f"find {q} -type f 2>/dev/null | head -n 400 | "
                    "while IFS= read -r f; do "
                    "printf '%s\\t%s\\n' \"$(wc -c < \"$f\" 2>/dev/null)\" \"$f\"; "
                    "done; "
                    f"elif [ -e {q} ]; then echo __FILE__; "
                    f"printf '%s\\t%s\\n' \"$(wc -c < {q} 2>/dev/null)\" {q}; "
                    "else echo __MISSING__; fi"
                )
                result = await self.session.exec(cmd, timeout_sec=60)
                lines = [
                    ln for ln in str(result.get("output") or "").splitlines() if ln.strip()
                ]
                kind = lines[0].strip() if lines else "__MISSING__"
                if kind == "__MISSING__":
                    return {"error": f"Path not found in task container: {target}"}
                base = resolved if kind == "__DIR__" else (posixpath.dirname(resolved) or "/")
                files: list[dict[str, Any]] = []
                for ln in lines[1:]:
                    size_s, sep, p = ln.partition("\t")
                    if not sep:
                        continue
                    try:
                        size = int(size_s.strip() or 0)
                    except ValueError:
                        size = 0
                    ext = posixpath.splitext(p)[1].lower()
                    files.append(
                        {
                            "path": posixpath.relpath(p, base),
                            "type": ext,
                            "bytes": size,
                        }
                    )
                return {
                    "files": files,
                    "ifc_models": [f["path"] for f in files if f["type"] == ".ifc"],
                }
            if action == "read_ifc":
                resolved = self._resolve_path(target)
                local = await self._local_copy(resolved)
                res = reader.read_ifc(local)
                if isinstance(res, dict):
                    res["file"] = resolved
                return res
            return {"error": f"Unknown action: {action}"}
        except taskbridge.Cancelled:
            raise
        except asyncio.CancelledError:
            raise
        except Exception as exc:  # noqa: BLE001
            return {"error": f"{type(exc).__name__}: {exc}", "target": target}

    # ------------------------------------------------------------------
    # MCP tool discovery
    # ------------------------------------------------------------------
    def _unique_tool_name(self, base: str) -> str:
        name = base[:64] or "mcp_tool"
        if not self.registry.has(name):
            return name
        for i in range(2, 1000):
            suffix = f"_{i}"
            candidate = base[: 64 - len(suffix)] + suffix
            if not self.registry.has(candidate):
                return candidate
        return base[:60] + "_" + uuid.uuid4().hex[:3]

    @staticmethod
    def _format_mcp_result(result: Any) -> Any:
        if not isinstance(result, dict):
            return result
        texts: list[str] = []
        content = result.get("content")
        if isinstance(content, list):
            for item in content:
                if not isinstance(item, dict):
                    continue
                kind = item.get("type")
                if kind == "text" and isinstance(item.get("text"), str):
                    texts.append(item["text"])
                elif kind == "image":
                    texts.append("[image content omitted]")
                elif kind == "resource":
                    resource = item.get("resource")
                    if isinstance(resource, dict):
                        if isinstance(resource.get("text"), str):
                            texts.append(resource["text"])
                        else:
                            texts.append(
                                f"[resource {resource.get('uri', '')} omitted]"
                            )
                    else:
                        texts.append("[resource omitted]")
                else:
                    compact = {
                        k: v
                        for k, v in item.items()
                        if k not in ("data", "blob")
                    }
                    texts.append(json.dumps(compact, ensure_ascii=False, default=str)[:1000])
        out: dict[str, Any] = {}
        if texts:
            out["text"] = "\n".join(texts)
        if result.get("structuredContent") is not None:
            out["structured_content"] = result["structuredContent"]
        if result.get("isError"):
            out["is_error"] = True
        if not out:
            out = {k: v for k, v in result.items() if k not in ("_meta",)}
        return out

    async def _discover_mcp_tools(self, session: Any) -> None:
        servers = getattr(session, "mcp_servers", None) or []
        for server in servers:
            if not isinstance(server, dict):
                continue
            server_name = str(server.get("name") or "mcp")
            url = str(server.get("url") or "")
            if not url:
                continue
            try:
                client = taskbridge.MCPClient(
                    session, url, client="ple-engineering-agent", timeout_sec=180
                )
                await client.initialize()
                found = await client.list_tools()
                self._mcp_clients.append(client)
            except taskbridge.Cancelled:
                raise
            except asyncio.CancelledError:
                raise
            except Exception as exc:  # noqa: BLE001
                await self._log(
                    f"MCP server '{server_name}' unavailable: {type(exc).__name__}: {exc}"
                )
                continue

            registered = 0
            for tool in found:
                tool_name = str(tool.get("name") or "").strip()
                if not tool_name:
                    continue
                raw_base = f"{server_name}__{tool_name}"
                base = re.sub(r"[^A-Za-z0-9_-]", "_", raw_base)
                if not base or base[0].isdigit():
                    base = "mcp_" + base
                exposed = self._unique_tool_name(base)
                schema = tool.get("inputSchema")
                parameters = (
                    schema
                    if isinstance(schema, dict)
                    else {"type": "object", "properties": {}}
                )
                if parameters.get("type") != "object":
                    parameters = {
                        "type": "object",
                        "properties": parameters.get("properties", {}),
                    }
                parameters.setdefault("properties", {})
                description = str(tool.get("description") or "").strip()
                full_desc = (
                    f"[MCP server: {server_name}] {description}"
                    if description
                    else f"[MCP server: {server_name}] Tool {tool_name}"
                )

                def make_handler(c: Any, t_name: str):
                    async def handler(tool_args: dict[str, Any]) -> Any:
                        if not isinstance(tool_args, dict):
                            tool_args = {}
                        try:
                            res = await c.call_tool(t_name, tool_args)
                        except taskbridge.MCPError as exc:
                            return {"error": str(exc)}
                        return self._format_mcp_result(res)

                    return handler

                self.registry.register(
                    exposed,
                    ToolSchema(
                        name=exposed,
                        description=full_desc[:1024],
                        parameters=parameters,
                    ),
                    make_handler(client, tool_name),
                )
                registered += 1
            await self._log(
                f"MCP server '{server_name}': {registered} tool(s) available"
            )

    # ------------------------------------------------------------------
    # Main execution loop
    # ------------------------------------------------------------------
    def _cancelled(self, session: Any) -> bool:
        ev = getattr(session, "cancelled", None)
        return bool(ev is not None and getattr(ev, "is_set", lambda: False)())

    def _time_left(self, session: Any) -> Optional[float]:
        fn = getattr(session, "time_left", None)
        if callable(fn):
            try:
                left = fn()
                return float(left) if left is not None else None
            except Exception:  # noqa: BLE001
                return None
        return None

    async def run(self, session: Any) -> str:
        """Runs the agent loop for one protocol task session.

        Returns the final summary string (also stored on session.final_message).
        """
        self.session = session
        self._start_time = time.time()
        self._tool_call_count = 0
        self._turns = 0
        self._deliverables = {}
        self._written_files = {}
        self._file_cache = {}
        self._mcp_clients = []

        instruction = str(getattr(session, "instruction", "") or "")
        workdir = str(getattr(session, "workdir", "/") or "/")
        task_id = str(getattr(session, "session_id", None) or "task")
        self.memory.reset(task_id=task_id, task_dir=workdir, instruction=instruction)
        self.memory.record(
            "task_start",
            {
                "instruction": instruction[:500],
                "workdir": workdir,
                "mcp_servers": list(getattr(session, "mcp_servers", None) or []),
            },
        )

        await self._log(
            f"PLE Engineering Agent started (workdir={workdir},"
            f" mcp_servers={len(getattr(session, 'mcp_servers', None) or [])})"
        )

        final_text = ""
        stopped_reason = ""
        errors: list[str] = []
        correction_pass = 0
        last_issue_signature: Optional[tuple[str, ...]] = None
        final_outputs: dict[str, Any] = {}

        try:
            await self._discover_mcp_tools(session)
            messages: list[dict[str, Any]] = [
                {"role": "system", "content": self._build_system_prompt(workdir)},
                {"role": "user", "content": instruction},
            ]

            while True:
                if self._cancelled(session):
                    stopped_reason = "cancelled"
                    break
                left = self._time_left(session)
                if left is not None and left <= 5.0:
                    stopped_reason = "timeout"
                    await self._log("Time budget nearly exhausted; stopping.")
                    break
                if self._tool_call_count >= self.config.max_tool_calls:
                    stopped_reason = "max_tool_calls"
                    await self._log("Tool call limit reached; stopping.")
                    break
                if self._turns >= self.config.max_turns:
                    stopped_reason = "max_turns"
                    await self._log("Turn limit reached; stopping.")
                    break

                self._turns += 1
                tools = self.registry.get_schemas()
                call = self.model.chat_with_tools(messages, tools, session=session)
                if left is not None:
                    try:
                        response = await asyncio.wait_for(
                            call, timeout=max(5.0, left - 2.0)
                        )
                    except asyncio.TimeoutError:
                        stopped_reason = "timeout"
                        await self._log("Model call timed out against the task deadline.")
                        break
                else:
                    response = await call

                if self._cancelled(session):
                    stopped_reason = "cancelled"
                    break

                tool_calls = response.get("tool_calls") or []
                if not tool_calls:
                    final_text = str(response.get("content") or "").strip()
                    self.memory.record("model_final_answer", {"text": final_text[:1000]})
                    break

                messages.append(
                    {
                        "role": "assistant",
                        "content": response.get("content") or None,
                        "tool_calls": tool_calls,
                    }
                )

                for tc in tool_calls:
                    call_id = str(tc.get("id") or uuid.uuid4())
                    fn = tc.get("function") or {}
                    func_name = str(fn.get("name") or "")
                    raw_args = fn.get("arguments", {})

                    if self._cancelled(session):
                        result = ToolResult(call_id, False, None, "cancelled")
                    elif self._tool_call_count >= self.config.max_tool_calls:
                        result = ToolResult(
                            call_id, False, None, "Tool call limit reached"
                        )
                    else:
                        args, parse_error = self._parse_tool_args(raw_args)
                        if parse_error:
                            result = ToolResult(call_id, False, None, parse_error)
                        else:
                            self._tool_call_count += 1
                            result = await self._execute_tool_call(
                                func_name, args, call_id
                            )

                    if result.success:
                        final_outputs[func_name] = result.result
                    payload = (
                        result.result
                        if result.success
                        else {"error": result.error, "result": result.result}
                    )
                    content = json.dumps(payload, ensure_ascii=False, default=str)
                    content = _clip_middle(content, MAX_TOOL_RESULT_CHARS)
                    messages.append(
                        {
                            "role": "tool",
                            "tool_call_id": call_id,
                            "content": content,
                        }
                    )

                if self._cancelled(session):
                    stopped_reason = "cancelled"
                    break

                # Independent verification of deliverables written so far.
                if self._deliverables or self._written_files:
                    review = await self._verify_outputs(final_outputs)
                    self.memory.record(
                        f"review_pass_{correction_pass}",
                        {"passed": review.passed, "issues": [i.message for i in review.issues]},
                    )
                    if not review.passed:
                        signature = tuple(i.message for i in review.issues)
                        if (
                            correction_pass < self.config.max_correction_passes
                            and signature != last_issue_signature
                        ):
                            correction_pass += 1
                            last_issue_signature = signature
                            messages.append(
                                {
                                    "role": "user",
                                    "content": (
                                        "Independent verification found issues:\n"
                                        + "\n".join(f"- {i.message}" for i in review.issues)
                                        + "\nPlease fix these issues using the available"
                                        " tools, then finish with a summary."
                                    ),
                                }
                            )

        except taskbridge.Cancelled:
            stopped_reason = "cancelled"
        except asyncio.CancelledError:
            stopped_reason = "cancelled"
        except Exception as exc:  # noqa: BLE001
            logger.exception("Agent loop failed: %s", exc)
            errors.append(f"{type(exc).__name__}: {exc}")
            try:
                await self._log(f"Agent loop error: {type(exc).__name__}: {exc}"[:2000])
            except Exception:  # noqa: BLE001
                pass
        finally:
            self._cleanup_temp()

        if stopped_reason == "cancelled":
            await self._log("Task cancelled; writing final summary.")
        elif stopped_reason == "timeout":
            await self._log("Task time limit reached; writing final summary.")

        summary = self._build_summary(final_text, stopped_reason, errors)
        self.memory.record(
            "task_complete",
            {
                "stopped_reason": stopped_reason or "finished",
                "tool_calls": self._tool_call_count,
                "turns": self._turns,
                "deliverables": list(self._deliverables.keys()),
                "token_usage": getattr(self.model, "token_usage", {}),
            },
        )
        try:
            session.final_message = summary
        except Exception:  # noqa: BLE001
            pass
        await self._log(
            f"Finished: turns={self._turns}, tool_calls={self._tool_call_count},"
            f" deliverables={len(self._deliverables)}, reason={stopped_reason or 'final_answer'}"
        )
        return summary

    @staticmethod
    def _parse_tool_args(raw_args: Any) -> tuple[dict[str, Any], Optional[str]]:
        if isinstance(raw_args, dict):
            return raw_args, None
        if raw_args is None or raw_args == "":
            return {}, None
        if not isinstance(raw_args, str):
            return {}, f"Tool arguments must be a JSON object, got {type(raw_args).__name__}"
        try:
            parsed = json.loads(raw_args)
        except json.JSONDecodeError as exc:
            return {}, f"Invalid JSON in tool arguments: {exc}"
        if not isinstance(parsed, dict):
            return {}, "Tool arguments must decode to a JSON object"
        return parsed, None

    async def _execute_tool_call(
        self,
        func_name: str,
        func_args: dict[str, Any],
        call_id: str,
    ) -> ToolResult:
        """Execute a single tool call (sync or async handler) and return result."""
        handler = self.registry.get_handler(func_name)
        if handler is None:
            return ToolResult(
                call_id=call_id,
                success=False,
                result=None,
                error=f"Unknown tool: {func_name}",
            )

        brief = self._brief_args(func_args)
        await self._log(f"Tool call: {func_name}({brief})")
        try:
            result = handler(func_args)
            if asyncio.iscoroutine(result) or hasattr(result, "__await__"):
                result = await result
            return ToolResult(call_id=call_id, success=True, result=result)
        except taskbridge.Cancelled:
            raise
        except asyncio.CancelledError:
            raise
        except Exception as exc:  # noqa: BLE001
            logger.exception("Tool %s failed: %s", func_name, exc)
            await self._log(f"Tool {func_name} failed: {type(exc).__name__}: {exc}"[:2000])
            return ToolResult(
                call_id=call_id,
                success=False,
                result=None,
                error=f"{type(exc).__name__}: {exc}",
            )

    @staticmethod
    def _brief_args(args: dict[str, Any]) -> str:
        parts = []
        for key, value in list(args.items())[:8]:
            if key in ("content", "content_b64") and isinstance(value, str):
                parts.append(f"{key}=<{len(value)} chars>")
            elif isinstance(value, str):
                shown = value if len(value) <= 120 else value[:117] + "..."
                parts.append(f"{key}={shown!r}")
            else:
                rendered = json.dumps(value, ensure_ascii=False, default=str)
                parts.append(
                    f"{key}={rendered if len(rendered) <= 120 else rendered[:117] + '...'}"
                )
        return ", ".join(parts)[:800]

    def _cleanup_temp(self):
        if self._tempdir:
            shutil.rmtree(self._tempdir, ignore_errors=True)
            self._tempdir = None
        self._file_cache = {}

    def _build_system_prompt(self, workdir: str) -> str:
        """Builds the system prompt describing tools and constraints."""
        tool_lines = []
        for t in self.registry.get_schemas():
            first_desc = (t.description or "").splitlines()[0][:240]
            tool_lines.append(f"- {t.name}: {first_desc}")

        return f"""You are an autonomous Engineering Agent working inside a task container.

Task workdir: {workdir}
All shell commands and file paths operate inside the task container through your tools.
Relative paths are resolved against the task workdir.

Available tools:
{chr(10).join(tool_lines)}

How to work:
1. Read the task instruction carefully. Infer what inputs exist, what must be produced, and the exact required deliverable names, paths, and formats.
2. Explore the task container first (exec `ls -la`, find, and the specialized readers or MCP tools). Do not invent input data.
3. Use the specialized tools to read Excel, PDF, Word, email, and CAD/IFC files, and the MCP tools for project applications when present.
4. Use calculator for arithmetic/unit conversions and cost_estimation for estimate quantity/rate analysis when relevant.
5. Produce deliverables at the exact paths requested by the instruction using produce_deliverable (markdown/json/text), write_file, word_generator (for .docx), or exec. Create parent directories as needed; write_file creates them automatically.
6. Independently verify calculations, units, and that every deliverable exists and is non-empty before finishing.
7. Do not fabricate data, signatures, or engineering approvals. Clearly state assumptions in the deliverables when needed.
8. Budget your turns to finish before the time limit.

Respond with tool calls when you need to act. When all work is complete, reply with a final text message (no tool calls) summarizing what you produced and the exact paths of the deliverables."""

    async def _verify_outputs(self, outputs: dict[str, Any]) -> ReviewResult:
        """Independent verification of written deliverables and arithmetic."""
        issues: list[ReviewIssue] = []

        # 1. Check every tracked file exists and is non-empty in the container.
        candidates: list[str] = []
        for path in list(self._deliverables.keys()) + list(self._written_files.keys()):
            if path not in candidates:
                candidates.append(path)
        for path in candidates[-20:]:
            try:
                res = await self.session.read_result(path)
            except taskbridge.Cancelled:
                raise
            except asyncio.CancelledError:
                raise
            except Exception as exc:  # noqa: BLE001
                issues.append(
                    ReviewIssue(
                        severity="error",
                        message=f"Deliverable could not be verified: {path}: {exc}",
                        field=path,
                        suggested_fix="Rewrite the file with produce_deliverable or write_file",
                    )
                )
                continue
            if not res.get("ok"):
                issues.append(
                    ReviewIssue(
                        severity="error",
                        message=(
                            f"Deliverable missing or unreadable: {path}:"
                            f" {res.get('error')}"
                        ),
                        field=path,
                        suggested_fix="Write the file at the exact required path",
                    )
                )
            elif int(res.get("size") or 0) <= 0:
                issues.append(
                    ReviewIssue(
                        severity="error",
                        message=f"Deliverable is empty: {path}",
                        field=path,
                        suggested_fix="Write the complete content to the file",
                    )
                )

        # 2. Verify arithmetic in cost estimation outputs.
        quantities = None
        if isinstance(outputs.get("cost_estimation"), dict):
            ce = outputs["cost_estimation"]
            if isinstance(ce.get("quantities"), dict):
                quantities = ce["quantities"]
        if quantities is None and isinstance(outputs.get("quantities"), dict):
            quantities = outputs["quantities"]
        if isinstance(quantities, dict):
            for item, data in quantities.items():
                if not isinstance(data, dict):
                    continue
                qty = data.get("quantity")
                rate = data.get("unit_rate")
                actual = data.get("total")
                if qty is None or rate is None or actual is None:
                    continue
                try:
                    expected = float(qty) * float(rate)
                    if abs(float(actual) - expected) > 0.01:
                        issues.append(
                            ReviewIssue(
                                severity="error",
                                message=(
                                    f"Amount mismatch for {item}: expected"
                                    f" {expected:.2f}, got {actual}"
                                ),
                                field=f"{item}.total",
                                suggested_fix=f"Recompute total = {qty} × {rate}",
                            )
                        )
                except (TypeError, ValueError):
                    pass

        passed = not any(i.severity == "error" for i in issues)
        return ReviewResult(passed=passed, issues=issues, score=1.0 if passed else 0.0)

    def _build_summary(
        self, final_text: str, stopped_reason: str, errors: list[str]
    ) -> str:
        parts: list[str] = []
        if stopped_reason == "cancelled":
            parts.append(
                "Task stopped early: cancelled by the evaluator. Partial work"
                " already written to the task container is listed below."
            )
        elif stopped_reason == "timeout":
            parts.append(
                "Task stopped early: time limit reached. Work already written to"
                " the task container is listed below."
            )
        elif stopped_reason in ("max_tool_calls", "max_turns"):
            parts.append(
                "Task stopped early: agent step limit reached. Work already"
                " written to the task container is listed below."
            )
        if final_text:
            parts.append(final_text)
        if self._deliverables:
            lines = ["Deliverables written:"]
            for path, info in self._deliverables.items():
                size = info.get("size")
                lines.append(f"- {path} ({size} bytes)" if size is not None else f"- {path}")
            parts.append("\n".join(lines))
        if self._written_files:
            extra = [p for p in self._written_files if p not in self._deliverables]
            if extra:
                lines = ["Other files written:"]
                for path in extra:
                    size = self._written_files[path].get("size")
                    lines.append(
                        f"- {path} ({size} bytes)" if size is not None else f"- {path}"
                    )
                parts.append("\n".join(lines))
        if errors:
            parts.append("Agent errors:\n" + "\n".join(f"- {e}" for e in errors))
        if not parts:
            parts.append(
                "No deliverables were written to the task container before the"
                " task ended."
            )
        return "\n\n".join(parts)
