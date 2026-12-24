# mhlabs_agents

**A production-minded multi-agent layer on top of LangChain and LangGraph.**
Declare agents and workflows in a few lines, switch LLM provider with one setting, and get secrets handling,
persistence, routing, streaming, retries, observability and clean startup/shutdown already wired together.

```bash
pip install mhlabs_agents
```

```python
import asyncio
from mhlabs_agents import AgentSpec, Settings, create_runtime

helper = AgentSpec(name="helper", description="Answers questions", system_prompt="Be concise.")

async def main():
    async with await create_runtime(Settings(), agents=[helper], include_examples=False) as rt:
        out = await rt.run_agent("helper", "What is 2+2?")
        print(out.result)          # AgentTextResult(answer='4')

asyncio.run(main())
```

The foundation is in place — runtime, persistence, secrets, routing, tracing and lifecycle are done. From here you keep
adding what is specific to you: **your agents, your tools, your workflows.**

> **Status:** early release (`0.0.x`, alpha). The public API (`mhlabs_agents.__all__`) is small on purpose and follows
> SemVer; while the version is `0.x`, a minor release may contain breaking changes (called out in the changelog).

---

## Why mhlabs_agents?

Building an agent *service* means more than calling a model: you also need to decide where API keys live, where agent
settings are stored, how a request reaches the right workflow, what happens when a provider returns an error, and how
connections are closed on shutdown. **mhlabs_agents gives you those decisions as a ready-to-run foundation**, built on
the LangChain / LangGraph ecosystem, so you can concentrate on what is unique to your application: your prompts, your
tools and your workflows.

### Benefits

**Build faster**
- **Declare, don't wire.** An agent is an `AgentSpec`, a pipeline is a `WorkflowSpec`. No subclassing, no graph code, no
  edits to the framework — and every step of a workflow automatically receives the previous step's result.
- **Typed results out of the box.** Give an agent a Pydantic `result_model` (or use the default text result) and get a
  validated object back, with provider-specific structured-output differences handled for you.
- **Switch models with one setting.** Groq (default), Anthropic, OpenAI, Azure OpenAI, AWS Bedrock, GCP Vertex AI, Ollama
  or a LiteLLM router — set it globally, in code, or per agent. Credentials are checked up front and reported by name.
- **Learn by running.** A local stack (`docker compose up -d`), a seeding script and six runnable examples get you to a
  first working agent quickly.

**Run reliably**
- **Clear failures at startup, not mid-request.** A missing secret, an unreachable MongoDB or an unpulled Ollama model is
  reported immediately with the fix — all missing required secrets in a single message.
- **Resilient model and tool calls.** Retries are built in, and when retries are exhausted you see the *original* error
  (for example an invalid API key), not a misleading downstream symptom.
- **Clean lifecycle.** One runtime owns every connection and closes them in the right order — including when startup
  fails half-way.
- **Conversations that persist.** LangGraph checkpointing in MongoDB, Redis or memory.

**Operate safely**
- **Secrets stay in a vault.** Azure Key Vault, AWS Secrets Manager, GCP Secret Manager or HashiCorp Vault; keys are never
  read from `.env` or committed to code. What is required versus optional follows from your settings.
- **Guard-rails in every agent.** Built-in email redaction, a human-in-the-loop hook for the tools you choose, task
  tracking, and a standard retry/middleware stack.
- **Changes you can account for.** Database-driven skills are versioned, run in a restricted sandbox and write to an
  audit log.
- **Observability without lock-in.** Tracing to Langfuse, OpenTelemetry/Prometheus, Application Insights, CloudWatch or
  Cloud Monitoring; a backend that is not configured or not reachable is skipped, never fatal.

**Stay flexible**
- **Configuration in the database.** Prompts, models and limits live in MongoDB per agent, so they can be changed
  without touching code.
- **Route requests for you.** A built-in supervisor picks the right workflow (or you force one) — `rt.ask("…")`.
- **Extend when you need to.** Bring your own `BaseAgent` / `BaseWorkflow`, plug in MCP tool servers, add skills at
  runtime, and choose your own storage, secrets and observability backends.

