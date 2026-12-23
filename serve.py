"""
PLE Engineering Agent — serve.py

WebSocket server entry point implementing the official PLE serve protocol
(docs/protocol.md) via the official `taskbridge` helper (copied from
sample_submissions/taskbridge.py, Apache-2.0).

Inbound frames handled by taskbridge:
  {"type": "task", "protocol": 1, "session": ..., "instruction": ...,
   "workdir": ..., "limits": {...}, "mcp_servers": [...]}
  {"type": "cancel", "reason": "timeout"}
  {"type": "result", "id": ...}  (replies to our requests)

Outbound frames sent by taskbridge / the agent:
  requests: exec, read_file, write_file, http
  one-way : log, usage, done, error

The server listens on 0.0.0.0:$PORT. Each evaluator connection gets its own
isolated PLEEngineeringAgent instance and its own task session.
"""

from __future__ import annotations

import logging
import os
import sys

# Ensure project root is on sys.path
_PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

import taskbridge
from ple_agent import AgentConfig, PLEEngineeringAgent

logging.basicConfig(
    level=os.environ.get("LOG_LEVEL", "INFO").upper(),
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("ple-agent-server")


def _agent_config() -> AgentConfig:
    """Reads optional non-secret tuning from the environment."""
    try:
        max_tool_calls = int(os.environ.get("PLE_MAX_TOOL_CALLS", "80"))
    except ValueError:
        max_tool_calls = 80
    try:
        max_turns = int(os.environ.get("PLE_MAX_TURNS", "80"))
    except ValueError:
        max_turns = 80
    return AgentConfig(
        max_correction_passes=2,
        max_tool_calls=max(1, max_tool_calls),
        max_turns=max(1, max_turns),
    )


async def handle_session(session: taskbridge.Session) -> str:
    """Runs one PLE task session and returns the final summary message."""
    logger.info(
        "Task received: session=%s workdir=%s timeout=%s mcp_servers=%d",
        session.task.get("session"),
        session.workdir,
        session.limits.get("agent_timeout_sec"),
        len(session.mcp_servers),
    )
    agent = PLEEngineeringAgent(config=_agent_config())
    return await agent.run(session)


def main() -> None:
    port = int(os.environ.get("PORT", "8765"))
    logger.info("Starting PLE Engineering Agent server on 0.0.0.0:%d", port)
    taskbridge.run(handle_session, port)


if __name__ == "__main__":
    main()
