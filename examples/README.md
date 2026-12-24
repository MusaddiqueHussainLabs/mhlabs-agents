# Examples

Run from the repository root, with the local stack running (see the main README) and a `.env` copied from `.env.example`:

```bash
python examples/01_quickstart.py
```

| File | Demonstrates |
|---|---|
| `01_quickstart.py` | `create_runtime()`, `run_agent`, `run_workflow`, `ask` with the built-in example agents |
| `02_custom_agent.py` | `AgentSpec`: tool + structured result model, `include_examples=False`, `update_existing` |
| `03_custom_workflow.py` | `WorkflowSpec`: sequential custom workflow, direct run and supervisor routing |
| `04_llm_provider_selection.py` | choosing provider/model via `.env`, `Settings(...)` and per-agent `LLMConfig` |
| `05_streaming.py` | `agent.astream()` events |
| `06_skills_and_prompts.py` | editing prompts in the database at runtime; DB-driven skills with versioning |

## Every capability → where to see it

| Capability | Example | `python main.py --demo …` |
|---|---|---|
| Secrets providers, required/optional secrets | — | `secrets`, `failures` |
| Object storage | — | `storage` |
| Checkpointing | — | `checkpointer` |
| LLM providers / routing | `04` | `llm`, `llm-router`, `llm-live` (live-API diagnostic) |
| Custom agents and tools | `02` | `research-agent`, `writer-agent`, `tools` |
| Custom workflows | `03` | `workflow` |
| Supervisor routing (adaptive / forced) | `01`, `03` | `supervisor` |
| Structured output | `02`, `03` | `structured-output` |
| Streaming | `05` | `streaming` |
| Prompts and skills (DB-driven) | `06` | `skills`, `skills-crud` |
| Middleware stack | — | `middleware` |
| MCP servers | — | `mcp` (set `MCP_ENABLED=true`, `MCP_SERVERS_CONFIG_PATH=servers.json`) |
| Observability | — | `observability`, `activity` |
| Startup failures and clean shutdown | — | `failures`, `lifecycle` |

MCP servers are configured with a JSON file, `{"<name>": {"transport": "stdio", "command": "...", "args": [...]}}`
(or `{"transport": "streamable_http", "url": "..."}`), referenced by `MCP_SERVERS_CONFIG_PATH`.
