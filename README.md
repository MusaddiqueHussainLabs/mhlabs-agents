# mhlabs_agents

A domain-agnostic, production-oriented multi-agent framework boilerplate built on
**LangChain / LangGraph**, **MongoDB (Beanie ODM)**, and **MCP**, with every LLM
provider, secrets provider, object storage provider, checkpointer, and observability
backend shipped as real, working, runtime-selectable code — no scaffolding engine,
no templating, no generation step. Clone it, configure `.env`, and build on top of it
directly.

This repo is a generalized boilerplate derived from a real, production `healthcare_agents`
codebase, with the healthcare-specific domain replaced by a small example domain
(`example_research` → `example_writer`, orchestrated by a `SupervisorAgent`) that
demonstrates every pattern end-to-end.

## What's in the box

- **Agents** built via `langchain.agents.create_agent()`, each with a standard,
  fixed-order middleware stack (skills, PII redaction, human-in-the-loop, model/tool
  retry, task tracking) and a canonical `AgentInput` / `AgentOutput` /
  `AgentStreamChunk` envelope with optional structured I/O hooks.
- **Workflows** as hand-built LangGraph `StateGraph`s composing agents as nodes,
  exposed back to a `SupervisorAgent` as ordinary LangChain tools
  (`run_workflow_*`) via `WorkflowRegistry` — new workflows become routable with
  zero changes to the supervisor.
- **Six LLM providers**, always present, selected per-agent at runtime:
  Anthropic, OpenAI, Azure OpenAI, AWS Bedrock, GCP Vertex AI, Ollama — plus an
  optional LiteLLM Proxy auto-router.
- **Four secrets providers** (Azure Key Vault, AWS Secrets Manager, GCP Secret
  Manager, HashiCorp Vault) — a secrets provider is **mandatory in every
  environment**, including local dev; there is no bypass and no way to place a real
  secret value in `.env`.
- **Four object storage providers** (Azure Blob, AWS S3, GCP Cloud Storage, MinIO),
  three checkpointer backends (MongoDB, Redis, in-memory), and observability across
  Langfuse (LLM tracing) and Azure App Insights / AWS CloudWatch / GCP Cloud
  Monitoring / OpenTelemetry+Prometheus (platform tracing) — every backend picked by
  a plain `.env` value, dispatched through simple `if`/`elif`/`raise` factory
  functions.
- **MCP client support** and **DB-driven, versioned, sandboxed dynamic skills**
  (RestrictedPython), both real code, toggled at runtime.
- **MongoDB (Beanie)** as the system of record for agent configs, skills, workflows,
  audit logs, and traces, seeded at startup by `SeederService`.

See [`SPEC.md`](SPEC.md) for the complete, authoritative specification (31
sections) and [`CLAUDE.md`](CLAUDE.md) for the engineering rules this repo is built
and maintained under. Per-story design docs live under
[`docs/mhlabs-agents-user-stories/`](docs/mhlabs-agents-user-stories/).

## Project structure

```
mhlabs_agents/
├── src/mhlabs_agents/
│   ├── shared/            # constants, config, DB, secrets, storage, LLM, MCP,
│   │                       # skills, tools, prompts, workflows, observability
│   ├── agents/             example_research/, example_writer/, supervisor/
│   ├── workflows/          example_workflow/
│   ├── main.py              --demo scenario runner (the verification gate, §27)
│   └── factory.py           the single async wiring entry point (§23)
├── SPEC.md, CLAUDE.md
├── docs/                    per-story design docs, dependency refresh notes
├── example_usage.py         minimal runnable usage walkthrough
├── azure-pipelines.yml      build + publish pipeline (triggers on merge to main)
├── pyproject.toml, requirements.txt, requirements-dev.txt
└── .env.example
```

There is no `tests/` directory — that is a deliberate decision (`SPEC.md` §1, §3).
`main.py --demo all` is this repo's verification suite.

## Getting started

### Prerequisites