### What you write, and what the package handles

| You provide | mhlabs_agents handles |
|---|---|
| A name, a prompt, optional tools and a result model | Building the agent, its middleware stack, retries and structured output for the chosen provider |
| The list of agents in a workflow | Wiring the steps, passing results between them, recording step status and errors |
| A provider and model name (or nothing — Groq is the default) | Model construction, credential checks and provider-specific details |
| Secrets in your vault | Loading them once at startup, validating what is required, exposing them to the right components |
| `async with create_runtime(...)` | Connecting MongoDB, seeding configuration, tracing, checkpointing and a safe shutdown |

### Who it is for

Teams building agent *services* — several agents, workflows and a supervisor — who want vault-based secrets,
database-backed configuration and easy provider switching from day one, and a consistent, tested starting point
instead of re-assembling the same plumbing in every project.

### Good to know

- **It needs infrastructure:** MongoDB and a secrets vault are required (both have a one-command local setup).
- **It is opinionated:** one middleware stack, one persistence model, one way to load secrets. Customisation points
  exist (`agent_class`, `workflow_class`, settings), and the defaults are chosen to be sensible for services.
- **Install size:** all provider SDKs are installed together in this release (optional extras are a planned improvement).
- **Early release:** `0.0.x` is alpha — expect API refinements before `1.0`; the public API (`mhlabs_agents.__all__`)
  is small on purpose and follows SemVer.
- **Stored configuration wins:** an existing agent config in MongoDB is not overwritten unless you set
  `update_existing=True`; prompt and model edits apply the next time the agent is built (for example on restart).
- **Results depend on the model:** tool-calling and structured-output quality vary with the model you choose.

### The foundation is ready — keep building on it

The platform work is done and verified; your project grows by **adding small, self-contained pieces**. Nothing you add
requires touching the framework.

| Step | You add | How |
|---|---|---|
| 1. A first agent | one focused capability | an `AgentSpec` (example `02`) |
| 2. More agents | one agent per job — research, writing, review, translation, … | more `AgentSpec`s; keep each prompt narrow |
| 3. Tools | what agents can *do* | `@tool` functions, MCP tool servers, or database-driven skills |
| 4. Workflows | multi-step processes | a `WorkflowSpec` chain, or your own `BaseWorkflow` for branching / parallel steps (example `03`) |
| 5. Routing | one entry point for users | `rt.ask("…")` — the supervisor selects the right workflow, or you force one |
| 6. Tuning | better prompts, other models | edit the agent's stored config in MongoDB, or set `update_existing=True` and change the spec |
| 7. Hardening | production readiness | choose the vault, tracing backend and checkpointer; require human approval for sensitive tools |

```python
AGENTS    = [researcher, writer, reviewer, translator]        # keep adding agents here …
WORKFLOWS = [brief_pipeline, review_pipeline]                  # … and workflows here

async with await create_runtime(Settings(), agents=AGENTS, workflows=WORKFLOWS, include_examples=False) as rt:
    answer = await rt.ask("Write and review a brief about vector databases")
```

**Tips for growing it well**
- One agent, one job — small, specific prompts are easier to test and to route to.
- Give every agent and workflow a clear `description`: the supervisor uses workflow descriptions to decide where a request goes.
- Pass data between steps with a Pydantic `result_model`; the next agent receives it as structured context.
- Names are lowercase letters, digits and underscores (they become tool names).
- Verify as you go: run the matching example, `python main.py --demo all`, and `python main.py --demo llm-live` when a live model misbehaves.

---

## What you need to run it

