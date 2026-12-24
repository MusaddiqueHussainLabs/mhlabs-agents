# mhlabs_agents — Architecture & Design

## 1. What this is

`mhlabs_agents` is a Python library (published to PyPI) for building multi-agent systems: LangGraph-orchestrated agents, MCP-sourced tools, a database-driven "skill" plugin system, MongoDB persistence, pluggable secrets / object storage / observability backends, and runtime-selectable LLM providers (Groq by default; Anthropic, OpenAI, Azure OpenAI, AWS Bedrock, GCP Vertex AI, Ollama and a LiteLLM router are also built in).

It is a pure Python package with **no HTTP server**: it is consumed as a library by services that call `agent.invoke()` / `agent.astream()`. A small example domain (`example_research` → `example_writer`, orchestrated by a `SupervisorAgent`) demonstrates every pattern end to end.

## 2. Layers

- `shared/constants.py`, `shared/config/` — all strings/constants and `Settings`; secrets resolved once at startup.
- `shared/models/` — Beanie documents and Pydantic I/O schemas.
- `shared/db/`, `shared/secrets/`, `shared/storage/`, `shared/llm/`, `shared/observability/`, `shared/mcp/`, `shared/skills/`, `shared/tools/` — one abstraction per file, constructor-injected, backend chosen by settings.
- `shared/agents/`, `shared/workflows/` — `BaseAgent`, `BaseWorkflow`, `SupervisorAgent` (adaptive or forced routing).
- `factory.py` — `create_runtime()` wires everything and owns every resource it opens; `create_full_system()` is the tuple-returning wrapper.
- `main.py` — the verification gate: `python main.py --demo all`. There is intentionally no `tests/` directory.

## 3. Key decisions

- **Library only.** HTTP exposure belongs in a separate service that imports this package.
- **Documented behaviour.** Behaviour changes are described in the README/docs in the same pull request as the code.
- **Everything is real code.** Each provider/backend axis is shipped working and selected at runtime from `.env`; nothing is generated or scaffolded.
- **No secrets in `.env`.** Secrets come from the configured vault (Azure Key Vault by default; floci-az emulator locally).
- **Graceful degradation.** Optional integrations (Langfuse, MCP, dynamic-skill blobs) never prevent startup.

## 4. Distribution

Published to PyPI as `mhlabs_agents` (import `mhlabs_agents`) from a tag-triggered pipeline.
