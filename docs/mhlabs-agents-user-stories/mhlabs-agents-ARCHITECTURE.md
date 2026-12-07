# mhlabs-agents — Architecture & Design

Status: Draft v0.1 · Repo: `mhlabs-agents` (Azure DevOps)

Name rationale: not `langgraph-mcp-boilerplate` — that locks the repo name to today's orchestration library. `mhlabs-agents` describes the *category* (multi-agent AI framework with skills/workflows/tools), so if the underlying orchestration library changes in two years the repo name still holds.

## 1. What this actually is

`mhlabs_agents` is not a web service. Its own SPEC.md states the scope explicitly: a pure Python package, no HTTP server, consumed as a library by downstream services. It's a multi-agent framework: LangGraph-orchestrated agents, MCP-sourced tools, a DB-driven "skill" plugin system, MongoDB persistence, Azure Key Vault secrets, and pluggable observability.

Applications can install and use the mhlabs-agents package. and build their *own* multi-agent system (legal review, finance ops, support triage — whatever) on the same proven shared layer.

**Important scope consequence:** `mhlabs_agents` is a Python library with no HTTP server. Applications that require an HTTP interface can consume the framework through a separate API layer that calls `agent.invoke()` or `agent.astream()`. This keeps agent orchestration separate from API transport concerns.

## 2. Carried over verbatim (the generic shared layer)

These become `shared/` in the boilerplate, structurally identical to the source:

| Abstraction | Source file | Role |
|---|---|---|
| `BaseAgent(ABC)` (was `BaseAgent`) | `shared/agents/base_agent.py` | Constructor-injects llm/config/skill registry/doc loader/tracer/checkpointer/mcp factory/prompt store. `build()` compiles a LangGraph `create_agent(...)` graph; `invoke()`/`astream()`/`reload_skills()`; async context manager. |
| `SkillAwareMixin` | `shared/agents/skill_mixin.py` | `get_skill_tools()` / `get_skill_middleware()` |
| `AgentInput`/`AgentOutput`/`AgentStreamChunk` | `shared/models/pydantic_io.py` | Canonical envelope. Ships with the shell only — the discriminated `AgentResult` union is defined per-project (one example result model included). |
| `BaseSkill(ABC)` / `DynamicSkill` | `shared/skills/base_skill.py`, `dynamic_skill.py` | Static skills vs DB-loaded skills compiled through `RestrictedPython` sandbox at runtime (locked-down builtins, `_getattr_`/`_write_`/`_getiter_` guards). |
| `SkillRegistry` | `shared/skills/skill_registry.py` | Merges DB skills + static skills (static wins on name collision), per-agent feature flags, concurrent cache pre-warm. |
| `SkillMiddleware` | `shared/skills/skill_middleware.py` | Injects available-skills list into the system prompt; exposes a `load_skill()` tool for lazy full-doc loading. |
| `BaseWorkflow(ABC)` / `WorkflowRegistry` / `WorkflowToolAdapter` | `shared/workflows/*` | Same envelope pattern over a `StateGraph`; any workflow is auto-exposed as a LangChain tool (`run_workflow_{name}`) via the adapter and registered in `SharedToolRegistry`. |
| `LLMProviderFactory` | `shared/llm/llm_provider_factory.py` | Dispatches on `LLMConfig.provider` (anthropic/openai/azure_openai) to the matching LangChain chat model. |
| `MCPServerRegistry` / `MCPClientFactory` | `shared/mcp/*` | Static server list keyed by agent (`used_by`); `AsyncExitStack`-based session lifecycle (documented anyio TaskGroup gotcha carried forward as a code comment, not just tribal knowledge); OpenAI-schema patching for tool compatibility. |
| `BaseTracer(ABC)` / `CompositeTracer` | `shared/observability/*` | Fire-and-forget fan-out to N tracer backends, failures logged not raised, `flush()` with timeout. |
| `AzureKeyVaultProvider` / `resolve_secrets()` | `shared/config/keyvault.py`, `startup.py` | Startup-only bulk secret fetch into memory (zero per-request KV latency); mandatory in every environment, no dev bypass. |
| Beanie init + repository pattern | `shared/db/beanie_init.py`, `repositories/*` | `pymongo.AsyncMongoClient` + `init_beanie(document_models=[...])`; CRUD + soft-delete + version-snapshot repositories. |

## 3. What gets genericized, not carried over as-is

A deliberately trivial `ExampleResearchAgent` (one skill, e.g. `web_search`) and one single-node `ExampleWorkflow`, clearly commented as "delete/replace this, it exists to show the pattern end to end." Nobody should mistake it for real business logic the way a copy-pasted clinical agent might be mistaken for a starting point.

## 4. Framework configuration options