| Need | Why | Easiest way to get it |
|---|---|---|
| **MongoDB** | agent configs, skills, workflows, audit log, checkpoints | `docker compose up -d` (this repo) or any MongoDB / Atlas / Cosmos (Mongo API) |
| **A secrets vault** | API keys and the MongoDB URI are *never* read from `.env` | Azure Key Vault (default), AWS Secrets Manager, GCP Secret Manager or HashiCorp Vault — or the free local emulator [floci-az](https://floci.io/az/) (`docker compose up -d`) |
| **An LLM API key** | the model | a [Groq key](https://console.groq.com/keys) for the default; others listed below |

Python 3.11+.

## Try it locally in five minutes (clone the repo)

The repository ships a ready-made local stack (MongoDB + a local Azure Key Vault/Blob emulator) and examples.

```bash
git clone <your-repo-url> && cd mhlabs_agents
python -m venv .venv && source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt                          # pinned, tested versions + this package (editable)
cp .env.example .env                                     # Windows: copy .env.example .env
docker compose up -d                                     # MongoDB (27017) + floci-az (4577)
GROQ_API_KEY=<your key> python scripts/seed_local_secrets.py
python examples/01_quickstart.py
```

Windows `cmd`: `set GROQ_API_KEY=<your key>` on its own line, then `python scripts\seed_local_secrets.py`
(PowerShell: `$env:GROQ_API_KEY="<your key>"`). Or omit it and you will be prompted (hidden input).
The key is stored **only in the vault**, never in a file.

Verify everything: `python main.py --demo all` and `python example_usage.py`.

## Use it in your own project (pip install)

1. `pip install mhlabs_agents`
2. Put the connection settings for *your* backends in `.env` (see `.env.example` in the repository for every
   option). Minimum for Azure Key Vault:
   ```dotenv
   SECRETS_PROVIDER=azure_keyvault
   AZURE_KEY_VAULT_URL=https://<your-vault>.vault.azure.net/
   ```
   (authentication: `az login` locally, managed identity when deployed — `DefaultAzureCredential`).
3. Store these secrets in the vault (names are the same in every vault):
   `MONGODB-URI` (always), `GROQ-API-KEY` (for the default provider), and — only if you use dynamic skills with
   Azure Blob — `AZURE-BLOB-CONNECTION-STRING`. Other providers need their own key
   (`ANTHROPIC-API-KEY`, `OPENAI-API-KEY`, `AZURE-OPENAI-API-KEY`, …); optional ones such as
   `LANGFUSE-PUBLIC-KEY` / `LANGFUSE-SECRET-KEY` are used when present and skipped when not.
4. Use the API below.

## Using the package

### Your own agent — no subclassing
```python
from langchain_core.tools import tool
from pydantic import BaseModel
from mhlabs_agents import AgentSpec

@tool
def get_population(city: str) -> str:
    """Look up a city's population."""
    ...

class CityFacts(BaseModel):
    city: str
    population: str

city_agent = AgentSpec(
    name="city_facts",
    description="Answers questions about cities.",
    system_prompt="Use get_population, then return the CityFacts result.",
    result_model=CityFacts,      # optional; default is AgentTextResult(answer: str)
    tools=[get_population],      # optional plain LangChain tools
)
```

### Your own workflow
```python
from mhlabs_agents import WorkflowSpec

pipeline = WorkflowSpec(name="brief", description="Research then write.", agents=["researcher", "writer"])

async with await create_runtime(Settings(), agents=[researcher, writer], workflows=[pipeline],
                                include_examples=False) as rt:
    result = await rt.run_workflow("brief", "Vector databases")   # run it directly
    routed = await rt.ask("Write a brief about vector databases")  # or let the supervisor pick it
```
Each step receives the previous agent's result as context. Need a graph with branches? Pass your own
`BaseWorkflow` subclass as `WorkflowSpec(workflow_class=...)`; need custom agent logic? Pass a `BaseAgent`
subclass as `AgentSpec(agent_class=...)`.

### Choose the LLM provider and model
Three levels, most specific wins:

```dotenv
# 1) .env / environment
DEFAULT_LLM_PROVIDER=groq              # groq | anthropic | openai | azure_openai | aws_bedrock | gcp_vertex_ai | ollama_self_hosted
DEFAULT_LLM_MODEL=openai/gpt-oss-120b
```
```python
settings = Settings(DEFAULT_LLM_PROVIDER="anthropic", DEFAULT_LLM_MODEL="claude-sonnet-5")   # 2) in code
AgentSpec(..., llm=LLMConfig(provider="groq", model="openai/gpt-oss-20b"))                   # 3) per agent
```
The provider's key is the matching vault secret (`GROQ-API-KEY`, `ANTHROPIC-API-KEY`, …).

### Good to know
- Agent/workflow configuration is stored in MongoDB and **insert-only**: an existing stored config wins, so you can
  edit prompts and models in the database without touching code (the change applies the next time the agent is built,
  e.g. on restart). Set `update_existing=True` on a spec when you want your code to overwrite the stored config at
  every start.
- `include_examples=True` (the default) also builds the built-in example agents/workflow; use `False` for your own.
- `create_runtime(...)` returns a runtime that owns every connection: use `async with` (or call `await rt.aclose()`).
- `LLM_ROUTING=litellm_auto_router` reads `litellm_config.yaml` from the working directory (a sample is in the repo).

## Examples

Runnable scripts in [`examples/`](examples/) (repository only, not part of the PyPI package):

| Example | Shows |
|---|---|
| `01_quickstart.py` | built-in agents, workflow and supervisor via `run_agent` / `run_workflow` / `ask` |
| `02_custom_agent.py` | `AgentSpec` with a tool and a structured result |
| `03_custom_workflow.py` | two custom agents chained by `WorkflowSpec`; direct and supervisor-routed |
| `04_llm_provider_selection.py` | the three ways to choose provider and model |
| `05_streaming.py` | `astream()` events |
| `06_skills_and_prompts.py` | editing stored prompts and database-driven skills |

[`examples/README.md`](examples/README.md) maps every capability to an example or a `main.py` scenario.

## Complete functionality

Everything below is available today. It is grouped by what you are trying to do.

### Core concepts
| Concept | What it is |
|---|---|
| **Agent** | One LLM-driven actor with its own prompt, tools, skills and limits, built on LangChain's `create_agent()` with a standard middleware stack |
| **Skill** | A tool an agent can use — written in code (static) or stored in MongoDB (dynamic, sandboxed) |
| **Workflow** | A LangGraph graph whose steps are agents; it is also exposed to the supervisor as a callable tool |
| **Supervisor** | A special agent whose tools are your workflows; it decides which to run, or runs the one you name |
| **Thread** | A checkpointed conversation identified by `thread_id` |
| **Trace** | One `trace_id` per invocation, fanned out to every configured tracing backend |
| **Activity** | A transport-neutral message/event envelope, ready for a REST, SSE, WebSocket or webhook layer you add on top |

mhlabs_agents is a **library — it ships no HTTP server**. Put your own API, worker or CLI around it.

### Ways to call it
| You want | Call |
|---|---|
| One agent | `rt.run_agent("name", "text")` or `agent.invoke(AgentInput(...))` |
| Incremental output | `agent.astream(AgentInput(...))` |
| A specific workflow | `rt.run_workflow("name", "text")` |
| Let the supervisor decide (LLM-driven routing) | `rt.ask("text")` |
| Force one workflow through the supervisor | `rt.ask("text", workflow="name")` |
| A fixed list of workflows, in sequence or in parallel | `supervisor.invoke(SupervisorInput(workflow_names=[...], workflow_mode="sequential" \| "parallel"))` |
| Everything wired at process start | `create_runtime(settings, agents=..., workflows=...)` (or `create_full_system`) |

Supervisor routing priority: an explicitly selected workflow wins, then an ordered list of workflows, then adaptive
(LLM-chosen) routing. The routing decision is logged and every result comes back in one uniform `SupervisorResult`.
Every invocation returns a status of `success`, `error`, `timeout` or `interrupted`.

### Agents
- **Standard middleware stack** on every agent: skill loading, email PII redaction, human-in-the-loop approval,
  model and tool retries, and task (to-do) tracking.
- **Canonical envelope:** `AgentInput` (messages, context, metadata, thread/trace ids) → `AgentOutput` (status, typed
  result, messages, error, skills used, token usage, duration, trace ids). Any Pydantic model can be a `result_model`.
- **Per-agent settings stored in MongoDB:** LLM provider/model/temperature/max tokens/streaming, graph recursion limit,
  invocation timeout, prompt fragments, skill on/off flags, MCP settings, `interrupt_before_tools` (tools that need a
  human to approve first), memory and observability options.
- **Audit trail:** every agent and workflow invocation is recorded in an audit log collection.

### Tools and skills
- **Tool sources:** MCP servers, plain LangChain tools (`@tool`), skills, and workflows-as-tools.
- **Static skills** are code (`ToolSkill` wraps any LangChain tool); **dynamic skills** live in MongoDB and run in a
  restricted sandbox (tool code is length-limited and validated before it is accepted).
- **Skill management API:** create, update, delete, enable/disable, with an automatic **version snapshot** on every change
  and an audit entry.
- **Progressive documentation:** a skill's full `SKILL.md` is read by the model on demand via a `load_skill` tool, from
  object storage, a URL or a local file (with retries on transient errors), so prompts stay small.
- **MCP:** point `MCP_SERVERS_CONFIG_PATH` at a JSON file of stdio / streamable-HTTP servers and set `MCP_ENABLED=true`.

### Workflows
- **Modes:** sequential, parallel, or supervisor-decides.
- **Step hand-off:** each step receives the previous agent's result as structured context.
- **Failure handling:** each step's status and error are recorded; downstream steps are skipped (not run) when an
  upstream step failed.
- **Your own graphs:** subclass `BaseWorkflow` for branches or fan-out and pass it as `WorkflowSpec(workflow_class=...)`.

### LLM providers
| Provider | `DEFAULT_LLM_PROVIDER` | Credential |
|---|---|---|
| **Groq (default)** — `openai/gpt-oss-120b`, `openai/gpt-oss-20b`, … | `groq` | `GROQ-API-KEY` |
| Anthropic | `anthropic` | `ANTHROPIC-API-KEY` |
| OpenAI | `openai` | `OPENAI-API-KEY` |
| Azure OpenAI | `azure_openai` | `AZURE-OPENAI-API-KEY` + endpoint/deployment |
| AWS Bedrock | `aws_bedrock` | AWS default credential chain |
| Google Vertex AI | `gcp_vertex_ai` | Application Default Credentials |
| Ollama / vLLM (self-hosted) | `ollama_self_hosted` | none |
| LiteLLM proxy (complexity-based auto-routing) | `LLM_ROUTING=litellm_auto_router` | `LITELLM-PROXY-BASE-URL` + key |

Provider and model can be set globally, in code, or **per agent**; credentials are validated at startup and reported by
secret name.

### Secrets
Azure Key Vault (default), AWS Secrets Manager, GCP Secret Manager, HashiCorp Vault — mandatory in every environment,
loaded concurrently once at startup, never read from `.env`. Required vs. optional secrets follow from your settings
(for example `MONGODB-URI` and the default provider's key are required; Langfuse keys are optional). Local development
uses the same code path against a free Azure emulator.

### Storage, memory and persistence
| Area | Options |
|---|---|
| Object storage (skill docs) | Azure Blob, AWS S3, Google Cloud Storage, MinIO |
| Checkpointing (thread memory) | MongoDB, Redis, in-memory |
| Database (always) | MongoDB collections: `agent_configs`, `skills`, `skill_versions`, `workflows`, `audit_logs`, `traces` (+ LangGraph checkpoints) |

### Prompts and configuration
Prompts are stored per agent in MongoDB as named fragments and assembled when the agent is built; the model, limits and
skill flags are stored the same way. Existing stored configuration is never overwritten unless you opt in with
`update_existing=True`. Switching a deployed agent to another provider or model is a database write, picked up the next
time the agent is built.

### Streaming
`agent.astream()` yields typed events: `token`, `tool_call_start`, `tool_call_end`, `skill_load`, `agent_step`,
`workflow_start`, `workflow_node_start`, `workflow_node_end`, `workflow_end`, `supervisor_decision`, `done`, `error`.

### Observability
- **LLM tracing:** Langfuse (levels per agent, e.g. `full` / `summary`).
- **Platform telemetry:** Azure Application Insights, AWS CloudWatch, GCP Cloud Monitoring, OpenTelemetry + Prometheus.
- **Traces in MongoDB:** optional persisted copy of every trace event.
- **Zero added latency:** tracing is fire-and-forget; a slow or unavailable backend never delays or fails a request.
- **Sensitive-data guard:** message content and context are stripped from emitted traces unless you opt in.

### Reliability
- **Fail fast at startup** with an actionable message: missing required secrets (all listed together), unreachable
  MongoDB (bounded by `MONGODB_CONNECT_TIMEOUT_MS`), missing provider credential, unreachable Ollama or an unpulled model.
- **Graceful degradation:** optional integrations (Langfuse, MCP servers, skill documents) fail in isolation instead of
  stopping the system.
- **Bounded execution:** per-agent recursion limits and invocation timeouts; model and tool retries.
- **Clean lifecycle:** one runtime owns every connection and closes them in reverse order, including after a failed start.

### Configuration
Every option is an environment variable (see `.env.example`), grouped as: environment and logging, secrets provider,
MongoDB (URI comes from the vault; timeouts and pool sizes here), default LLM provider/model and routing, tracing and
platform observability, object storage, checkpointer, MCP, dynamic skills, and the local Azure emulator.
`Settings(...)` accepts the same names as keyword arguments, so code can override the environment.

### Local development and verification
- `docker compose up -d` starts MongoDB and a local Azure Key Vault/Blob emulator; `scripts/seed_local_secrets.py` fills it.
- **Runnable examples** in `examples/` and a verification harness: `python main.py --demo <scenario>` where scenario is
  one of `secrets`, `seed`, `storage`, `checkpointer`, `mcp`, `tools`, `skills`, `skills-crud`, `observability`, `llm`,
  `llm-router`, `llm-live`, `activity`, `research-agent`, `writer-agent`, `workflow`, `supervisor`, `structured-output`,
  `streaming`, `middleware`, `lifecycle`, `failures` — or `all`.
- `python scripts/smoke_check.py` runs offline checks that need no services.

## Troubleshooting

| Symptom | Cause and fix |
|---|---|
| `groq.AuthenticationError: 401 ... Invalid API Key` / `expired_api_key` | The Groq key in your vault is wrong or expired. Create a new key at https://console.groq.com/keys (choose a long or no expiry), then store it again — local stack: `set GROQ_API_KEY=<new key>` (PowerShell `$env:GROQ_API_KEY="<new key>"`, Linux/macOS `export GROQ_API_KEY=<new key>`) and run `python scripts/seed_local_secrets.py`, which overwrites the old value. Real Azure vault: `az keyvault secret set --vault-name <vault> --name GROQ-API-KEY --value <new key>`. Then restart your process. Run `python main.py --demo llm-live` to confirm. |
| 429 / rate-limit errors | You hit your Groq plan's limits. Wait for the reset (`llm-live` prints your remaining quota), use `DEFAULT_LLM_MODEL=openai/gpt-oss-20b`, or upgrade the plan. |
| `Required secret(s) not found in <vault>: …` | Add the listed secret(s) to the vault; all missing required ones are listed together. |
| `MongoDB is unreachable …` | Start MongoDB (`docker compose up -d`) or correct the `MONGODB-URI` secret. |
| `No module named mhlabs_agents` | Install the package in the active virtualenv: `pip install mhlabs_agents` (or `pip install -e .` in a clone). |
| An agent runs for a long time, then times out | Run `python main.py --demo llm-live`: it shows your quota, a plain call, a tool call and a step-by-step agent trace. |

## Development

```bash
pip install -r requirements-dev.txt
python main.py --demo all          # the verification gate (no tests/ directory by design)
python example_usage.py
python scripts/smoke_check.py      # offline checks CI also runs
```

[`CONTRIBUTING.md`](CONTRIBUTING.md) — branching model, PR rules, versioning. [`docs/RELEASING.md`](docs/RELEASING.md) —
publishing to PyPI. [`CHANGELOG.md`](CHANGELOG.md).

## License

MIT — see [LICENSE](LICENSE).
