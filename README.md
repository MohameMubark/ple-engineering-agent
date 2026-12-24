# PLE Engineering Agent

General-purpose autonomous engineering agent for the **Physical-Engineering's Last Exam (PLE)** competition.

## Architecture

The LLM acts as an **Engineering Manager** — it plans, reads task instructions, decides which files to read, and which tools to call. Python tools act as **specialist engineers** — they extract data, compute quantities, verify results, and generate deliverables.

```
ple-engineering-agent/
├── serve.py              # WebSocket server via official taskbridge
├── taskbridge.py         # Official PLE serve-protocol helper (Apache-2.0, copied verbatim)
├── ple_agent.py          # Session-based agent loop, 12 built-in tools, MCP discovery
├── submission.yaml       # Official submission manifest
├── run_dev.py            # Official evaluation launcher / preflight
├── requirements.txt      # Runtime Python dependencies
├── local.env.example     # Environment variables template (never commit secrets)
├── .gitignore
├── README.md
│
├── core/                 # Shared types, planner/executor/reviewer/memory helpers
├── tools/                # excel_reader, pdf_reader, word_reader, word_generator,
│                         # email_reader, cad_reader, calculator
├── specialists/
│   └── cost_estimation/  # Generalized cost tools (no hardcoded project data)
├── validators/
├── tests/                # LocalSession + synthetic tests
├── reports/              # Audit, compliance, protocol, test, kit-check, blocker reports
├── knowledge/
└── artifacts/
```

## Key Design Principles

1. **No hardcoded project data** — no project names, elevations, quantities, or answers in the code.
2. **No task-specific routing** — the same harness supports all tasks; task info comes only from the initial WebSocket `task` message.
3. **Official protocol via `taskbridge`** — inbound `task`/`cancel`; outbound requests `exec`/`read_file`/`write_file`/`http` with `id` correlation; one-way `log`/`usage`/`done`/`error`.
4. **No local `open()` on task paths** — all Task Container I/O goes through the protocol/session (`session.exec`, `session.read_result`, `session.write_file`). Readers materialize files into a local temp cache; `produce_deliverable` and `word_generator` upload via `session.write_file`.
5. **Model-driven Agent Loop** — the model chooses tools; no heuristic fallback without credentials (a clear final message is returned instead).
6. **Dynamic MCP tools** — tools discovered from `task.mcp_servers` are registered as `{server}__{tool}` (sanitized to ≤64 chars) and callable by the model.
7. **Independent verification** — deliverables are read back via the protocol and checked for existence, non-empty content, and `qty * rate == total` arithmetic.

## Quick Start

```bash
cd ple-engineering-agent

# These variables are injected by the official PLE harness at runtime:
#   MODEL_API, MODEL_NAME, MODEL_BASE_URL, MODEL_API_KEY

# Local synthetic tests (no Docker, no real model)
PYTHONPATH=".:/path/to/testdeps" python tests/test_agent_loop.py
PYTHONPATH=".:/path/to/testdeps" python tests/test_e2e_synthetic.py
PYTHONPATH="." python tests/test_cost_estimation.py

# Run environment preflight check
python run_dev.py preflight

# Official kit check (Linux + Docker + real model credentials required)
cd /path/to/ple-kit
uv run python -m kit check ../ple-engineering-agent --env-file local.env --cancel-test

# Run a single dev task
uv run python eval/run.py ../ple-engineering-agent \
  --env-file local.env \
  --tasks <task-id> \
  --trials 1
```

## Development Status

> Independent evidence-based tracking: [`ENGINEERING_AGENT_DEVELOPMENT_STATUS.md`](ENGINEERING_AGENT_DEVELOPMENT_STATUS.md) — separates Infrastructure Tests, Real Model Tests, Engineering Task Tests, and Official Grading Results. A phase is considered successful only with actual run evidence.

| Phase | Status |
|-------|--------|
| V0.1 — Basic agent | ✅ Complete |
| V0.2 — Document tools + cost estimation | ✅ Complete |
| V0.3 — Official protocol (`taskbridge`), MCP discovery, verification, local protocol probe | ✅ Complete (plumbing only) |
| V0.4 — Additional engineering specialists | ⏸️ On hold until official compatibility succeeds |
| V1.0 — Final optimized version | 📋 Planned |

**No official score yet.** Latest **official `kit check` (Server Run S1)** on the standalone Ubuntu Server `mubark` (Ubuntu 26.04.1 LTS, kernel `7.0.0-30-generic`, 4 cores, 9.0 GiB RAM, native Docker 29.1.3, `uv 0.14.0`): unmodified clean kit `/home/mubark/ple` at commit `40357c9`, entry `/home/mubark/ple-engineering-agent` at commit `84a809d` (50 files), out-of-repo mock model proxy (plumbing only): `submission.yaml`, `files`, `build` (143 MiB, 93 s, image `plebench-serve:34d78ea2e08d5389`), `model`, `listen`, `smoke`, `mcp`, `cancel` all PASS; `artifacts` WARN (no dev-set artifacts) and `ready=false` (`KIT_EXIT=0`). Previous clean Linux WSL2 Run L1 (commit `efd9ff4`) and historical Windows-hosted Run 8 (commit `8e2731a`, Windows-patched kit) passed the same runnable stages. None is a real-model validation or an official score — real model credentials and `HF_TOKEN` are still missing. See `reports/KIT_CHECK_RESULTS.md` and `reports/BLOCKERS.md`.

## Competition Compliance

- ✅ No hardcoded task answers
- ✅ No precomputed answers per task ID
- ✅ No access to graders or hidden tests
- ✅ Uses officially supported model: `google-cloud/gemini-4-argon`
- ✅ Follows official `submission.yaml` schema (`env` as mapping)
- ✅ Official WebSocket protocol v1 via `taskbridge`
- ✅ No credentials committed to repository

See `reports/COMPLIANCE_MATRIX.md` for full compliance details.

## License

`taskbridge.py` is copied from the official PLE `sample_submissions/taskbridge.py` under the Apache License 2.0. See LICENSE and file headers.