```yaml
project_name: {type: str}
package_name: {type: str, help: "Python package name, e.g. my_agents"}

llm_providers:
  type: str
  multiselect: true
  choices: [anthropic, openai, azure_openai]

observability:
  type: str
  choices: [langfuse, appinsights, both, none]

dynamic_skills:
  type: bool
  default: true
  help: "Include DB-driven skill CRUD + RestrictedPython sandbox. If false, ship static skills only (simpler, no sandbox surface)."

checkpointer:
  type: str
  choices: [mongodb, in_memory]
  default: mongodb

mcp_enabled:
  type: bool
  default: true
  help: "Include MCP client/registry scaffolding for external tool servers."

include_example_domain:
  type: bool
  default: true
```

Post-gen hook prunes: unused LLM provider packages from `pyproject.toml`/`requirements.txt`, the unused tracer backend file(s), the entire `dynamic_skill.py` + RestrictedPython dependency if `dynamic_skills: false`, `MongoDBSaver` wiring if `checkpointer: in_memory`, the whole `shared/mcp/` module if `mcp_enabled: false`, and the example domain folders if `include_example_domain: false`.

## 5. Generated project structure

```
my-agents/
├── main.py                      # argparse CLI demo runner, NOT a web server (inherited scope decision)
├── SPEC.md                      # single living spec, versioned changelog + implementation-order backlog
├── CLAUDE.md                    # AI-agent constitution (generalized from source, see §7)
├── src/<package_name>/
│   ├── shared/                  # verbatim per §2, minus pruned options
│   ├── agents/
│   │   └── example/             # only if include_example_domain
│   └── workflows/
│       └── example_workflow/    # only if include_example_domain
├── src/<package_name>/tests/    # mirrors shared/agents/workflows, one test per abstraction
├── azure-pipelines.yml          # see §8 — PR gate added, unlike source
├── pyproject.toml / requirements.txt / requirements-dev.txt
└── .env.example
```

## 6. Where this fits the boilerplate family

Registered as an ADO repo template alongside `fastapi-boilerplate`, `dotnet-webapi-boilerplate`, `react-boilerplate`. Mergeable via `solution-composer` (Pattern A, subfolder composition from the earlier design): a realistic client shape is `backend-agents/` (this boilerplate) + `backend-api/` (`fastapi-boilerplate`, thin wrapper exposing `invoke`/`astream` as endpoints) + `frontend/` (`react-boilerplate`, an admin UI for managing skills/workflows against the dynamic-skill CRUD API).

## 7. Spec-driven development: keep the proven pattern, don't replace it

Decision: use `SPEC.md` and `CLAUDE.md` as the project specification and implementation-governance documents. `SPEC.md` provides the architecture, requirements, versioned changelog, and implementation order. `CLAUDE.md` defines the rules that contributors and coding agents must follow.

**CLAUDE.md**, generalized from the source's 8 non-negotiable rules: read SPEC.md fully every session; one story per session, no speculative scope; constants-first in `shared/constants.py`; prompt text lives in the DB-backed prompt store with defaults marked in-module (generalized language, no longer "MongoDB" specifically if `dynamic_skills`/prompt-store options change the backing store — keep the principle, parameterize the storage mechanism); respect existing patterns (DI, ABCs, canonical I/O, factory functions); tests in the same PR; no direct merges to main; `requirements.txt`/`pyproject.toml` must always agree with exact pins.

**SPEC.md** documents the framework's architecture and implementation contracts, including architecture overview, repository layout, MCP integration, skills, MongoDB collections, canonical schemas, infrastructure providers, agents, workflows, settings, dependency management, implementation order, seeding, environment configuration, and CI/CD.

Domain-specific sections provide example configurations and guidance for teams extending the framework with their own agents and workflows. The changelog and implementation order track the evolution of `mhlabs_agents`.

## 8. One deliberate improvement over the source pipeline

The source `azure-pipelines.yml` triggers only on `v*` tags and `release/*` branches (`pr: none`) — there is no lint/test gate on pull requests; `Build → Publish-to-Artifacts-feed` is the whole pipeline. For a boilerplate that many teams will build on, that gap gets fixed: add a PR-triggered stage (ruff + mypy + pytest) ahead of the existing tag-triggered Build/Publish stages, so every generated project starts with CI actually gating merges, not just publishing releases.

## 9. Open items for review

Confirm whether the example domain should be even more minimal (a single agent + single skill, no workflow) versus showing the full agent+skill+workflow composition end to end as proposed; confirm the prompt-store genericization language in CLAUDE.md doesn't lose meaning if a team disables Mongo entirely; confirm whether `solution-composer` (from the earlier design) should ship a ready-made `agentic-ai + fastapi + react` solution manifest as a first-class example, given this is a concretely useful combination.