- Python 3.11+
- A running MongoDB instance (hard dependency, §6) — Cosmos DB (Mongo API) works too
- One of the four secrets providers configured and reachable (Azure CLI `az login`,
  `aws configure`, `gcloud auth application-default login`, or `vault login`,
  depending on which you pick)

### Install

```bash
git clone <this-repo-url>
cd mhlabs_agents
pip install -r requirements.txt
```

For local development/editable installs, use `requirements-dev.txt` instead (it
starts with `-r requirements.txt` and adds dev tooling only).

### Configure

Copy `.env.example` to `.env` and fill in the block for whichever
`SECRETS_PROVIDER` / `OBJECT_STORAGE_PROVIDER` / `CHECKPOINTER` /
`LLM_ROUTING` / `LLM_OBSERVABILITY` / `PLATFORM_OBSERVABILITY` you're actually
running — leave the other providers' blocks blank (or delete their source files
entirely per `SPEC.md` §4 if you don't need them).

**Never put a real secret value in `.env`.** Only the active secrets provider's own
connection config (e.g. `AZURE_KEY_VAULT_URL`) belongs there — every other secret
(API keys, connection strings) is resolved at process startup from the configured
vault via `resolve_secrets()`.

### Run

```bash
python main.py --demo all
```

This bootstraps the full system (`factory.create_full_system()`) and runs every
demo scenario end-to-end against your real configured backends — secrets, storage,
checkpointer, MCP, tools, skills, observability, LLM calls, agents, workflows, the
supervisor, structured output, streaming, and middleware. It must exit `0` before
any change is considered done.

Run a single scenario instead of the full suite with `--demo <name>`, e.g.
`python main.py --demo supervisor`. See `main.py`'s `DEMO_SCENARIOS` for the full
list.

For a shorter, narrative walkthrough of the main call paths (bootstrap once, call
one agent directly, call a workflow directly, call the supervisor with forced vs.
adaptive routing), see [`example_usage.py`](example_usage.py):

```bash
python example_usage.py
```

## Making this repo your own

This is not a scaffolding tool — there is no generation step. To adapt it:

1. Rename the package (`src/mhlabs_agents/` and its internal references)
   if you want a different name.
2. Delete whichever provider files you don't need under `shared/secrets/`,
   `shared/storage/`, `shared/observability/`, etc., and remove the matching lines
   from `requirements.txt`/`pyproject.toml` — **except** `SECRETS_PROVIDER`, which
   has no "delete it" option in any environment (`SPEC.md` §4, §8).
3. Delete the example domain (`agents/example_research/`, `agents/example_writer/`,
   `agents/supervisor/`, `workflows/example_workflow/`) if you don't want it, and
   remove their `SeederService` seed rows.
4. Build your own agents/workflows following the existing patterns (`SPEC.md` §5,
   §10, §13).

## Build and verify

There is no separate build step beyond a normal Python package build
(`python -m build`). Verification is:

```bash
python main.py --demo all
```

`requirements.txt` uses exact pins (`package==X.Y.Z`, fully reproducible) and
`pyproject.toml` mirrors those pins exactly (`SPEC.md` §22) — this repo is the
project, not a library resolved against with floor constraints by third parties.
"Always latest" is handled through a periodic, documented dependency-refresh pass
(see [`docs/DEPENDENCY_REFRESH.md`](docs/DEPENDENCY_REFRESH.md)), never by leaving
`requirements.txt` unpinned.

## Contributing

- All work goes to `develop` via PR — no direct merges to `main`.
- Branch naming: `feature/phase{N}-{story-slug}`, `release/v{semver}`,
  `hotfix/{slug}`.
- Read [`CLAUDE.md`](CLAUDE.md) and [`SPEC.md`](SPEC.md) in full before making
  changes — they are the binding contract for how this repo is extended, including
  the constants-first rule, the MongoDB-backed prompt system, and the standard
  agent middleware stack.
- Every change that adds or modifies logic must add or update the matching
  `--demo` scenario in `main.py`, and `python main.py --demo all` must pass before
  a PR is raised.
