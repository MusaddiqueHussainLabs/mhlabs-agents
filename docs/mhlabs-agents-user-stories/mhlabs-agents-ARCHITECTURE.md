# mhlabs-agents — Architecture & Design

Status: Draft v0.1 · Repo: `mhlabs-agents` (Azure DevOps) · Derived from: `C:\AscendionDevOps\healthcare_agents`

Name rationale: not `langgraph-mcp-boilerplate` — that locks the repo name to today's orchestration library. `mhlabs-agents` describes the *category* (multi-agent AI framework with skills/workflows/tools), so if the underlying orchestration library changes in two years the repo name still holds.

## 1. What this actually is

`healthcare_agents` is not a web service. Its own SPEC.md states the scope explicitly: a pure Python package, no HTTP server, consumed as a library by downstream services. It's a multi-agent framework: LangGraph-orchestrated agents, MCP-sourced tools, a DB-driven "skill" plugin system, MongoDB persistence, Azure Key Vault secrets, and pluggable observability — currently wearing a healthcare prior-authorization domain (clinical/compliance/coverage/synthesis/supervisor agents, a prior-auth workflow).

This boilerplate strips the healthcare domain out and keeps the framework, so any team can clone it and build their *own* multi-agent system (legal review, finance ops, support triage — whatever) on the same proven shared layer.

**Important scope consequence:** because this stays a library with no HTTP server, it composes with the rest of the boilerplate family rather than duplicating it. A client that wants this agent framework reachable over HTTP gets there by merging `mhlabs-agents` (the library) with `fastapi-boilerplate` (a thin API layer that calls `agent.invoke()` / `agent.astream()`) via `solution-composer` — not by bolting FastAPI onto this repo. Same separation of concerns the source repo already enforces.

## 2. Carried over verbatim (the generic shared layer)

These become `shared/` in the boilerplate, renamed to drop "Healthcare" but otherwise structurally identical to the source:

| Abstraction | Source file | Role |
|---|---|---|
| `BaseAgent(ABC)` (was `BaseHealthcareAgent`) | `shared/agents/base_agent.py` | Constructor-injects llm/config/skill registry/doc loader/tracer/checkpointer/mcp factory/prompt store. `build()` compiles a LangGraph `create_agent(...)` graph; `invoke()`/`astream()`/`reload_skills()`; async context manager. |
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

The 6 healthcare result models, the 5 domain MCP servers (ICD-10/PubMed/ClinicalTrials/NPI/CMS), the 4 domain agents and 3 workflows, and all healthcare constants are replaced with **one example domain**: a deliberately trivial `ExampleResearchAgent` (one skill, e.g. `web_search`) and one single-node `ExampleWorkflow`, clearly commented as "delete/replace this, it exists to show the pattern end to end." Nobody should mistake it for real business logic the way a copy-pasted clinical agent might be mistaken for a starting point.

## 4. Copier-selectable options

```yaml
# copier.yml (key prompts)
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
├── copier/{copier.yml, tasks.py}
├── azure-pipelines.yml          # see §8 — PR gate added, unlike source
├── pyproject.toml / requirements.txt / requirements-dev.txt
└── .env.example
```

## 6. Where this fits the boilerplate family

Registered as an ADO repo template alongside `fastapi-boilerplate`, `dotnet-webapi-boilerplate`, `react-boilerplate`. Mergeable via `solution-composer` (Pattern A, subfolder composition from the earlier design): a realistic client shape is `backend-agents/` (this boilerplate) + `backend-api/` (`fastapi-boilerplate`, thin wrapper exposing `invoke`/`astream` as endpoints) + `frontend/` (`react-boilerplate`, an admin UI for managing skills/workflows against the dynamic-skill CRUD API) — three independent templates, one client repo, each updatable independently later via `copier update`.

## 7. Spec-driven development: keep the proven pattern, don't replace it

Decision: keep the source repo's own SPEC.md + CLAUDE.md mechanism rather than switching to GitHub Spec Kit tooling for this repo. It's already a mature, working implementation of the same idea Spec Kit formalizes — one source of truth, a constitution the AI agent must follow, a versioned changelog, a numbered implementation-order backlog — and it's been proven across 60+ implementation steps on the source codebase. Introducing a different tool/CLI here would mean retraining a workflow that already works, for a repo that's about to be forked many times.

Concretely, the boilerplate ships:

**CLAUDE.md**, generalized from the source's 8 non-negotiable rules: read SPEC.md fully every session; one story per session, no speculative scope; constants-first in `shared/constants.py`; prompt text lives in the DB-backed prompt store with defaults marked in-module (generalized language, no longer "MongoDB" specifically if `dynamic_skills`/prompt-store options change the backing store — keep the principle, parameterize the storage mechanism); respect existing patterns (DI, ABCs, canonical I/O, factory functions); tests in the same PR; no direct merges to main; `requirements.txt`/`pyproject.toml` must always agree with exact pins. One new rule added for the boilerplate specifically: **files that are Jinja2-templated by Copier must not contain unescaped `{{ }}` outside of `{% raw %}...{% endraw %}` blocks** — a real gotcha, since Copier's default delimiters collide with any literal double-curly-brace content (JSON examples, some Python literals) in template files.

**SPEC.md**, same ~36-section skeleton as the source (Goals/Principles → Architecture Overview → Repository Layout → MCP Server Registry → SKILL.md Architecture → Constants → MongoDB Collections → Canonical I/O Schemas → Shared Infrastructure Layer, one subsection per factory → BaseAgent ABC → AgentState → SkillMiddleware → BaseWorkflow ABC → Workflow Node Pattern → Example Workflow → WorkflowToolAdapter → WorkflowRegistry → Example Agent Spec → Dynamic Skills CRUD API → MongoDB Checkpointer → Streaming → Configurable Prompts → Observability Contract → Settings → pyproject.toml → requirements.txt → Factory Functions → SOLID/OOP Constraints → Testing Requirements → Implementation Order → main.py spec → Seeder spec → Real Services Contract with graceful-degradation rule per integration → .env.example → CI/CD pipeline), but the domain sections (MCP Server Registry, Per-Agent Specs, Built-in Workflows) are written as fill-in-the-blank instructions for the next team, and §0 Changelog / §Implementation Order both restart at v0.1.0 / step 1. The "Real Services Contract" per-integration graceful-degradation rule is one of the strongest patterns in the source repo and is kept verbatim as a required section for any new integration a team adds.

## 8. One deliberate improvement over the source pipeline

The source `azure-pipelines.yml` triggers only on `v*` tags and `release/*` branches (`pr: none`) — there is no lint/test gate on pull requests; `Build → Publish-to-Artifacts-feed` is the whole pipeline. For a boilerplate that many teams will build on, that gap gets fixed: add a PR-triggered stage (ruff + mypy + pytest) ahead of the existing tag-triggered Build/Publish stages, so every generated project starts with CI actually gating merges, not just publishing releases.

## 9. Open items for review

Confirm whether the example domain should be even more minimal (a single agent + single skill, no workflow) versus showing the full agent+skill+workflow composition end to end as proposed; confirm the prompt-store genericization language in CLAUDE.md doesn't lose meaning if a team disables Mongo entirely; confirm whether `solution-composer` (from the earlier design) should ship a ready-made `agentic-ai + fastapi + react` solution manifest as a first-class example, given this is a concretely useful combination.
