# SPEC.md — mhlabs_agents

Single source of truth for this repo. Read completely before writing code. If something isn't here, ask — do not invent (per `CLAUDE.md`).

Lineage: generalized from the real, working `healthcare_agents` codebase (LangGraph + MCP multi-agent prior-authorization system). Every abstraction below is verified against that codebase's actual source (including its 3600+ line internal `SPEC.md`), with the healthcare domain replaced by an example domain (two agents + a supervisor) and multi-cloud/open-source provider choices for secrets, storage, observability, and LLM routing layered in throughout — all shipped as real, always-present, working code selected at runtime via `.env`, not through any code-generation or scaffolding step (v0.6.0 — see §0). Where the source repo's own spec goes into concrete implementation detail (exact class fields, exact CLI behavior, exact pipeline YAML), this document goes to the same depth, adapted to the generic example domain — this is a rule for every section below, not just the ones the depth was originally missing from.

## §0. Changelog

| Version | Change |
|---|---|
| v0.1.0 | Initial spec: shared infrastructure layer, one example agent, one example workflow, Copier scaffolding. |
| v0.2.0 | Dropped `tests/` — verification now lives in `main.py` demo scenarios. Added multi-cloud + open-source provider axes (secrets, object storage, observability, LLM providers) behind new ABCs. Added `shared/models/activity.py`, the canonical wire-shape shared with `fastapi-boilerplate`'s conversations API. Added LiteLLM auto-router as an `llm_routing` option. Pinned configurable prompts to MongoDB explicitly. Removed the Testing Requirements section. |
| v0.2.1 | Merged v0.1.0 and v0.2.0 into one self-contained document. |
| v0.3.0 | Fully detailed MongoDB collection schemas (all six documents, full field lists, indexes, collection table). Added a dedicated Tool Registry section unifying MCP tools and native LangChain tools through `SharedToolRegistry`. Expanded the example domain to two agents (research + writer) plus a `SupervisorAgent` with routing. Added a dedicated Dynamic Skills CRUD API section. Renamed Observability to a Zero-Latency Contract with explicit non-blocking guarantees. Changed `requirements.txt`/`pyproject.toml` policy to always-latest-from-PyPI (a deliberate, flagged deviation from the parent repo's exact-pin rule — see §22). |
| v0.4.0 | Full line-by-line comparison against the real `healthcare_agents/SPEC.md` (3611 lines). Purely additive — nothing below removed or replaced, only detailed further. Added: §2.2 Consumer Call Paths; a full SKILL.md Architecture subsection under §11 (frontmatter schema, canonical map, `SkillDocLoader`'s three backends with retry); richer Mongo schemas across §6 (`SkillDocument`, `WorkflowDocument` with nested `WorkflowNodeConfig`, `AuditLogDocument` covering both invocation-audit and CRUD-audit write paths, `TraceDocument` with `SkillCallRecord`/`LLMCallRecord` fully defined, `langgraph_checkpoints` added to the Full Collection List); an extensible `from_prior_outputs()` pattern on `AgentInput` (§7), wired concretely into the example workflow's writer node (§13); `LLMConfig.as_model_string()` (§6, §8) and its use in `create_agent(model=...)`; an enriched `SharedToolRegistry` with `agent_scope`/`workflow_scope`/`tags`/`enabled` and the matching lookup/lifecycle methods (§9); a hot-reloadable `SharedPromptStore` (§19); a fully worked workflow-node code example (§13); an ASCII graph diagram for `BaseAgent`'s compiled graph (§10) and for the example workflow (§16); explicit routing-priority pseudocode and per-agent seed-config values for `SupervisorAgent` (§15); an explicit security blocklist and length cap for dynamic `tool_code` (§12), plus pagination and version/rollback/cache-invalidation methods on `SkillRepository`; reconciled the `requirements.txt`/`pyproject.toml` policy against the source repo's actual mechanism — exact pins refreshed periodically via a documented process, with `pyproject.toml` floors reserved for library-consumer flexibility (§22), while keeping the lockfile idea as a compatible detail rather than the primary mechanism; a brand-new **§25 SeederService — MongoDB Seeding** section; a fully rendered, literal **`.env.example`** file (§21) instead of a table only; a fully expanded **Azure DevOps CI/CD Pipeline** section (§29) with trigger strategy, pipeline variables, stage-by-stage detail, prerequisites, and the complete `azure-pipelines.yml`; a much more granular, per-file **Implementation Order** (§26); and a fully fleshed-out **`main.py`** section (§27) with its ground rules, sample data, full runnable structure, and prerequisites checklist. |
| v0.4.1 | US-046 corrections: (1) all Python files in `template/src/` and `template/main.py` now have `.jinja` suffix so Copier properly processes `{{ package_name }}` placeholders; (2) `copier.yml` now includes `default: [anthropic, azure_openai]` for `llm_providers` multiselect so `copier copy --defaults` works; (3) `.copier-answers.yml.jinja` conditionally renders `llm_providers` to handle undefined values in the multiselect with defaults. These are corrections to the Copier template infrastructure only — no changes to the spec's architectural or behavioral requirements. |
| v0.5.0 | **Scaffolding engine switched from Copier to Cookiecutter, paired with `cruft` for update tracking.** Rationale: standardizing on the tool named directly in this project's own tooling choice going forward. Cookiecutter has no native equivalent to Copier's `multiselect`, so `llm_providers` is replaced by one boolean flag per provider (`include_llm_anthropic`, `include_llm_openai`, `include_llm_azure_openai`, `include_llm_aws_bedrock`, `include_llm_gcp_vertex_ai`, `include_llm_ollama_self_hosted`) — the idiomatic Cookiecutter pattern for "select any subset of N options," confirmed against Cookiecutter's own Boolean/Choice Variables docs. Cookiecutter also has no native per-option help text; `__prompts__` (Cookiecutter ≥2.2, confirmed current in 2.7.1 docs) replaces Copier's inline `help:` strings, including nested `{"__prompt__": ..., "<choice>": "<label>"}` blocks for per-choice descriptions on the remaining single-select fields (`llm_routing`, `secrets_provider`, `object_storage_provider`, `checkpointer`, `llm_observability`, `platform_observability`). The repo-root `copier/copier.yml` + `copier/tasks.py` are replaced by `cookiecutter.json` (repo root) + `hooks/pre_gen_project.py` (validation) + `hooks/post_gen_project.py` (the pruning logic that was in `tasks.py`, following Cookiecutter's own documented conditional-file-removal idiom). Copier's `_subdirectory` mechanism is replaced by Cookiecutter's native convention of nesting the actual template content under a `{{ cookiecutter.project_slug }}/` folder, with `SPEC.md`/`CLAUDE.md`/this repo's own `azure-pipelines.yml`/`docs/` staying at the true repo root, outside that folder, exactly as they did outside Copier's `_subdirectory` before. **Cruft, not bare Cookiecutter, is the prescribed consumption path** (§4): bare Cookiecutter has no mechanism at all for pulling later template improvements into an already-generated project; `cruft create`/`cruft update`/`cruft check` restore that capability (recording the template commit + answers in `.cruft.json`, the direct analogue of `.copier-answers.yml`) without giving up Cookiecutter-template compatibility — `cruft` is explicitly built as a thin, fully-compatible layer over Cookiecutter, not a fork. See §4 for the full rewritten options schema and hook contents. |
| v0.5.1 | Two production-readiness fixes attempted post-migration (US-047/US-048): the naive line-filtering `post_gen_project.py` pruning of `llm_provider_factory.py` was replaced, but the replacement introduced generated `match`/`case` blocks that are syntactically invalid whenever every `include_llm_*` flag renders false (a `match` statement with zero `case` arms is a Python `SyntaxError`). This, plus an incompletely-verified dependency-pin audit, is the direct motivation for v0.6.0 below: every one of these defects is a symptom of doing code selection at generation time via a templating engine, rather than shipping all provider code as real, always-present, always-parseable Python. |
| v0.6.0 | **Scaffolding engine removed entirely. No Cookiecutter, no `cruft`, no Copier, no Jinja, no `hooks/`, no `.jinja` files, no `{{ }}` anywhere in this repository.** This repo IS the project — there is no separate "template repo" that generates a different "generated project." Every provider/backend that used to be a generation-time inclusion flag (all six LLM providers, all four `secrets_provider` choices, all four `object_storage_provider` choices, all three `checkpointer` choices, both `llm_observability` choices, all five `platform_observability` choices) now ships as real, complete, always-present, always-working Python behind the same `BaseSecretsProvider`/`BaseBlobStorageProvider`/`BaseTracer`/`BaseCheckpointSaver` ABCs this spec already required (§8, §17, §20), selected at **runtime** via plain `.env` values read by `Settings` (pydantic-settings) and dispatched through simple `if`/`elif`/`raise` factory functions (§4, §23) — never `match`/`case`, and never anything a templating engine writes or prunes. `include_example_domain` is no longer a flag of any kind: the two example agents, the supervisor, and the example workflow ship as ordinary source files; a team that doesn't want them deletes `agents/example_research/`, `agents/example_writer/`, `agents/supervisor/`, `workflows/example_workflow/`, and their `SeederService` seed rows by hand, the same way they'd delete any other file in a cloned repo. Distribution model: `git clone` this repo, point its remote at your own repo (or `rm -rf .git && git init`), rename the package folder and a short, documented list of internal references (§4) if you want a different name than `mhlabs_agents`, edit `.env`, optionally delete whichever provider files/example domain you don't need, `pip install -r requirements.txt`, `python main.py --demo all` to verify, then push to your own repo and keep building. Rationale: three real, shipped defects in the Cookiecutter+cruft mechanism (v0.5.0/v0.5.1 above) were all symptoms of the same root cause — mutating/pruning generated Python source is inherently fragile (line-filtering corrupts multi-line blocks; template-conditional code arms can render syntactically empty) — and a templating engine adds real adoption friction (an extra tool to install, an extra file format to learn, an extra "how do I regenerate/update" question) for a boilerplate whose actual audience wants to clone it once and diverge immediately, not stay in sync with upstream forever. Removing the engine removes the whole defect class at once and matches how this kind of boilerplate is actually used in practice. |
| v0.7.0 | **`BaseAgent` finished its migration onto LangChain's prebuilt `create_agent()` (from `langchain.agents`), a standard five-middleware fault-tolerance/guardrail stack was added, streaming was standardized on `stream_events(version="v3")`, structured I/O was formalized on both sides of the canonical envelope, and secrets/credential handling was hardened into an explicit, no-exceptions contract.** Confirmed against LangChain's own current docs (`docs.langchain.com/oss/python/langchain/agents`, fetched and read in full at the time of this change): `BaseAgent.build()` (§10) now calls `create_agent(model=..., tools=..., system_prompt=..., middleware=[...], response_format=..., state_schema=..., context_schema=..., checkpointer=..., name=...)` directly and stores the returned `CompiledStateGraph` — replacing the hand-assembled `StateGraph`/`_build_graph()` this spec described in earlier versions; several sections (§2, §6's `LLMConfig.as_model_string()`, §11's `SkillMiddleware(AgentMiddleware)`) already anticipated this shape from prior work, and this version closes the remaining gaps rather than re-deriving what was already correct. Every agent now assembles a standard, fixed-order middleware stack: this repo's own re-plumbed `SkillMiddleware` first (a true `AgentMiddleware` subclass now, not a bespoke wrapper), then `PIIMiddleware`, then `HumanInTheLoopMiddleware`, then `ModelRetryMiddleware`, then `ToolRetryMiddleware`, then `TodoListMiddleware` — all five of the latter shipping in core `langchain.agents.middleware` with no extra dependency (§10 documents the full ordering rationale: skills/context first, guardrails before fault-tolerance before task-tracking). This repo deliberately does **not** take a dependency on the separate `deepagents` package: `deepagents.SubAgentMiddleware`'s job stays filled by this repo's own MongoDB-audited Workflow/Supervisor orchestration (§11, §13, §15), and `deepagents.SkillsMiddleware`'s job stays filled by this repo's own DB-driven, versioned, sandboxed skill system (§11) — both are kept, deliberately, because they are DB-driven, versioned, and audited (§6, §12, §25) in ways `deepagents`'s file/state-backed primitives are not, which matters for this boilerplate's compliance-oriented healthcare lineage. `LLMProviderFactory` (§8) is rewritten around `init_chat_model("<provider>:<model>", **provider_kwargs)` for all six providers, since it is the one LangChain entry point that accepts provider-specific constructor kwargs such as `azure_deployment=` — exact provider-prefix strings and required kwargs per provider must be re-verified against the installed LangChain version at implementation time, the same "verify at implementation time" posture this spec already takes with LiteLLM router config (§8, §30). `AgentInput`/`AgentOutput` (§7) gain optional `input_schema`/`response_format` hooks so an individual agent can layer strict Pydantic validation onto the generic envelope — on both the inbound and outbound side — without changing the wire shape every other agent/workflow relies on. Streaming is standardized on `agent.stream_events(version="v3")` (§18), with its full-state snapshots translated into this repo's existing `STREAM_EVENT_*` vocabulary; LangGraph-native `.astream(stream_mode=STREAM_MODE, version=STREAM_VERSION)` remains a documented, available, lower-level escape hatch (the compiled object is still an ordinary LangGraph graph) but is no longer `BaseAgent`'s default path — a new `STREAM_EVENTS_VERSION="v3"` constant (§5) governs the prescribed contract instead. Separately, and unrelated to the `create_agent()` work except in sharing this version bump: `SECRETS_PROVIDER` is reconfirmed, more forcefully, as mandatory in every environment including local dev, with no `none` value now or ever (§4, §8, §21, §28); a new §8 subsection documents the exact local-dev-vs-deployed credential mechanism per secrets/storage provider — Azure, AWS, and GCP each resolve local-dev and deployed credentials transparently through the same cloud-SDK default credential chain (`DefaultAzureCredential`, `boto3`'s default credential chain, Application Default Credentials) with zero `ENVIRONMENT`-based branching anywhere in this repo's own code, while HashiCorp Vault is the one provider that genuinely requires an explicit `if ENVIRONMENT == production` branch inside `HashicorpVaultProvider`, since it has no vendor SDK doing this transparently on its behalf; and `.env.example`'s field table (§21) is re-audited so every blank secret-value field is described, unambiguously, as a `Settings` placeholder only — populated in-memory by `resolve_secrets()` at startup and never to be typed into the file, in any environment. |

| v0.7.1 | **Six gaps closed after real implementation work on top of v0.7.0 surfaced them — this version documents what the build discovered, not a new architectural decision.** All six were found by comparing this spec against a working build of the code and are purely additive/corrective: (1) `BaseAgent.__init__` (§10) was missing two constructor params the rest of the section already assumed — `audit_repository: AuditRepository` and `llm_provider_factory: LLMProviderFactory` — both now added to the signature and the docstring, with an explicit note that `llm_provider_factory` is not an alternative to the constructor-injected `llm` param but serves a separate call site inside `build()`. (2) `BaseWorkflow.__init__` (§13) was likewise missing `audit_repository: AuditRepository` — a workflow's audit trail is its own explicit write, independent of any node's underlying agent's own audit record — and §13's worked example was invoking `AgentInput(messages=state["messages"], ...)` directly on LangGraph `BaseMessage` objects instead of converting them first; the example now imports and calls `convert_to_openai_messages` (`langchain_core.messages.utils`) before constructing `AgentInput`. (3) §8 and §21 previously left it ambiguous whether `resolve_secrets()`/`Settings.apply_secrets()` needed to export LLM-provider API keys into `os.environ` in addition to setting the `Settings` attribute; both sections now state plainly that this is required, since `init_chat_model`'s anthropic/openai/azure_openai/litellm_router construction paths pass no `api_key=` kwarg and read the key directly from the process environment — setting only the `Settings` attribute is an incomplete implementation, not a valid alternative. (4) §21's `.env.example` LLM-providers comment and the surrounding prose incorrectly claimed the example domain seeds `example_research`→`anthropic` and `example_writer`→`azure_openai`; corrected, in both §21 and §25, to reflect that §25's seed table does not currently override `provider` per agent, so all three example agents inherit `LLMConfig`'s class default (`azure_openai`) — the documentation was wrong, not the seed table. (5) §25's `SeederService.__init__` was missing `settings: Settings`, needed so `seed_agent_configs()` can populate each seeded agent's `llm.azure_deployment`/`azure_endpoint`/`azure_api_version` from resolved `Settings` values instead of leaving them at empty class defaults, which crashes `AzureChatOpenAI` construction at first agent build — now added, with rationale. (6) §9's `SharedToolRegistry` was missing `is_registered(name) -> bool`, and had no documented dedup rule for `BaseAgent.build()`'s native-tool registration loop; since `WorkflowRegistry.register()` can already register a workflow tool by the time `SupervisorAgent`'s own build tries to register largely-overlapping native tools, `build()`'s loop must check `is_registered()` first and skip already-present names rather than triggering `ERR_TOOL_DUPLICATE` — both the method and the skip rule are now documented. Separately, §20 gained a "verify against the installed SDK version at implementation time" caveat for Langfuse, flagging that v3/v4 removed the v2 client's `.trace()`/`.generation()`/`.span()` methods in favor of an OTel-based `start_observation()`/`start_as_current_observation()` model — matching the existing caveat style already used for LangChain provider prefixes and LiteLLM Proxy config. |

Implementation Order (§26) reflects the current, merged state below. This file is both the source of truth and the execution backlog, in one document.

## §1. Goals & Principles

Ship a domain-agnostic multi-agent framework — LangGraph-orchestrated agents, MCP-sourced tools, native LangChain tools, a DB-driven skill plugin system, MongoDB persistence, pluggable secrets/storage/observability, pluggable and auto-routed LLM providers — that any team clones and extends with their own agents/workflows.

This is a **pure Python package, no HTTP server**. HTTP exposure is `fastapi-boilerplate`'s job (via its conversations-API addendum, which imports the `Activity` schema owned here — §7) — not this repo's concern.

**No cloud is hardcoded.** Secrets, object storage, and platform observability are each behind an ABC with at least one fully open-source, self-hostable implementation (HashiCorp Vault, MinIO, OpenTelemetry+Prometheus) alongside Azure/AWS/GCP-managed ones, so the same codebase runs unmodified on any of the three clouds or on-prem.

Other principles: constants-first, no hardcoded strings anywhere; prompts resolved from MongoDB, never inlined (§19); constructor injection everywhere, no hidden globals; one abstraction, one file; every integration degrades gracefully and explicitly (§28); tests do not exist as a separate suite — **verification of every scenario happens by running `main.py`** (§27), a deliberate, confirmed simplification for this boilerplate, not an oversight; observability must never add synchronous latency to an invocation (§20); dependencies are exact-pinned but refreshed on a documented cadence rather than pinned once and left to rot (§22), a deliberate reconciliation with this project family's usual pinning rule rather than an exception to it.

## §2. Architecture Overview & Vocabulary

- **Agent** — a single LLM-driven actor (`BaseAgent` subclass) compiled via LangChain's prebuilt `create_agent()` (from `langchain.agents`) into a `CompiledStateGraph`, never a hand-built `StateGraph` (§10) — with its own skills, MCP tools, native LangChain tools, and a fixed-order middleware stack (§10).
- **Skill** — a tool available to an agent, either static (defined in code) or dynamic (loaded from MongoDB at runtime, sandboxed via RestrictedPython), managed through a CRUD API (§12).
- **Native tool** — a plain LangChain `BaseTool` (a community integration or a bare `@tool`-decorated function) attached to an agent without going through the skill abstraction — no DB-driven enable/disable, no sandboxing.
- **Workflow** — orchestrates multiple agents as nodes in a `StateGraph` (`BaseWorkflow` subclass); itself exposed back to agents as a callable tool via `WorkflowToolAdapter`.
- **Supervisor** — a special agent (`SupervisorAgent`) whose tools are *workflows* rather than MCP/skill tools; it decides which registered workflow(s) to run and how (§15).
- **Thread** — a LangGraph checkpointed conversation, identified by `thread_id`. Same identifier `fastapi-boilerplate` uses as `conversation_id`.
- **Trace** — one `trace_id` per invocation, fanned out to all configured observability backends via `CompositeTracer`, with a hard zero-added-latency guarantee (§20).
- **Activity** — the canonical wire-shape for one message or event crossing the boundary between this framework and any transport (REST, SSE, WebSocket, webhook). Owned here (`shared/models/activity.py`), imported by `fastapi-boilerplate` rather than redefined there — see §7.

### §2.2 Consumer Call Paths

There is more than one legitimate way for calling code to use this package, depending on how much of the framework a consumer needs. All paths are supported simultaneously — choosing one does not foreclose the others, since `factory.py` (§23) builds every layer regardless of which one a given caller happens to use.

| Option | Entry point | What it gives you | When to use it |
|---|---|---|---|
| **A — Single agent, direct** | `agent = await create_example_research_agent(); await agent.invoke(AgentInput(...))` | One built `BaseAgent`, no workflow/supervisor involved. | A caller needs exactly one agent's capability and nothing else — e.g. a background job that only ever needs research summarization. |
| **B — Single agent, streaming** | Same factory function, `async for chunk in agent.astream(...)` | Token-by-token / step-by-step `AgentStreamChunk`s. | Any UI that wants incremental output from one agent. |
| **C — Workflow, direct** | `workflow = await create_example_workflow(); await workflow.invoke(AgentInput(...))` | Multi-agent orchestration (§13) without supervisor routing overhead. | The caller already knows which workflow it wants to run every time — no routing decision needed. |
| **D — Supervisor, forced routing** | `supervisor.invoke(SupervisorInput(selected_workflow=WORKFLOW_EXAMPLE, ...))` | Supervisor's audit/logging/aggregation wrapper around one specific workflow, bypassing the LLM router. | A caller wants the supervisor's uniform `SupervisorResult` envelope and routing-decision logging, but already knows the target workflow (e.g. a specific slash-command in a chat UI). |
| **E — Supervisor, ordered routing** | `supervisor.invoke(SupervisorInput(workflow_names=[...], workflow_mode=...))` | Multiple named workflows run in sequence or in parallel, aggregated into one `SupervisorResult`. | A caller wants a fixed, known multi-workflow pipeline without paying for adaptive LLM routing. |
| **F — Supervisor, adaptive routing** | `supervisor.invoke(SupervisorInput())` (no `selected_workflow`/`workflow_names`) | Full LLM-driven routing — the supervisor's own LLM decides which `run_workflow_*` tool(s) to call. | General-purpose "figure out what to do" entry point — this is what `fastapi-boilerplate`'s conversations API uses by default for a bare inbound message. |
| **G — Full system via `create_full_system()`** | `supervisor, agents, workflows = await create_full_system(settings)` | Every agent, every workflow, and the supervisor, fully wired, in one call. | Process bootstrap (`main.py`, or `fastapi-boilerplate`'s app startup) — the common case for anything long-running. |

`fastapi-boilerplate`'s conversations API defaults to Option G at startup, then Option F per inbound `Activity` unless the caller's `channel_data` explicitly names a workflow (Option D) — that mapping is `fastapi-boilerplate`'s concern, not this repo's, but is documented here since it is the reason Options D/E/F exist as distinct, independently invokable paths rather than being collapsed into one.

## §3. Repository Layout

This is the ONE tree. There is no separate template repository and no generation step — clone this
repo, and this is what you get; see §4 for how a team makes it their own.

```
src/<package_name>/
├── shared/
│   ├── constants.py
│   ├── agents/            base_agent.py, skill_mixin.py, agent_middleware.py
│   ├── skills/             base_skill.py, dynamic_skill.py, skill_registry.py,
│   │                       skill_middleware.py, skill_doc_loader.py
│   ├── workflows/          base_workflow.py, workflow_node.py, workflow_registry.py, workflow_tool_adapter.py
│   ├── llm/                 llm_provider_factory.py (all six providers wired, §4/§8/§23),
│   │                        litellm_router_client.py (real code; only invoked when LLM_ROUTING=litellm_auto_router)
│   ├── mcp/                 mcp_registry.py, mcp_client_factory.py, mcp_tool_adapter.py
│   ├── tools/                shared_tool_registry.py   (§9 — unifies MCP + native LangChain + skill + workflow tools)
│   ├── prompts/              shared_prompt_store.py   (always MongoDB-backed, §19)
│   ├── secrets/               base_secrets_provider.py + all four concrete providers, always present (§4, §8)
│   ├── storage/                base_blob_storage_provider.py + all four concrete providers, always present (§4, §8)
│   ├── config/                settings.py, startup.py
│   ├── db/                     beanie_init.py, seeder.py (§25), repositories/
│   │                           (skill_repository.py, workflow_repository.py, config_repository.py, audit_repository.py)
│   ├── models/                  agent_config_document.py, skill_document.py, skill_version_document.py,
│   │                            workflow_document.py, audit_log_document.py, trace_document.py,
│   │                            pydantic_io.py, activity.py
│   └── observability/          base_tracer.py, tracer_composite.py, logging.py, plus every
│                                llm_observability/platform_observability backend file, all always present (§4, §20)
├── agents/
│   ├── example_research/      agent.py, skills/web_search.py
│   ├── example_writer/         agent.py, skills/draft_summary.py
│   └── supervisor/              agent.py
├── workflows/
│   └── example_workflow/      workflow.py, nodes.py   (research -> writer -> aggregator)
├── litellm_config.yaml        (real file; only read when LLM_ROUTING=litellm_auto_router)
├── main.py                    argparse CLI demo runner — the ONLY verification mechanism (§27)
├── azure-pipelines.yml        (§29 — this repo's own pipeline)
├── pyproject.toml, requirements.txt, requirements-dev.txt (§22)
└── .env.example               (§21 — full rendered content, not just a field table)
```

There is no `tests/` directory. This is a confirmed, deliberate decision — do not add one
speculatively. Note that `langgraph_checkpoints` (the LangGraph thread-checkpoint collection,
§6/§17) is **not** a Beanie document and has no file under `shared/models/` — it is owned entirely
by the `langgraph-checkpoint-mongodb` package and only ever touched through `BaseCheckpointSaver`.

The example agents/workflow (`agents/example_research/`, `agents/example_writer/`,
`agents/supervisor/`, `workflows/example_workflow/`) are ordinary source files, not a
conditionally-scaffolded feature — a team that doesn't want them deletes the four folders above
and their matching `SeederService` seed rows (§25) by hand, exactly as they would delete any other
file after cloning. Likewise, a team that only needs one LLM provider, one secrets provider, etc.
deletes the concrete provider files it doesn't need out of `shared/llm/`, `shared/secrets/`,
`shared/storage/`, `shared/observability/` and removes the matching lines from
`requirements.txt`/`pyproject.toml` — see §4 for exactly which files/lines correspond to which
provider.

## §4. Runtime Configuration & Provider Selection

There is no generation step, no template engine, and nothing to answer questions to. Every
provider/backend that used to be a scaffolding-time choice is real, complete, always-present code
in this repo, selected at **runtime** by plain values in `.env`, read once at startup by
`Settings` (pydantic-settings, `shared/config/settings.py`) and dispatched through a small factory
function per axis (§23). Adding a new provider later, or trimming ones you don't want, is an
ordinary code change — never a templating exercise.

**`Settings` fields governing provider selection** (defaults shown match §21's rendered `.env.example`):

| Field | Type / allowed values | Default | Dispatched by |
|---|---|---|---|
| `SECRETS_PROVIDER` | `azure_keyvault` \| `aws_secrets_manager` \| `gcp_secret_manager` \| `hashicorp_vault` | `azure_keyvault` | `shared/secrets/` factory function → the matching `BaseSecretsProvider` concrete class |
| `OBJECT_STORAGE_PROVIDER` | `azure_blob` \| `aws_s3` \| `gcp_cloud_storage` \| `minio` | `azure_blob` | `shared/storage/` factory function → the matching `BaseBlobStorageProvider` concrete class |
| `CHECKPOINTER` | `mongodb` \| `redis` \| `in_memory` | `mongodb` | `shared/db/` factory function → the matching `BaseCheckpointSaver` (§17) |
| `LLM_ROUTING` | `direct` \| `litellm_auto_router` | `direct` | `LLMProviderFactory` (§8, §23) — `litellm_auto_router` routes every agent through `litellm_router_client.py` + `litellm_config.yaml` instead of a direct per-agent provider call |
| `LLM_OBSERVABILITY` | `langfuse` \| `none` | `langfuse` | `CompositeTracer` (§20) — adds/omits the Langfuse tracer |
| `PLATFORM_OBSERVABILITY` | `none` \| `appinsights` \| `aws_cloudwatch` \| `gcp_cloud_monitoring` \| `otel_prometheus` | `none` | `CompositeTracer` (§20) — adds/omits the selected platform tracer |
| `MCP_ENABLED` | bool | `true` | `startup.py` — whether `MCPServerRegistry` initializes any configured MCP servers at all |
| `DYNAMIC_SKILLS_ENABLED` | bool | `true` | `SkillMiddleware` (§11) — whether DB-driven `DynamicSkill` loading is attempted at all; static skills are unaffected either way |

**`SECRETS_PROVIDER` is mandatory, full stop — in every environment, including local development, with no exception and no way to turn it off.** There is no `none` value in the allowed set above, there never has been, and there never will be — this is not an oversight to be filed under §30. A process with no reachable secrets provider does not start in a degraded mode; it does not start at all (`StartupError(ERR_SECRETS_CONFIG_REQUIRED)`, §8). This applies identically whether `ENVIRONMENT=development` on a laptop or `ENVIRONMENT=production` in a cluster — the *provider* selected may differ (§28's local-dev walkthrough), but "have a working secrets provider" is never optional. See §8's new local-dev-vs-deployed credential subsection for exactly how each of the four providers resolves credentials in each environment, and §21/§28 for the enforcement of "no real secret value ever lives in `.env`."

Which LLM provider a given *agent* actually calls is not a repo-wide setting at all, and never was
— it is the per-agent `LLMConfig.provider` field on that agent's `AgentConfigDocument`, seeded by
`SeederService` (§25) and hot-reloadable like every other agent config field. What changed with
v0.6.0 (§0) is only that `llm_provider_factory.py` now always has a real, working branch for every
one of `anthropic` / `openai` / `azure_openai` / `aws_bedrock` / `gcp_vertex_ai` /
`ollama_self_hosted` — none of them require a generation-time flag to exist.

Every factory function in `shared/` follows the same shape — a plain `if`/`elif` chain ending in
an unconditional `else: raise ValueError(...)`, never `match`/`case` (deliberately — see §0's
v0.5.1 entry for why a conditionally-empty dispatch block is a real risk worth designing away, not
just a stylistic preference):

```python
def create_secrets_provider(settings: Settings) -> BaseSecretsProvider:
    if settings.secrets_provider == "azure_keyvault":
        return AzureKeyVaultProvider(settings)
    elif settings.secrets_provider == "aws_secrets_manager":
        return AwsSecretsManagerProvider(settings)
    elif settings.secrets_provider == "gcp_secret_manager":
        return GcpSecretManagerProvider(settings)
    elif settings.secrets_provider == "hashicorp_vault":
        return HashicorpVaultProvider(settings)
    else:
        raise ValueError(ERROR_UNKNOWN_SECRETS_PROVIDER.format(value=settings.secrets_provider))
```

**Making this repo your own.** There is no `project_name`/`package_name` prompt — you clone, then:

1. `git clone <this-repo-url> my-project && cd my-project && rm -rf .git && git init` (or, if you'd
   rather keep this repo's history, `git remote set-url origin <your-new-repo-url>` instead of
   re-initializing).
2. If you want a package name other than `mhlabs_agents`, rename the
   `src/mhlabs_agents/` folder and update the small, fixed list of places that name
   appears literally: `pyproject.toml`'s `[project] name`, every `from mhlabs_agents...`
   import across `src/`, and `main.py`'s own imports. This is a single find-and-replace across a
   plain-text codebase, not a rendering step — any editor's project-wide rename handles it.
3. `cp .env.example .env` and fill in real values for whichever `SECRETS_PROVIDER`/
   `OBJECT_STORAGE_PROVIDER`/etc. you're actually running (§21).
4. Optional trimming — delete whichever of these you don't need; nothing else in `shared/`
   depends on them (§24's Liskov point is exactly what makes this safe):
   - Unused LLM providers: delete the corresponding branch in `llm_provider_factory.py` and that
     provider's package from `requirements.txt`/`pyproject.toml` (e.g. remove the `aws_bedrock`
     branch + `langchain-aws` if you'll never use Bedrock).
   - Unused `secrets_provider`/`object_storage_provider` implementations: delete the concrete
     provider file(s) you don't need from `shared/secrets/`/`shared/storage/` and their SDK
     dependency; keep whichever one your `.env` actually selects.
   - `litellm_config.yaml` + `shared/llm/litellm_router_client.py`, if you'll only ever use
     `LLM_ROUTING=direct`.
   - `shared/skills/dynamic_skill.py` + the `restrictedpython` dependency, if you'll never enable
     `DYNAMIC_SKILLS_ENABLED`.
   - `shared/mcp/`, if you'll never enable `MCP_ENABLED`.
   - `agents/example_research/`, `agents/example_writer/`, `agents/supervisor/`,
     `workflows/example_workflow/`, and their `SeederService` seed rows (§25), once you've built
     your own agents/workflows and no longer need the worked example.
5. `pip install -r requirements.txt`, then `python main.py --demo all` to confirm your trimmed
   repo still runs end to end (§27) before you build on top of it.
6. Push to your own remote and keep going — there is no upstream to stay in sync with; this is
   now your codebase.

## §5. Constants File

`shared/constants.py` is the only place English strings, status literals, and log-event names may be defined. Required contents:

```python
# ── Invocation status ─────────────────────────────────────────────────────────
STATUS_SUCCESS = "success"
STATUS_ERROR = "error"
STATUS_TIMEOUT = "timeout"
STATUS_INTERRUPTED = "interrupted"

# ── Stream event types ────────────────────────────────────────────────────────
STREAM_EVENT_TOKEN = "token"
STREAM_EVENT_TOOL_CALL_START = "tool_call_start"
STREAM_EVENT_TOOL_CALL_END = "tool_call_end"
STREAM_EVENT_SKILL_LOAD = "skill_load"
STREAM_EVENT_AGENT_STEP = "agent_step"
STREAM_EVENT_WORKFLOW_START = "workflow_start"
STREAM_EVENT_WORKFLOW_NODE_START = "workflow_node_start"
STREAM_EVENT_WORKFLOW_NODE_END = "workflow_node_end"
STREAM_EVENT_WORKFLOW_END = "workflow_end"
STREAM_EVENT_SUPERVISOR_DECISION = "supervisor_decision"
STREAM_EVENT_DONE = "done"
STREAM_EVENT_ERROR = "error"

# ── create_agent() streaming contract (§18) — BaseAgent.astream()'s prescribed,
#    default path: agent.stream_events({"messages": [...]}, version=STREAM_EVENTS_VERSION) ──
STREAM_EVENTS_VERSION = "v3"

# ── LangGraph-native streaming escape hatch (§18) — only for direct, low-level
#    graph.astream(stream_mode=STREAM_MODE, version=STREAM_VERSION) calls that
#    bypass stream_events() entirely; NOT BaseAgent.astream()'s default anymore ──
STREAM_MODE = "updates"
STREAM_VERSION = "v2"
LANGGRAPH_THREAD_ID_KEY = "thread_id"
LANGGRAPH_CONFIGURABLE_KEY = "configurable"

# ── LLM providers ─────────────────────────────────────────────────────────────
LLM_PROVIDER_ANTHROPIC = "anthropic"
LLM_PROVIDER_OPENAI = "openai"
LLM_PROVIDER_AZURE_OPENAI = "azure_openai"
LLM_PROVIDER_AWS_BEDROCK = "aws_bedrock"
LLM_PROVIDER_GCP_VERTEX_AI = "gcp_vertex_ai"
LLM_PROVIDER_OLLAMA = "ollama_self_hosted"
LLM_PROVIDER_LITELLM_ROUTER = "litellm_router"
VALID_LLM_PROVIDERS: frozenset[str] = frozenset([
    LLM_PROVIDER_ANTHROPIC, LLM_PROVIDER_OPENAI, LLM_PROVIDER_AZURE_OPENAI,
    LLM_PROVIDER_AWS_BEDROCK, LLM_PROVIDER_GCP_VERTEX_AI, LLM_PROVIDER_OLLAMA,
    LLM_PROVIDER_LITELLM_ROUTER,
])

# ── Secrets providers ─────────────────────────────────────────────────────────
SECRETS_PROVIDER_AZURE_KEYVAULT = "azure_keyvault"
SECRETS_PROVIDER_AWS_SECRETS_MANAGER = "aws_secrets_manager"
SECRETS_PROVIDER_GCP_SECRET_MANAGER = "gcp_secret_manager"
SECRETS_PROVIDER_HASHICORP_VAULT = "hashicorp_vault"

# ── Object storage providers ──────────────────────────────────────────────────
OBJECT_STORAGE_AZURE_BLOB = "azure_blob"
OBJECT_STORAGE_AWS_S3 = "aws_s3"
OBJECT_STORAGE_GCP_CLOUD_STORAGE = "gcp_cloud_storage"
OBJECT_STORAGE_MINIO = "minio"

# ── SKILL.md document source backends (§11) ──────────────────────────────────
SKILL_DOC_SOURCE_OBJECT_STORAGE = "object_storage"   # BaseBlobStorageProvider (§8) — the default
SKILL_DOC_SOURCE_URL = "url"                          # any HTTPS URL, cloud-agnostic fallback
SKILL_DOC_SOURCE_LOCAL_PATH = "local_path"            # filesystem path, local dev / air-gapped only
VALID_SKILL_DOC_SOURCES: frozenset[str] = frozenset(
    [SKILL_DOC_SOURCE_OBJECT_STORAGE, SKILL_DOC_SOURCE_URL, SKILL_DOC_SOURCE_LOCAL_PATH]
)

# ── Memory / checkpointer backends ───────────────────────────────────────────
MEMORY_BACKEND_MONGODB = "mongodb"
MEMORY_BACKEND_REDIS = "redis"
MEMORY_BACKEND_IN_MEMORY = "in_memory"

# ── Environments ──────────────────────────────────────────────────────────────
ENV_DEVELOPMENT = "development"
ENV_STAGING = "staging"
ENV_PRODUCTION = "production"
VALID_ENVIRONMENTS: frozenset[str] = frozenset([ENV_DEVELOPMENT, ENV_STAGING, ENV_PRODUCTION])

# ── Tool types (shared/tools/shared_tool_registry.py, §9) ────────────────────
TOOL_TYPE_LANGCHAIN = "langchain"    # native LangChain tools, not skill- or MCP-backed
TOOL_TYPE_MCP = "mcp"
TOOL_TYPE_WORKFLOW = "workflow"
TOOL_TYPE_SKILL = "skill"

# ── Skill constants ───────────────────────────────────────────────────────────
SKILL_TYPE_STATIC = "static"
SKILL_TYPE_DYNAMIC = "dynamic"

# ── Skill CRUD audit actions (§12) ────────────────────────────────────────────
SKILL_ACTION_CREATE = "skill.create"
SKILL_ACTION_UPDATE = "skill.update"
SKILL_ACTION_DELETE = "skill.delete"
SKILL_ACTION_ENABLE = "skill.enable"
SKILL_ACTION_DISABLE = "skill.disable"
SKILL_ACTION_ROLLBACK = "skill.rollback"

# ── Dynamic skill sandbox limits (§11, §12) ──────────────────────────────────
SKILL_TOOL_CODE_MAX_LENGTH = 4000
SKILL_TOOL_CODE_BLOCKED_IMPORTS: frozenset[str] = frozenset([
    "os", "sys", "subprocess", "socket", "shutil", "pathlib",
    "importlib", "ctypes", "pickle", "marshal",
])
SKILL_TOOL_CODE_BLOCKED_CALLS: frozenset[str] = frozenset(["eval", "exec", "__import__", "open"])

# ── Workflow / routing constants (§13, §15) ──────────────────────────────────
WORKFLOW_MODE_SEQUENTIAL = "sequential"
WORKFLOW_MODE_PARALLEL = "parallel"
WORKFLOW_MODE_SUPERVISOR_DECIDES = "supervisor_decides"
VALID_WORKFLOW_MODES: frozenset[str] = frozenset(
    [WORKFLOW_MODE_SEQUENTIAL, WORKFLOW_MODE_PARALLEL, WORKFLOW_MODE_SUPERVISOR_DECIDES]
)
ROUTING_STRATEGY_FORCED = "forced"       # SupervisorInput.selected_workflow set — bypasses the LLM
ROUTING_STRATEGY_ORDERED = "ordered"     # SupervisorInput.workflow_names given, run in that order
ROUTING_STRATEGY_ADAPTIVE = "adaptive"   # supervisor's LLM decides via tool-calling
ROUTING_STRATEGY_ALL = "all"             # run every registered, enabled workflow
VALID_ROUTING_STRATEGIES: frozenset[str] = frozenset(
    [ROUTING_STRATEGY_FORCED, ROUTING_STRATEGY_ORDERED, ROUTING_STRATEGY_ADAPTIVE, ROUTING_STRATEGY_ALL]
)

# ── Activity schema (§7) — generic, no external-framework naming ────────────
ACTIVITY_TYPE_MESSAGE = "message"
ACTIVITY_TYPE_TYPING = "typing"
ACTIVITY_TYPE_END_OF_CONVERSATION = "end_of_conversation"
CHANNEL_ROLE_USER = "user"
CHANNEL_ROLE_ASSISTANT = "assistant"
CHANNEL_ROLE_SYSTEM = "system"

# ── Example domain — DELETE this block once you've replaced the example agents/workflow with your own (§4) ──
AGENT_EXAMPLE_RESEARCH = "example_research"
AGENT_EXAMPLE_WRITER = "example_writer"
AGENT_SUPERVISOR = "supervisor"
WORKFLOW_EXAMPLE = "example_workflow"
NODE_EXAMPLE_RESEARCH = "example_research_node"
NODE_EXAMPLE_WRITER = "example_writer_node"
NODE_AGGREGATOR = "aggregator_node"
VALID_AGENT_NAMES: frozenset[str] = frozenset(
    [AGENT_EXAMPLE_RESEARCH, AGENT_EXAMPLE_WRITER, AGENT_SUPERVISOR]
)  # extend as you add agents
SKILL_WEB_SEARCH = "web_search"
SKILL_DRAFT_SUMMARY = "draft_summary"

# ── Prompt fragment keys (PromptConfig fields, §6, §19) ──────────────────────
PROMPT_KEY_BASE = "base"
PROMPT_KEY_CONSTRAINTS = "constraints"
PROMPT_KEY_OUTPUT_CONTRACT = "output_contract"
PROMPT_KEY_TOOLS_INTRO = "tools_intro"
PROMPT_KEY_CONTEXT_PREAMBLE = "context_preamble"
PROMPT_KEY_FALLBACK = "fallback_instructions"
PROMPT_KEY_ROUTING = "routing_instructions"
VALID_PROMPT_KEYS: frozenset[str] = frozenset([
    PROMPT_KEY_BASE, PROMPT_KEY_CONSTRAINTS, PROMPT_KEY_OUTPUT_CONTRACT, PROMPT_KEY_TOOLS_INTRO,
    PROMPT_KEY_CONTEXT_PREAMBLE, PROMPT_KEY_FALLBACK, PROMPT_KEY_ROUTING,
])

# ── Audit log field keys (AuditLogDocument.metadata / invocation fields, §6) ─
AUDIT_TRACE_ID = "trace_id"
AUDIT_THREAD_ID = "thread_id"
AUDIT_AGENT_NAME = "agent_name"
AUDIT_SKILL_NAMES_CALLED = "skill_names_called"
AUDIT_TOOL_CALLS_MADE = "tool_calls_made"
AUDIT_DURATION_MS = "duration_ms"
AUDIT_STATUS = "status"
AUDIT_TOTAL_TOKENS = "total_tokens"
AUDIT_SKILLS_LOADED = "skills_loaded"

# ── Error message templates ──────────────────────────────────────────────────
ERR_AGENT_NOT_BUILT = "Agent '{agent_name}' invoked before build() was called."
ERR_WORKFLOW_NOT_BUILT = "Workflow '{name}' invoked before build() was called."
ERR_LLM_PROVIDER_UNKNOWN = "Unknown LLM provider '{provider}'. Valid: {valid}"
ERR_MCP_SERVER_NOT_FOUND = "MCP server '{key}' not found in registry."
ERR_MCP_CLIENT_INIT = "Failed to initialize MCP client for agent '{agent}': {error}"
ERR_SKILL_COMPILE = "Skill '{name}' failed to compile: {error}"
ERR_SKILL_SECURITY = "Skill '{name}' failed sandbox execution: {error}"
ERR_SKILL_NOT_FOUND = "Skill '{name}' not found for agent '{agent}'."
ERR_SKILL_NOT_ENABLED = "Skill '{name}' is disabled for agent '{agent}'."
ERR_SKILL_IS_BUILTIN = "Skill '{name}' is a builtin and cannot be hard-deleted; disable it instead."
ERR_SKILL_VERSION_NOT_FOUND = "Skill '{name}' has no version {version} to roll back to."
ERR_SKILL_DUPLICATE = "Skill '{name}' already exists for agent '{agent}'."
ERR_SKILL_DOC_LOAD_FAILED = "Failed to load SKILL.md for '{name}' from {source}: {error}"
ERR_SKILL_DOC_VALIDATION = "SKILL.md frontmatter for '{name}' is invalid: {error}"
ERR_SKILL_TOOL_CODE_TOO_LONG = "tool_code for skill '{name}' exceeds {max_length} characters."
ERR_SKILL_TOOL_CODE_BLOCKED = "tool_code for skill '{name}' uses a blocked import or call: '{token}'."
ERR_WORKFLOW_DUPLICATE = "Workflow '{name}' is already registered."
ERR_WORKFLOW_NOT_FOUND = "Workflow '{name}' not found in registry."
ERR_WORKFLOW_DELETE_BUILTIN = "Workflow '{name}' is a builtin and cannot be deleted; disable it instead."
ERR_WORKFLOW_NODE_FAILED = "Workflow '{workflow}' node '{node}' failed: {error}"
ERR_TOOL_DUPLICATE = "Tool '{name}' is already registered in SharedToolRegistry."
ERR_TOOL_NOT_FOUND = "Tool '{name}' not found in SharedToolRegistry."
ERR_PROMPT_FRAGMENT_NOT_FOUND = "Prompt fragment '{key}' not found for agent '{agent}'."
ERR_SECRETS_LOAD = "Failed to load secret '{secret}' from {provider}: {error}"
ERR_SECRETS_CACHE = "Secret '{secret}' was not loaded at startup."
ERR_SECRETS_CONFIG_REQUIRED = "Secrets provider configuration is required in every environment. No bypass exists."
ERR_CHECKPOINTER_INIT = "Failed to initialize checkpointer: {error}"
ERR_LITELLM_ROUTER_UNREACHABLE = "LiteLLM proxy at '{url}' did not respond: {error}"
ERR_WORKFLOW_MODE_INVALID = "workflow_mode '{mode}' invalid. Valid: {valid}"
ERR_AGENT_CONFIG_NOT_FOUND = "AgentConfigDocument not found for agent_name '{agent_name}'; seed it first (§25)."
ERR_STRUCTURED_OUTPUT_PARSE = "Agent '{agent_name}' response did not conform to its declared result model: {error}"
ERR_AGENT_INVOCATION_TIMEOUT = "Agent '{agent_name}' invocation exceeded invocation_timeout_seconds={timeout}."
ERR_SUPERVISOR_NO_WORKFLOWS = "SupervisorAgent has no registered, enabled workflows to route to."
ERR_SEED_MISSING_REQUIRED_FIELD = "Cannot seed '{collection}' document '{key}': required field '{field}' has no default and was not provided."

# ── Log event names (structlog event= values) ────────────────────────────────
LOG_AGENT_BUILD_START = "agent.build.start"
LOG_AGENT_BUILD_COMPLETE = "agent.build.complete"
LOG_AGENT_INVOKE_START = "agent.invoke.start"
LOG_AGENT_INVOKE_COMPLETE = "agent.invoke.complete"
LOG_AGENT_STREAM_START = "agent.stream.start"
LOG_AGENT_STREAM_COMPLETE = "agent.stream.complete"
LOG_WORKFLOW_BUILD_START = "workflow.build.start"
LOG_WORKFLOW_BUILD_COMPLETE = "workflow.build.complete"
LOG_WORKFLOW_INVOKE_START = "workflow.invoke.start"
LOG_WORKFLOW_INVOKE_COMPLETE = "workflow.invoke.complete"
LOG_LLM_PROVIDER_INIT = "llm_provider.init"
LOG_MCP_CLIENT_INIT = "mcp_client.init"
LOG_MCP_CLIENT_INIT_FAILED = "mcp_client.init.failed"
LOG_TOOL_REGISTERED = "shared_tool_registry.registered"
LOG_SECRETS_LOAD = "secrets.load"
LOG_SECRETS_LOAD_FAILED = "secrets.load.failed"
LOG_CHECKPOINTER_INIT = "checkpointer.init"
LOG_LITELLM_ROUTER_CALL = "litellm_router.call"
LOG_SUPERVISOR_ROUTING_DECISION = "supervisor.routing_decision"
LOG_SKILL_LOAD = "skill.load"
LOG_SKILL_DOC_CACHE_HIT = "skill.doc.cache_hit"
LOG_SKILL_DOC_CACHE_MISS = "skill.doc.cache_miss"
LOG_SHARED_PROMPT_LOAD = "shared_prompt_store.load"
LOG_SHARED_PROMPT_HOT_RELOAD = "shared_prompt_store.hot_reload"
LOG_SEED_START = "seeder.start"
LOG_SEED_COMPLETE = "seeder.complete"
LOG_SEED_SKIPPED_EXISTING = "seeder.skipped_existing"

# ── UI/prompt labels ──────────────────────────────────────────────────────────
LABEL_LOAD_SKILL_TOOL = "load_skill"
LABEL_LOAD_SKILL_DESCRIPTION = "Load the full documentation for a named skill."
LABEL_SKILLS_SECTION_HEADER = "## Available Skills"
LABEL_SKILLS_LOAD_HINT = "Call load_skill(name) to load full instructions for any skill above."
LABEL_WORKFLOW_TOOL_PREFIX = "run_workflow_"
LABEL_WORKFLOW_PARALLEL_NOTE = "This workflow's nodes may run concurrently; do not assume ordering in aggregated output."
LABEL_WORKFLOW_SEQUENTIAL_NOTE = "This workflow's nodes run strictly in order; each node may rely on the previous node's output."
```

## §6. MongoDB Collections

Six Beanie document models, initialized via `init_beanie(document_models=[...])` in `shared/db/beanie_init.py::init_beanie_db()`. Client construction uses `pymongo.AsyncMongoClient` (not `motor.AsyncIOMotorClient`), database selected by **attribute access**: `getattr(client, settings.MONGODB_DB_NAME)` — not `client["db_name"]`.

**This is independent of the `CHECKPOINTER` setting (§4, §17).** Even when `CHECKPOINTER=redis` or `CHECKPOINTER=in_memory` is active, MongoDB remains a hard dependency for all six collections below — only the LangGraph *thread checkpoint* storage moves elsewhere.

### Full Collection List

| Collection (`Settings.name`) | Document class | Purpose | Written by | Read by |
|---|---|---|---|---|
| `agent_configs` | `AgentConfigDocument` | Per-agent LLM/memory/prompt/observability/MCP configuration | `SeederService` (§25), admin tooling | `factory.py` at agent build time |
| `skills` | `SkillDocument` | Static+dynamic skill catalog, one doc per skill | `SeederService` (§25), `SkillRepository` CRUD (§12) | `SkillRegistry.load()` |
| `skill_versions` | `SkillVersionDocument` | Immutable version snapshots of `SkillDocument`, one per change | `SkillRepository.update()`/`.delete()` (auto-snapshot before mutation) | `SkillRepository.rollback_to_version()`, `.list_versions()` |
| `workflows` | `WorkflowDocument` | Registered workflow metadata | `SeederService` (§25), `WorkflowRegistry.register()` | Admin tooling, `SupervisorAgent` (via `WorkflowRepository`) |
| `audit_logs` | `AuditLogDocument` | Two write paths in one collection: (a) an invocation-audit record per `BaseAgent`/`BaseWorkflow` call, and (b) a CRUD-audit record per skill/config/workflow mutation — see field notes below | `BaseAgent.invoke()`/`BaseWorkflow.invoke()` (path a); `SkillRepository`, config/workflow repositories (path b) | Compliance/debugging tooling |
| `traces` | `TraceDocument` | Persisted mirror of `TraceEvent`, when `MONGO_TRACES_ENABLED` | `CompositeTracer` (fire-and-forget, §20) | Debugging, `--demo observability` |
| `langgraph_checkpoints` | *(not a Beanie document — owned by `langgraph-checkpoint-mongodb`)* | LangGraph thread checkpoint state (messages, graph position) for the `checkpointer=mongodb` backend | `MongoDBSaver` internally, on every graph step | `MongoDBSaver` internally, on every graph resume |

### `AgentConfigDocument`

```python
class LLMConfig(BaseModel):
    provider: str = LLM_PROVIDER_AZURE_OPENAI
    model: str = ""
    temperature: float = 0.0
    max_tokens: int = 4096
    top_p: float | None = None
    streaming: bool = True
    timeout_seconds: int = 120
    max_retries: int = 3
    azure_deployment: str = ""
    azure_endpoint: str | None = None
    azure_api_version: str | None = None

    def as_model_string(self) -> str:
        """
        Returns the LangChain "provider:model" identifier consumed directly by
        create_agent(model=...) (§10) — e.g. "azure_openai:{azure_deployment}",
        "anthropic:{model}", "openai:{model}". Preferred over passing a
        pre-built BaseChatModel instance when create_agent's own provider
        inference is sufficient; LLMProviderFactory.build() remains available
        for agents that need direct BaseChatModel access outside the graph
        (e.g. one-off calls in main.py demo scenarios, §27).
        """

class MemoryConfig(BaseModel):
    backend: str = MEMORY_BACKEND_MONGODB
    ttl_seconds: int = 3600
    max_messages_per_thread: int = 100
    checkpoints_collection: str = "langgraph_checkpoints"

class SkillFeatureFlag(BaseModel):
    skill_name: str
    enabled: bool
    override_timeout_seconds: int | None = None
    override_max_retries: int | None = None
    override_requires_confirmation: bool | None = None

class ObservabilityConfig(BaseModel):
    langfuse_enabled: bool = True
    langfuse_trace_level: str = "full"
    appinsights_enabled: bool = True
    appinsights_trace_level: str = "summary"
    mongo_traces_enabled: bool = True
    emit_phi_fields: bool = False
    async_emission: bool = True

class MCPConfig(BaseModel):
    enabled: bool = True
    server_timeout_seconds: int = 30
    connection_retries: int = 3
    server_overrides: dict[str, str] = {}

class PromptConfig(BaseModel):
    base: str
    constraints: str = ""
    output_contract: str = ""
    tools_intro: str = ""
    context_preamble: str = ""
    fallback_instructions: str = ""
    routing_instructions: str = ""
    # Field names correspond 1:1 with the PROMPT_KEY_* constants (§5) — SharedPromptStore's
    # get_fragment()/update_fragment() (§19) index into this model by those keys via getattr/setattr.

class AgentConfigDocument(Document):
    agent_name: Annotated[str, Indexed(unique=True)]
    display_name: str
    description: str
    version: str = "1.0.0"
    graph_recursion_limit: int = 25
    interrupt_before_tools: list[str] = []
    interrupt_after_tools: list[str] = []
    llm: LLMConfig = Field(default_factory=LLMConfig)
    memory: MemoryConfig = Field(default_factory=MemoryConfig)
    prompt: PromptConfig = Field(default_factory=PromptConfig)
    skill_flags: list[SkillFeatureFlag] = []
    observability: ObservabilityConfig = Field(default_factory=ObservabilityConfig)
    mcp: MCPConfig = Field(default_factory=MCPConfig)
    max_concurrent_invocations: int = 10
    invocation_timeout_seconds: int = 180
    is_active: bool = True
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

    class Settings:
        name = "agent_configs"
        indexes = [
            IndexModel([("agent_name", ASCENDING)], unique=True),
            IndexModel([("is_active", ASCENDING)]),
            IndexModel([("updated_at", DESCENDING)]),
        ]
```

**Switching an agent's LLM provider or model in a live deployment** is a MongoDB write, not a code change or redeploy: update the relevant `AgentConfigDocument.llm` subfields (e.g. `provider`, `model`, `azure_deployment`) directly, then either restart the process (simplest) or call the agent's `reload_skills()`-adjacent config-reload path if/when the team adds one — this boilerplate ships the config-in-Mongo mechanism and the `as_model_string()` consumption pattern; a zero-downtime hot-swap of a *running* compiled graph's model is intentionally out of scope (LangGraph's `create_agent()` output is immutable once compiled) and should be treated as a process-restart operation.

### `SkillDocument`

```python
class SkillDocument(Document):
    name: Annotated[str, Indexed(unique=True)]
    display_name: str
    agent_name: Annotated[str, Indexed()]
    category: str = ""
    tool_description: str
    tool_code: str | None = None          # RestrictedPython source; None -> no-op tool (§11). Max SKILL_TOOL_CODE_MAX_LENGTH chars.
    skill_type: str = SKILL_TYPE_DYNAMIC   # SKILL_TYPE_STATIC skills are never persisted here
    is_builtin: bool = False               # builtins are excluded from SkillRegistry's DB fetch (§11)
    enabled: bool = True
    version: int = 1                       # incremented on every SkillRepository.update()
    doc_source: str = SKILL_DOC_SOURCE_OBJECT_STORAGE   # one of SKILL_DOC_SOURCE_* (§5, §11)
    doc_container: str | None = None       # object storage container, when doc_source=object_storage
    doc_blob_path: str | None = None       # object storage path, when doc_source=object_storage
    doc_url: str | None = None             # HTTPS URL, when doc_source=url
    local_doc_path: str | None = None      # filesystem path, when doc_source=local_path (local dev only)
    doc_cache_ttl_seconds: int = 300
    mcp_server_keys: list[str] = []        # MCP server keys this skill's tool_code is allowed to reference; validated against MCPServerRegistry at load time
    has_mcp_tools: bool = False
    output_format: str = "text"            # "text" | "json" — informs how DynamicSkill.get_content() post-processes the loaded doc
    parallel_safe: bool = True             # false = this skill's tool must not be invoked concurrently with itself in the same thread
    tags: list[str] = []
    requires_confirmation: bool = False
    timeout_seconds: int = 30
    max_retries: int = 2
    created_by: str | None = None
    updated_by: str | None = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

    class Settings:
        name = "skills"
        indexes = [
            IndexModel([("name", ASCENDING)], unique=True),
            IndexModel([("agent_name", ASCENDING)]),
            IndexModel([("enabled", ASCENDING)]),
            IndexModel([("is_builtin", ASCENDING)]),
            IndexModel([("category", ASCENDING)]),
        ]
```

### `SkillVersionDocument`

```python
class SkillVersionDocument(Document):
    skill_id: Annotated[str, Indexed()]     # SkillDocument._id, stringified — the stable identity across renames
    skill_name: Annotated[str, Indexed()]   # denormalized for readability/queries; not the identity key
    version: int
    snapshot: dict[str, Any]         # full SkillDocument field dump at the time of this version
    change_summary: str | None = None
    changed_by: str | None = None
    changed_at: datetime = Field(default_factory=datetime.utcnow)

    class Settings:
        name = "skill_versions"
        indexes = [
            IndexModel([("skill_id", ASCENDING), ("version", DESCENDING)], unique=True),
            IndexModel([("skill_name", ASCENDING)]),
            IndexModel([("changed_at", DESCENDING)]),
        ]
```

*(Note: `skill_id` is the canonical reference used by `list_versions()`/`rollback_to_version()` in §12 — indexing by the stable Mongo `_id` rather than by `skill_name` means a rename doesn't orphan version history. `skill_name` is retained alongside it purely for human-readable queries/debugging.)*

### `WorkflowDocument`

```python
class WorkflowNodeConfig(BaseModel):
    node_name: str
    agent_name: str
    enabled: bool = True
    timeout_seconds: int = 60
    retry_on_failure: bool = False
    max_retries: int = 1

class WorkflowDocument(Document):
    workflow_name: Annotated[str, Indexed(unique=True)]
    display_name: str
    description: str
    enabled: bool = True
    is_builtin: bool = False                  # builtins can only be disabled, never deleted — mirrors SkillDocument's rule
    agent_names: list[str] = []                # which agents this workflow composes
    nodes: list[WorkflowNodeConfig] = []        # per-node overrides; node_order below governs execution order
    node_order: list[str] = []                  # ordered list of node_name values for sequential/default execution
    conditional_edges: list[dict[str, Any]] = []  # optional: [{"from_node": ..., "condition_key": ..., "to_node": ...}, ...]
    can_run_parallel: bool = False              # true if node_order's nodes have no inter-dependencies
    default_mode: str = WORKFLOW_MODE_SEQUENTIAL
    llm_override: LLMConfig | None = None       # optional workflow-level LLM override applied to all composed agents
    tool_name: str = ""              # f"{LABEL_WORKFLOW_TOOL_PREFIX}{workflow_name}"
    tags: list[str] = []
    version: str = "1.0.0"
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

    class Settings:
        name = "workflows"
        indexes = [
            IndexModel([("workflow_name", ASCENDING)], unique=True),
            IndexModel([("enabled", ASCENDING)]),
            IndexModel([("is_builtin", ASCENDING)]),
        ]
```

### `AuditLogDocument`

This single collection serves two distinct write paths — both documented here rather than split into two collections, since both are "who did what, when" records and share the same query/retention needs:

```python
class AuditLogDocument(Document):
    # ── Path (a): invocation audit — written by BaseAgent.invoke()/BaseWorkflow.invoke() on EVERY call ──
    invocation_id: str | None = None
    trace_id: str | None = None
    thread_id: str | None = None
    agent_name: str | None = None
    request_type: str | None = None     # "invoke" | "astream"
    skill_names_called: list[str] = []
    tool_calls_made: int = 0
    messages_count: int = 0
    status: str | None = None           # one of STATUS_* (§5)
    error_type: str | None = None
    error_message: str | None = None
    duration_ms: int | None = None
    agent_version: str | None = None    # AgentConfigDocument.version at invocation time
    package_version: str | None = None  # Settings.PACKAGE_VERSION
    llm_model: str | None = None
    environment: str | None = None      # one of ENV_* (§5)

    # ── Path (b): CRUD audit — written by SkillRepository / config / workflow repositories on every mutation ──
    actor: str | None = None            # user id, service principal, or "system"
    action: str | None = None           # one of the SKILL_ACTION_* constants, or an equivalent for configs/workflows
    resource_type: str | None = None    # "skill" | "agent_config" | "workflow"
    resource_id: str | None = None
    before: dict[str, Any] | None = None
    after: dict[str, Any] | None = None

    metadata: dict[str, Any] = {}
    created_at: datetime = Field(default_factory=datetime.utcnow)

    class Settings:
        name = "audit_logs"
        indexes = [
            IndexModel([("action", ASCENDING)]),
            IndexModel([("resource_type", ASCENDING), ("resource_id", ASCENDING)]),
            IndexModel([("created_at", DESCENDING)]),
            IndexModel([("trace_id", ASCENDING)]),
            IndexModel([("thread_id", ASCENDING)]),
            IndexModel([("invocation_id", ASCENDING)]),
        ]
```

Every mutating `SkillRepository` call (§12) populates the path-(b) fields and leaves path-(a) fields `None`; every `BaseAgent`/`BaseWorkflow` invocation populates path-(a) fields and leaves path-(b) fields `None`. A query filtering on `resource_type != null` gets CRUD history; a query filtering on `agent_name != null and action == null` gets invocation history.

### `TraceDocument`

```python
class SkillCallRecord(BaseModel):
    skill_name: str
    tool_name: str
    input_tokens: int = 0
    output_tokens: int = 0
    duration_ms: int = 0
    status: str = STATUS_SUCCESS
    error: str | None = None
    doc_version: int | None = None   # SkillDocument.version at the time this call loaded its SKILL.md

class LLMCallRecord(BaseModel):
    model: str
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    duration_ms: int = 0
    finish_reason: str | None = None
    langfuse_generation_id: str | None = None

class TraceDocument(Document):
    trace_id: Annotated[str, Indexed()]
    thread_id: Annotated[str, Indexed()]
    agent_name: str
    event_type: str
    status: str
    error: str | None = None
    total_tokens: int = 0
    duration_ms: int = 0
    graph_steps: int = 0
    skill_call_records: list[SkillCallRecord] = []
    llm_call_records: list[LLMCallRecord] = []
    metadata: dict[str, Any] = {}
    started_at: datetime
    completed_at: datetime | None = None

    class Settings:
        name = "traces"
        indexes = [
            IndexModel([("trace_id", ASCENDING)], unique=True),
            IndexModel([("thread_id", ASCENDING)]),
            IndexModel([("started_at", DESCENDING)]),
            IndexModel([("agent_name", ASCENDING), ("status", ASCENDING)]),
        ]
```

## §7. Canonical I/O Schemas

`shared/models/pydantic_io.py`:

```python
class AgentInput(BaseModel):
    messages: list[dict[str, Any]]
    thread_id: str = Field(default_factory=lambda: str(uuid7()))
    trace_id: str = Field(default_factory=lambda: str(uuid7()))
    context: dict[str, Any] = Field(default_factory=dict)
    metadata: dict[str, Any] = Field(default_factory=dict)
    model_config = ConfigDict(extra="allow")

    def validated_payload(self, input_schema: type[BaseModel] | None) -> BaseModel | None:
        """
        Optional strict-validation hook (§10). If the calling agent declares an
        `input_schema` (a Pydantic model describing the *shape it actually expects*,
        distinct from this envelope's generic `context`/`metadata` dicts), this
        validates `self.context` against it and returns the parsed model, raising
        the model's own ValidationError on mismatch. Returns None when
        input_schema is None — the common case, and the only behavior every
        existing agent/workflow that doesn't opt in ever sees. This method never
        mutates AgentInput itself; it is a read-only strictness layer callers may
        choose to invoke before build()/invoke(), not a new required field.
        """

    @classmethod
    def from_activity(cls, activity: "Activity", thread_id: str | None = None) -> "AgentInput":
        """Inbound Activity -> AgentInput. thread_id defaults to activity.conversation.id."""

    @classmethod
    def from_prior_outputs(
        cls,
        *prior_outputs: "AgentOutput",
        request_id: str | None = None,
        extra_context: dict[str, Any] | None = None,
        **kwargs: Any,
    ) -> "AgentInput":
        """
        Generic, reusable constructor for building the input to one agent/node from one or
        more PRECEDING agents' AgentOutput — the extensible handoff pattern any workflow node
        (§13) or future aggregator agent can use instead of hand-rolling context dicts inline.

        Builds `context["prior_results"] = {output.agent_name: output.result.model_dump() for
        output in prior_outputs}`, merges `extra_context`, carries forward `thread_id`/`trace_id`
        from the first prior_output if not explicitly overridden via kwargs, and synthesizes a
        `messages` entry summarizing what happened upstream if the caller doesn't supply its own.
        This is a base-class method (not tied to any specific agent pair) so it is available to
        any future agent without modifying AgentInput itself — see §13 for a concrete, wired
        usage in ExampleWriterAgent's node function.
        """

class SupervisorInput(AgentInput):
    """Input envelope for SupervisorAgent with workflow routing parameters (§15)."""
    workflow_names: list[str] = Field(default=[], description="Ordered list of workflow names. Empty = supervisor decides.")
    selected_workflow: str | None = Field(default=None, description="Force exactly one workflow. Bypasses the LLM. Highest priority.")
    workflow_mode: str = Field(default=WORKFLOW_MODE_SUPERVISOR_DECIDES)
    prior_outputs: dict[str, dict] = Field(default_factory=dict, description="Carry-forward context from prior invocations.")

    @model_validator(mode="after")
    def validate_workflow_mode(self) -> "SupervisorInput":
        if self.workflow_mode not in VALID_WORKFLOW_MODES:
            raise ValueError(ERR_WORKFLOW_MODE_INVALID.format(mode=self.workflow_mode, valid=VALID_WORKFLOW_MODES))
        return self

class AgentOutput(BaseModel):
    trace_id: str
    thread_id: str
    agent_name: str
    status: str
    error: str | None = None
    messages: list[dict[str, Any]]
    result: "AgentResult | None" = None
    structured_response: BaseModel | None = None
    skills_injected: list[str] = []
    skills_loaded: list[str] = []
    total_prompt_tokens: int = 0
    total_completion_tokens: int = 0
    total_tokens: int = 0
    duration_ms: int = 0
    started_at: datetime
    completed_at: datetime
    langfuse_trace_id: str | None = None
    appinsights_operation_id: str | None = None
    model_config = ConfigDict(extra="forbid", arbitrary_types_allowed=True)

    def to_activity(self, watermark: str) -> "Activity":
        """Full result -> one 'message' Activity. Used by REST send/poll and webhook delivery."""

class AgentStreamChunk(BaseModel):
    trace_id: str
    thread_id: str
    agent_name: str
    sequence: int
    event_type: str
    step_name: str | None = None
    content_delta: str | None = None
    tool_name: str | None = None
    tool_input: dict | None = None
    tool_output: str | None = None
    skill_name: str | None = None
    step_messages: list[dict[str, Any]] = []
    workflow_name: str | None = None
    node_name: str | None = None
    supervisor_decision: dict | None = None
    total_tokens: int = 0
    final_output: AgentOutput | None = None

    def to_activity(self) -> "Activity":
        """
        STREAM_EVENT_TOKEN/STREAM_EVENT_AGENT_STEP -> 'typing' Activity, content_delta in channel_data.
        STREAM_EVENT_DONE -> delegates to self.final_output.to_activity(...) for the terminal 'message' Activity.
        """
```

**Reconciling structured input/output with the canonical envelope.** `create_agent()` supports strict, schema-validated input and output independently of this repo's own generic wire envelope, and both hooks are deliberately additive, opt-in layers on top of `AgentInput`/`AgentOutput` rather than replacements for them — every existing agent, workflow, and consumer that only ever deals in the generic envelope keeps working unmodified:

- **Input side.** `AgentInput.messages`/`context`/`metadata` remain the one wire shape every transport (`Activity`, §7) and every workflow handoff (`from_prior_outputs()`, above) produces and consumes — that shape never becomes agent-specific. An individual `BaseAgent` subclass may additionally declare an `_input_schema() -> type[BaseModel] | None` (default `None`, §10) describing the strict shape it expects *within* `context`; `AgentInput.validated_payload(input_schema)` (above) is the opt-in call site a caller or `BaseAgent.invoke()` uses to enforce it before the compiled graph is entered. This is validation layered on top of the envelope, not a second envelope — a workflow node building `AgentInput.from_prior_outputs()` never needs to know or care whether the downstream agent happens to also validate strictly.
- **Output side.** `AgentOutput.result: AgentResult | None` (the existing discriminated union below) remains the primary, always-populated structured result every consumer already reads. `AgentOutput.structured_response: BaseModel | None` (new field, above) is populated **only** when the agent's `_result_model()` (§10) is passed to `create_agent(response_format=...)` and the compiled graph actually returns one — `BaseAgent.invoke()` reads it straight out of `result["structured_response"]` (LangChain's own contract) and assigns it verbatim to this field, in addition to (not instead of) building the existing `AgentResult` union member from the same data. In practice these two fields carry the same information for every agent in this repo, since `_result_model()` already is the Pydantic model registered in the `AgentResult` union (§7) — `structured_response` exists so a consumer that wants the exact model `create_agent()` produced, with no repo-specific union-discriminator wrapping, has a direct, unambiguous field to read, without forcing every other consumer to change how it reads `result`.

Result models (discriminated union), one per agent plus the workflow/supervisor aggregates:

```python
class ExampleResearchResult(BaseModel):
    agent_name: Literal["example_research"] = "example_research"
    summary: str
    findings: list[str] = []
    sources: list[str] = []

class ExampleWriterResult(BaseModel):
    agent_name: Literal["example_writer"] = "example_writer"
    draft: str
    word_count: int = 0

class WorkflowExecutionRecord(BaseModel):
    workflow_name: str
    status: str
    output: dict | None = None
    error: str | None = None
    duration_ms: int = 0

class WorkflowResult(BaseModel):
    agent_name: Literal["workflow"] = "workflow"
    workflow_name: str
    agent_results: dict[str, "AgentResult | None"] = {}   # keyed by agent_name — generalized, not fixed per domain
    node_statuses: dict[str, str] = {}
    node_errors: dict[str, str] = {}

class SupervisorResult(BaseModel):
    agent_name: Literal["supervisor"] = "supervisor"
    routing_strategy: str            # one of the ROUTING_STRATEGY_* constants
    workflows_selected: list[str]
    workflow_mode: str
    workflow_executions: list[WorkflowExecutionRecord]
    final_summary: str | None = None
    routing_rationale: str

AgentResult = Annotated[
    ExampleResearchResult | ExampleWriterResult | SupervisorResult | WorkflowResult,
    Field(discriminator="agent_name"),
]
```

When adding a new agent, add its result model to this union in the same change that adds the agent (§24: the union is the one place that must change, everything else is additive).

**Aligned with the shared Activity contract.** `shared/models/activity.py` — owned here, imported by `fastapi-boilerplate` and not redefined there:

```python
class ChannelAccount(BaseModel):
    id: str
    name: str | None = None
    role: str | None = None   # CHANNEL_ROLE_USER / CHANNEL_ROLE_ASSISTANT / CHANNEL_ROLE_SYSTEM

class ConversationAccount(ChannelAccount):
    is_group: bool = False
    conversation_type: str | None = None
    tenant_id: str | None = None

class Attachment(BaseModel):
    content_type: str
    content_url: str | None = None
    content: dict[str, Any] | None = None
    name: str | None = None
    thumbnail_url: str | None = None

class Activity(BaseModel):
    """Canonical envelope for one message or event crossing any transport boundary."""
    type: str = ACTIVITY_TYPE_MESSAGE
    id: str
    timestamp: datetime
    from_: ChannelAccount = Field(alias="from")
    conversation: ConversationAccount
    text: str | None = None
    attachments: list[Attachment] = []
    entities: list[dict[str, Any]] = []
    channel_data: dict[str, Any] = {}
    value: dict[str, Any] | None = None
    name: str | None = None
    reply_to_id: str | None = None
    suggested_actions: dict[str, Any] | None = None
    model_config = ConfigDict(populate_by_name=True)

class ActivitySet(BaseModel):
    activities: list[Activity]
    watermark: str
```

Practical effect: `fastapi-boilerplate` never redefines `Activity`/`ActivitySet` — it imports them from this package and calls `AgentInput.from_activity()` / `AgentOutput.to_activity()` / `AgentStreamChunk.to_activity()` directly, for REST send, REST poll, SSE, WebSocket, and webhook delivery alike. One schema, one owner, no drift between the two repos.

## §8. Shared Infrastructure Layer

**`LLMProviderFactory`** (`shared/llm/llm_provider_factory.py`) — `__init__(self, settings: Settings)`; `build(self, config: LLMConfig) -> BaseChatModel` is a thin wrapper around LangChain's own `init_chat_model("<provider>:<model>", **provider_kwargs)`, not a hand-rolled per-provider constructor call. `init_chat_model` is the one LangChain entry point used for **all six** providers precisely because it is the only one that both (a) accepts the same `"provider:model"` string `create_agent(model=...)` itself accepts, and (b) accepts arbitrary provider-specific kwargs (e.g. `azure_deployment=`) that a bare model string can't express — so this repo standardizes on it as the single construction path rather than mixing `init_chat_model` for some providers and direct `ChatXxx(...)` constructors for others:

```python
from langchain.chat_models import init_chat_model

def build(self, config: LLMConfig) -> BaseChatModel:
    provider_kwargs = self._provider_kwargs(config)   # per-provider extra constructor args, below
    return init_chat_model(
        config.as_model_string(),                      # "provider:model", e.g. "anthropic:claude-sonnet-5"
        temperature=config.temperature,
        max_tokens=config.max_tokens,
        timeout=config.timeout_seconds,
        max_retries=config.max_retries,
        **provider_kwargs,
    )
```

| `config.provider` | `"provider:model"` prefix (verify exact string against installed LangChain at implementation time) | Extra `provider_kwargs` | Credential mechanism |
|---|---|---|---|
| `anthropic` | `anthropic:` | none beyond the shared kwargs above | `ANTHROPIC_API_KEY` (resolved via `resolve_secrets()`, §8 below) |
| `openai` | `openai:` | none beyond the shared kwargs above | `OPENAI_API_KEY` |
| `azure_openai` | `azure_openai:` | `azure_deployment=config.azure_deployment`, `azure_endpoint=config.azure_endpoint`, `api_version=config.azure_api_version` | `AZURE_OPENAI_API_KEY`, or Azure AD/Entra ID token auth via the same `DefaultAzureCredential` chain documented below, if the deployment is configured for it |
| `aws_bedrock` | `bedrock_converse:` or `aws_bedrock:` (verify against current `langchain-aws`/`init_chat_model` provider registry at implementation time) | `region_name=settings.AWS_REGION` | standard `boto3` default credential chain (below) |
| `gcp_vertex_ai` | `google_vertexai:` (verify against current `langchain-google-vertexai`/`init_chat_model` provider registry at implementation time) | `project=settings.GCP_PROJECT_ID`, `location=settings.GCP_VERTEX_LOCATION` | Application Default Credentials (below) |
| `ollama_self_hosted` | `ollama:` | `base_url=settings.OLLAMA_BASE_URL` | none — fully open source, self-hosted Ollama/vLLM endpoint |
| `litellm_router` | not routed through `init_chat_model` at all — see below | n/a | `LITELLM_PROXY_API_KEY` |

**This table's exact provider-prefix strings and required kwargs are a fast-moving LangChain/`init_chat_model` surface — verify them against the installed `langchain`/`langchain-<provider>` package versions at implementation time**, the same explicit "verify at implementation time" posture this spec already takes with LiteLLM Proxy's router config (below) and with the exact LangGraph MongoDB checkpoint saver class name (§17). Do not assume the prefixes above are stable across LangChain minor versions.

**`resolve_secrets()` must export API-key-shaped secrets to `os.environ`, not only to `Settings` fields — this is a hard requirement, not an implementation detail left to interpretation.** The credential mechanism column above (`ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, `AZURE_OPENAI_API_KEY`, `LITELLM_PROXY_API_KEY`) is not satisfied merely by `Settings.anthropic_api_key` (etc.) holding the resolved value in memory: `init_chat_model`'s `anthropic`/`openai`/`azure_openai` branches construct their underlying client with **no `api_key=` kwarg passed at all** (§8's table above lists no such kwarg in `provider_kwargs` for those three providers, deliberately — this repo standardizes on letting each provider's own SDK read its credential the way that SDK expects), which means each of those SDKs falls back to reading the matching environment variable directly out of the OS process environment itself, exactly as it would for a bare pip-installed script with no `Settings`/pydantic layer involved at all. Concretely: `shared/config/startup.py::resolve_secrets(settings, provider)` (via `Settings.apply_secrets(provider)`, §21) must, for every secret name that maps to one of these SDK-read environment variables, call `os.environ[field_name] = resolved_value` in addition to setting the corresponding `Settings` attribute — both writes happen at the same point in `resolve_secrets()`, not as two separate mechanisms a caller has to remember to invoke. `Settings` attributes remain the source of truth this repo's OWN code reads (e.g. `LLMProviderFactory._provider_kwargs()`, `Settings.model_dump()` for logging/debugging); the `os.environ` export exists specifically, and only, because `init_chat_model`'s underlying provider clients read credentials that way and this repo has no way to intercept that read. Apply this to every field in this table with no `provider_kwargs` credential entry (`ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, `AZURE_OPENAI_API_KEY`) plus `LITELLM_PROXY_API_KEY` for the LiteLLM Proxy path below — `aws_bedrock`/`gcp_vertex_ai`/`ollama_self_hosted` are unaffected, since their credential mechanisms (`boto3`'s default chain, Application Default Credentials, no auth at all) were never `Settings`-field-shaped secrets to begin with.

`build_for_agent(self, config: AgentConfigDocument) -> BaseChatModel` is `self.build(config.llm)`. Raises `LLMProviderError(ERR_LLM_PROVIDER_UNKNOWN...)` on unknown provider. Unselected providers have their branch, import, and package removed entirely.

**Two ways `BaseAgent.build()` (§10) can hand a model to `create_agent()`:** (1) the preferred path — `config.llm.as_model_string()` (§6), a plain `"provider:model"` string, passed straight to `create_agent(model=...)` and letting `create_agent`'s own internal `init_chat_model` call construct the client with no provider-specific kwargs; or (2) a pre-built `BaseChatModel` from `LLMProviderFactory.build_for_agent(config)` (i.e. this repo's own explicit `init_chat_model(...)` call, above), needed whenever a provider requires constructor arguments a bare model string can't express (`azure_deployment`/`azure_endpoint` for `azure_openai`, `region_name` for `aws_bedrock`, `project`/`location` for `gcp_vertex_ai`, `base_url` for `ollama_self_hosted`). `BaseAgent.build()` tries (1) first and falls back to (2) when `config.llm.provider` is one of `{azure_openai, aws_bedrock, gcp_vertex_ai, ollama_self_hosted, litellm_router}` — every provider whose construction needs more than a bare model string.

**LiteLLM auto-routing** (`llm_routing: litellm_auto_router`): every agent is configured with `provider = LLM_PROVIDER_LITELLM_ROUTER`, and `LLMProviderFactory.build()` returns a `ChatOpenAI` instance pointed at a **LiteLLM Proxy** — a separate, open-source, self-hostable process, an external service the deployment environment provisions (like MongoDB or an MCP server):

```python
elif config.provider == LLM_PROVIDER_LITELLM_ROUTER:
    from langchain_openai import ChatOpenAI
    return ChatOpenAI(
        model="smart-router",
        base_url=self._settings.LITELLM_PROXY_BASE_URL,
        api_key=self._settings.LITELLM_PROXY_API_KEY,
        temperature=config.temperature,
        max_tokens=config.max_tokens,
        timeout=config.timeout_seconds,
        max_retries=config.max_retries,
    )
```

`litellm_config.yaml` ships at the repo root:

```yaml
model_list:
  - model_name: smart-router
    litellm_params:
      model: auto_router/complexity_router
      drop_params: true
      complexity_router_config:
        tiers:
          SIMPLE:    ["gpt-4o-mini", "claude-haiku-4-5"]
          MEDIUM:    gpt-4o
          COMPLEX:   claude-sonnet-5
          REASONING: gpt-5.5
        classifier_type: llm
        classifier_llm_config:
          model: claude-haiku-4-5-20251001
          timeout_ms: 2000
        keyword_tier_rules:
          - keywords: ["hi", "hello", "thanks"]
            tier: SIMPLE
          - keywords: ["kubernetes", "k8s", "istio"]
            tier: REASONING
        semantic_keyword_matching: true
        embedding_model: voyage-3-5
        match_threshold: 0.5
        custom_technical_keywords: [kafka, redis, postgresql, udp, dns]
        adaptive: true
        session_affinity: true
        session_affinity_ttl_seconds: 3600
      complexity_router_default_model: claude-sonnet-5
```

Treat the shipped tiers/classifier/keyword-rules as a starting point. Verify the exact `auto_router`/`complexity_router` config keys against current LiteLLM Proxy docs at implementation time (ships in v1.94.x per its own documentation; fast-moving feature).

**`shared/secrets/base_secrets_provider.py::BaseSecretsProvider(ABC)`** — `async def load_all(self, secret_names: list[str]) -> None`, `def get(self, secret_name: str) -> str` (raises on cache miss), `def get_optional(self, secret_name: str, default: str = "") -> str`. All four concrete implementations below ship as real code always (§4); `create_secrets_provider(settings)` dispatches to whichever `SECRETS_PROVIDER` value is active. **This axis is mandatory in every environment — see §4's forceful statement of that rule; there is no `none` value and no bypass:**

| Provider | Package | Credential mechanism |
|---|---|---|
| `azure_keyvault` | `azure-identity` + `azure-keyvault-secrets` | `DefaultAzureCredential` — same code path, local dev and deployed alike (see subsection below) |
| `aws_secrets_manager` | `boto3` | `boto3`'s default credential chain — same code path, local dev and deployed alike |
| `gcp_secret_manager` | `google-cloud-secret-manager` | Application Default Credentials — same code path, local dev and deployed alike |
| `hashicorp_vault` | `hvac` | Kubernetes auth or AppRole auth when deployed; CLI token auth for local dev — the **one** provider whose code branches on `ENVIRONMENT` (see subsection below) |

All load secrets concurrently at startup into an in-memory cache (`load_all()`); afterward `get()`/`get_optional()` are O(1), never called during `invoke()`. `resolve_secrets(settings)` in `shared/config/startup.py` is **mandatory in every environment, no bypass** — `StartupError(ERR_SECRETS_CONFIG_REQUIRED)` if required config is missing. See §28 for the concrete per-provider secret-name table and local-dev setup walkthrough.

### Local-dev vs. deployed credentials — one principle, one exception

**General principle, stated once, prominently, and binding everywhere else this spec discusses secrets/storage credentials (§4, §21, §28, §29):** for the three cloud-managed providers — Azure, AWS, GCP — the distinction between "running on a developer's laptop" and "running deployed" is a **configuration/environment distinction that the cloud vendor's own SDK resolves transparently**, never a branch this repo's own code has to write. This repo's provider implementations call the SDK's standard credential-resolution entry point exactly once, identically, regardless of `ENVIRONMENT`:

- **Azure** (`AzureKeyVaultProvider`, and the `azure_blob` object storage provider — both use `azure-identity`'s `DefaultAzureCredential`): local dev — run `az login` once; `DefaultAzureCredential` tries the Azure CLI's cached session as one of its credential sources and finds it automatically, no code branching needed. Deployed (AKS, App Service, Container Apps, a plain Azure VM) — assign the compute resource a system- or user-assigned **Managed Identity**; `DefaultAzureCredential` tries the managed-identity endpoint as another of its credential sources and finds *that* automatically instead. Same constructor call, same class, in both environments — only which credential source in `DefaultAzureCredential`'s internal chain actually succeeds differs, and that's determined entirely by where the process happens to be running, not by anything this repo's code inspects.
- **AWS** (`AwsSecretsManagerProvider`, and the `aws_s3`/`minio`-as-S3-compatible object storage providers — both use `boto3`): local dev — run `aws configure sso` (or a configured named profile) once; `boto3`'s default credential chain finds the CLI/SSO session automatically. Deployed (ECS, EKS via IRSA, EC2, Lambda) — attach an IAM role (ECS task role, an IRSA-annotated Kubernetes service account, an EC2 instance profile, or a Lambda execution role); `boto3`'s default chain finds *that* automatically instead. Same `boto3.client(...)` call in both environments.
- **GCP** (`GcpSecretManagerProvider`, and the `gcp_cloud_storage` object storage provider — both use Application Default Credentials, ADC): local dev — run `gcloud auth application-default login` once; ADC picks up the resulting local credential file automatically. Deployed (GKE via Workload Identity, Cloud Run, GCE) — bind Workload Identity (GKE) or simply attach a service account to the Cloud Run service/GCE instance; ADC picks up *that* automatically instead. Same ADC-resolution call in both environments.
- **HashiCorp Vault is the one deliberate exception** — the fully open-source, self-hostable option has no cloud-vendor SDK doing this resolution on its behalf, so `HashicorpVaultProvider` is the **only** provider in this repo whose code explicitly branches on `ENVIRONMENT`:

```python
class HashicorpVaultProvider(BaseSecretsProvider):
    async def _authenticate(self) -> None:
        if self._settings.ENVIRONMENT == ENV_PRODUCTION:
            # Deployed, in Kubernetes: exchange the pod's own service account token
            # for a Vault token via hvac's Kubernetes auth helper.
            import hvac.api.auth_methods
            self._client.auth.kubernetes.login(
                role=self._settings.VAULT_K8S_ROLE,
                jwt=Path("/var/run/secrets/kubernetes.io/serviceaccount/token").read_text(),
            )
            # Deployed, NOT in Kubernetes: AppRole auth with a restricted policy instead —
            # role_id/secret_id come from VAULT_ROLE_ID/VAULT_SECRET_ID (§21), never a bare token.
        else:
            # Local dev: a short-lived CLI token from `vault login`, read from VAULT_TOKEN
            # or ~/.vault-token — hvac picks this up with token-based auth, no AppRole needed.
            self._client.token = self._settings.VAULT_TOKEN or self._read_local_vault_token()
```

This asymmetry is deliberate and should not be "fixed" into matching the other three providers' shape — Vault genuinely has no equivalent to `DefaultAzureCredential`/`boto3`'s default chain/ADC, so an explicit environment branch here is the correct, minimal amount of special-casing, not a design smell. Cross-referenced from §28's local-dev walkthrough (hard requirement, every environment) and §29's CI/CD pipeline (which authenticates the same way a deployed workload would, not via a stored long-lived secret).

**`shared/storage/base_blob_storage_provider.py::BaseBlobStorageProvider(ABC)`** — `async def upload(self, container: str, path: str, content: bytes) -> None`, `async def download(self, container: str, path: str) -> bytes`, `def get_url(self, container: str, path: str) -> str`. Used by `SkillDocLoader` (§11) to fetch full SKILL.md content referenced by `SkillDocument.doc_container`/`doc_blob_path` when `doc_source=object_storage`. All four concrete implementations below ship as real code always (§4); `create_blob_storage_provider(settings)` dispatches to whichever `OBJECT_STORAGE_PROVIDER` value is active:

| Provider | Package | Credential mechanism |
|---|---|---|
| `azure_blob` | `azure-storage-blob` | `DefaultAzureCredential`, when `AZURE_BLOB_USE_MANAGED_IDENTITY=true` (§21) — same transparent local-dev/deployed chain as `azure_keyvault` above, no separate credential story for storage vs. secrets |
| `aws_s3` | `boto3` | `boto3`'s default credential chain — same transparent local-dev/deployed chain as `aws_secrets_manager` above |
| `gcp_cloud_storage` | `google-cloud-storage` | Application Default Credentials — same transparent local-dev/deployed chain as `gcp_secret_manager` above |
| `minio` | `boto3` | Reuses the `aws_s3` provider's client with a custom `endpoint_url` — MinIO is S3-API-compatible. **Explicitly unaffected by the cloud-credential discussion above**: MinIO has no managed-identity/ADC equivalent, so it always authenticates with static `MINIO_ACCESS_KEY`/`MINIO_SECRET_KEY` (§21) in every environment, local dev and deployed alike — this is expected and correct for a self-hosted, non-cloud-managed target, not an inconsistency to reconcile. |

**`BaseTracer(ABC)` / `CompositeTracer`** — see §20 for the full zero-latency contract. `TraceEvent.from_output(output: AgentOutput)` classmethod builds the unified event. The two backend families behind it:

- **`LangfuseTracer`** (`llm_observability=langfuse`) — one Langfuse *Trace* per agent/workflow invocation; one Langfuse *Generation* per `LLMCallRecord` (§6); one Langfuse *Span* per `SkillCallRecord`/tool call. A PHI/PII guard strips `ObservabilityConfig.emit_phi_fields`-gated fields (raw message content) before emission unless explicitly enabled — off by default.
- **Platform tracer** (`platform_observability` selection) — e.g. `AppInsightsTracer` uses OpenTelemetry's `BatchSpanProcessor` so emission is itself batched/async at the SDK level, on top of `CompositeTracer`'s own fire-and-forget scheduling (belt-and-suspenders non-blocking); the same PHI/PII guard applies uniformly across every platform backend, not just Application Insights.

**`shared/prompts/shared_prompt_store.py::SharedPromptStore`** — see §19 for the full hot-reload contract; summarized here as part of the shared infra inventory: `build_system_prompt(agent_name)`, `get_prompt_config(agent_name)`, `get_fragment(agent_name, key)`, `update_fragment(agent_name, key, value)`, `invalidate(agent_name)`, `invalidate_all()`.

## §9. Tool Registry — MCP + Native LangChain Tools

Every tool an agent can call — regardless of where it came from — is cataloged uniformly through `SharedToolRegistry`, so agents (and especially `SupervisorAgent`, §15) can discover and reuse tools without caring about their origin. Registration here is a cataloging/discovery concern only, separate from how tools actually reach a given agent's compiled graph: `BaseAgent.build()` (§10) collects the plain `list[BaseTool]` this registry hands back for that agent (`get_for_agent(agent_name)`) and passes it straight through as `create_agent(tools=...)` — `SharedToolRegistry` never wraps or adapts a `BaseTool` into anything `create_agent()` wouldn't otherwise accept directly.

```python
class ToolRegistration(BaseModel):
    model_config = ConfigDict(arbitrary_types_allowed=True)
    name: str
    tool_type: str          # TOOL_TYPE_LANGCHAIN | TOOL_TYPE_MCP | TOOL_TYPE_WORKFLOW | TOOL_TYPE_SKILL
    tool: BaseTool
    description: str
    source: str | None = None     # MCP server key, "native", skill name, or workflow name
    agent_scope: list[str] = []   # which agent_name(s) may use this tool; [] = usable by all agents
    workflow_scope: list[str] = []  # which workflow_name(s) may use this tool; [] = usable by all workflows
    enabled: bool = True
    tags: list[str] = []

class SharedToolRegistry:
    def register(self, registration: ToolRegistration) -> None: ...   # raises ERR_TOOL_DUPLICATE on collision
    def register_many(self, registrations: list[ToolRegistration]) -> None: ...  # convenience batch form of register()
    def is_registered(self, name: str) -> bool: ...                   # True iff a ToolRegistration with this name already exists
    def get(self, name: str) -> BaseTool: ...                          # raises ERR_TOOL_NOT_FOUND on miss
    def get_all(self) -> list[BaseTool]: ...
    def get_by_type(self, tool_type: str) -> list[BaseTool]: ...
    def get_for_agent(self, agent_name: str) -> list[BaseTool]: ...    # tools whose agent_scope is [] or contains agent_name
    def get_for_workflow(self, workflow_name: str) -> list[BaseTool]: ...  # same logic, workflow_scope
    def get_by_tags(self, tags: list[str]) -> list[BaseTool]: ...      # any-match on tags
    def get_mcp_tools(self) -> list[BaseTool]: ...
    def get_langchain_tools(self) -> list[BaseTool]: ...
    def get_workflow_tools(self) -> list[BaseTool]: ...
    def get_skill_tools(self) -> list[BaseTool]: ...
    def enable(self, name: str) -> None: ...    # sets ToolRegistration.enabled = True; disabled tools are excluded from every get_* method
    def disable(self, name: str) -> None: ...
    def list_all(self) -> list[ToolRegistration]: ...   # full registrations, not just BaseTool — for introspection/--demo tools
```

Four registration paths, all feeding the same registry:

| Source | Registered by | `tool_type` | When |
|---|---|---|---|
| MCP server tools | `BaseAgent.build()`, from `MCPClientFactory.create_for_agent()` (§8) | `TOOL_TYPE_MCP` | Agent build time, `source=server_key` |
| Native LangChain tools | `BaseAgent.build()`, from the agent's `_build_native_tools()` hook (§10) — arbitrary community integrations or bare `@tool` functions, not backed by the skill/sandbox system | `TOOL_TYPE_LANGCHAIN` | Agent build time, `source="native"` |
| Skill tools | `SkillRegistry` via `BaseAgent.build()`, for every enabled `BaseSkill`/`DynamicSkill` | `TOOL_TYPE_SKILL` | Agent build time, `source=skill.name` — agents still call these directly through `SkillRegistry`; registration here is for cross-cutting catalog/introspection |
| Workflow tools | `WorkflowRegistry.register()`, via `WorkflowToolAdapter.as_tool()` (§14) | `TOOL_TYPE_WORKFLOW` | Workflow registration time, `source=workflow_name` |

This is what makes `SupervisorAgent` possible without any special-case plumbing: its `_build_native_tools()` override simply returns `self._tool_registry.get_for_agent(AGENT_SUPERVISOR)` (which resolves to `get_workflow_tools()`'s contents once every workflow tool's `agent_scope` is left empty or includes the supervisor) — every registered workflow, whichever agent(s) originally registered them, becomes callable by the supervisor's LLM through ordinary LangChain tool-calling (§15). `agent_scope`/`workflow_scope` exist specifically so a tool can be deliberately *restricted* (e.g. a skill only `ExampleResearchAgent` should ever call) without needing a second registry or a naming convention to enforce it.

**Dedup requirement at agent-build time.** Because `WorkflowRegistry.register()` (§14) registers each workflow's tool(s) independently of any individual agent's own build, a tool with a given `name` can end up already present in `SharedToolRegistry` by the time `BaseAgent.build()`'s native-tool registration loop runs for `SupervisorAgent` (whose own native tools, per the paragraph above, largely overlap with what `WorkflowRegistry.register()` already registered). `build()`'s registration loop must therefore call `tool_registry.is_registered(name)` before calling `register()` for each of its own native tools, and skip (not re-register, not raise) any tool whose name is already present — calling `register()` unconditionally on a name that's already registered is a caller bug that surfaces as `ERR_TOOL_DUPLICATE`, not a `SharedToolRegistry` defect; `is_registered()` exists specifically to let `build()` avoid triggering it.

## §10. BaseAgent ABC + AgentState

```python
class AgentState(TypedDict):
    messages: Annotated[list[BaseMessage], add_messages]
    thread_id: str
    trace_id: str
    agent_name: str
    skills_injected: list[str]
    skills_loaded: list[str]
    skill_call_records: list[dict[str, Any]]
    llm_call_records: list[dict[str, Any]]
    metadata: dict[str, Any]
```

**`AgentState` subclassing convention for this repo: one shared state, not one per agent.** Every `BaseAgent` in this repo — including the example domain and the supervisor — passes this same `AgentState` as `state_schema=AgentState` to `create_agent()`; no agent subclasses it. The rationale: `thread_id`/`trace_id`/`agent_name`/the skill- and LLM-call-record lists/`metadata` are needed uniformly by every agent's tracer/audit path (§20), by `SkillMiddleware`'s hooks (§11), and by the other four core middleware (below) — none of that is domain-specific. `create_agent`'s own hook contract (`before_model`, `after_model`, `wrap_model_call`, `wrap_tool_call`, all receiving/returning `AgentState`-shaped dicts) means every middleware in the stack, from every agent, can rely on the same field names being present, which is exactly what makes the middleware stack composable and reorderable (§24's Liskov point). A future domain-specific agent that genuinely needs extra typed state carried through its own middleware hooks (e.g. a running total specific to that domain) is free to `class MyAgentState(AgentState): extra_field: ...` and pass that instead — this is a supported, documented extension point, not a violation of the convention — but the two example agents and the supervisor have no such need and use the shared `AgentState` unmodified.

```python
class BaseAgent(ABC):
    """
    Constructor injection pattern:
    - llm: BaseChatModel (from LLMProviderFactory)
    - config: AgentConfigDocument (from MongoDB)
    - registry: SkillRegistry (per-agent instance)
    - doc_loader: SkillDocLoader (shared)
    - tracer: CompositeTracer (shared)
    - checkpointer: BaseCheckpointSaver (shared)
    - mcp_client_factory: MCPClientFactory | None (shared; None if MCP_ENABLED=false)
    - prompt_store: SharedPromptStore (shared)
    - tool_registry: SharedToolRegistry (shared, §9)
    - audit_repository: AuditRepository (shared) — writes the one AuditLogDocument invocation
      record per invoke()/astream() call described below; BaseAgent never touches Mongo directly,
      it always goes through this injected collaborator, per the constructor-injection rule (§24).
    - llm_provider_factory: LLMProviderFactory (shared, §8) — used by build() step 9's fallback
      path (a pre-built BaseChatModel) for providers whose construction needs more than a bare
      "provider:model" string (azure_openai, aws_bedrock, gcp_vertex_ai, ollama_self_hosted,
      litellm_router); the constructor-injected `llm` param above is NOT an alternative to this —
      the two collaborators serve two different call sites in build(), not one or the other.
    """

    def __init__(
        self,
        llm: BaseChatModel,
        config: AgentConfigDocument,
        registry: SkillRegistry,
        doc_loader: SkillDocLoader,
        tracer: CompositeTracer,
        checkpointer: BaseCheckpointSaver,
        mcp_client_factory: "MCPClientFactory | None",
        prompt_store: SharedPromptStore,
        tool_registry: SharedToolRegistry,
        audit_repository: "AuditRepository",
        llm_provider_factory: "LLMProviderFactory",
    ) -> None: ...

    @property
    @abstractmethod
    def agent_name(self) -> str:
        """Return the agent's name constant (e.g., AGENT_EXAMPLE_RESEARCH)."""

    @abstractmethod
    def _result_model(self) -> type[AgentResult]:
        """Return the Pydantic result model for structured output."""

    @abstractmethod
    def _build_static_skills(self, mcp_tools: list[BaseTool]) -> list[BaseSkill]:
        """Build static skills for this agent, optionally using MCP tools."""

    def _build_native_tools(self) -> list[BaseTool]:
        """
        Return plain LangChain tools not backed by the skill system (§9).
        Default: []. SupervisorAgent overrides this to return workflow tools.
        """
        return []

    def _input_schema(self) -> type[BaseModel] | None:
        """
        Optional strict input schema (§7) describing the shape this agent expects inside
        AgentInput.context — validated via AgentInput.validated_payload(self._input_schema())
        at the top of invoke()/astream() when overridden. Default: None, meaning "no extra
        validation beyond the generic envelope" — the default and only behavior for both
        example agents and the supervisor in this repo. This is deliberately independent of
        _result_model() below: an agent can validate its input strictly, its output strictly,
        both, or neither, without the other hook's presence being implied.
        """
        return None

    def _middleware(self) -> list["AgentMiddleware"]:
        """
        Return this agent's full, ordered middleware list for create_agent(middleware=...).
        Default implementation (overridable only to ADD agent-specific middleware after the
        standard stack, never to reorder or remove from it — see build() step 6 below):
        [self._skill_middleware, PIIMiddleware("email"), HumanInTheLoopMiddleware(interrupt_on=self._hitl_tools()),
         ModelRetryMiddleware(max_retries=self._config.llm.max_retries), ToolRetryMiddleware(max_retries=2),
         TodoListMiddleware()]
        """

    async def build(self) -> "BaseAgent": ...
    async def invoke(self, input: AgentInput, config: dict[str, Any] | None = None) -> AgentOutput: ...
    async def astream(self, input: AgentInput, config: dict[str, Any] | None = None) -> AsyncIterator[AgentStreamChunk]: ...
    async def reload_skills(self) -> None: ...
    async def close(self) -> None: ...
    async def __aenter__(self) -> "BaseAgent": ...   # calls build()
    async def __aexit__(self, *args: Any) -> None: ...  # calls close()
```

`build()` steps, in this exact order — do not reorder: (1) load system prompt via `SharedPromptStore.build_system_prompt(agent_name)`; (2) extract `skill_flags` from `AgentConfigDocument.skill_flags`; (3) `mcp_client_factory.create_for_agent(agent_name)` for MCP tools (skip entirely if `mcp_enabled=false` — `mcp_tools = []`); (4) `_build_static_skills(mcp_tools)`; (5) `registry.load(skill_flags, static_skills)`; (6) construct `self._skill_middleware = SkillMiddleware(registry, doc_loader, state_ref)` and assemble the full, fixed-order middleware list — see below; (7) `_build_native_tools()`; (8) assemble `all_tools = mcp_tools + native_tools + [s.get_tool() for s in registry.get_enabled()] + skill_middleware.tools`, registering each into `tool_registry` (§9) as `ToolRegistration` with the appropriate `tool_type`; (9) `create_agent(model=config.llm.as_model_string(), tools=all_tools, system_prompt=system_prompt, middleware=self._middleware(), response_format=self._result_model(), state_schema=AgentState, checkpointer=checkpointer, name=self.agent_name)` (or `model=llm` — a pre-built `BaseChatModel` from `LLMProviderFactory`, §8 — for the providers that need explicit constructor kwargs) — the compiled `CompiledStateGraph` this agent wraps for the rest of its lifetime.

**The standard middleware stack, in the exact order `_middleware()` assembles it — and why this order, not another:**

```python
def _middleware(self) -> list[AgentMiddleware]:
    return [
        self._skill_middleware,                                          # 1. context/skills
        PIIMiddleware("email"),                                           # 2. guardrail
        HumanInTheLoopMiddleware(interrupt_on=self._hitl_tools()),        # 3. guardrail/steering
        ModelRetryMiddleware(max_retries=self._config.llm.max_retries),  # 4. fault tolerance
        ToolRetryMiddleware(max_retries=2),                               # 5. fault tolerance
        TodoListMiddleware(),                                             # 6. task tracking
    ]
```

1. **`SkillMiddleware` first** — it decides what context (the skills addendum, §11) the model even sees this turn; every other middleware should see the same fully-formed prompt/state a normal invocation would, not a partial one.
2. **`PIIMiddleware` before anything that can retry or interrupt** — a guardrail that scrubs/blocks sensitive content must run before a retry loop could re-send it or a human-in-the-loop interrupt could surface it to a reviewer; guardrails come first among the "new" middleware, not last, so a violation is caught before any other new behavior acts on the same turn.
3. **`HumanInTheLoopMiddleware` next** — steering (pause for human approval on configured tools) belongs before fault-tolerance retries fire, so a human decision point isn't silently retried past; this repo configures `interrupt_on` per-agent via `_hitl_tools()`, keyed off `AgentConfigDocument.interrupt_before_tools` (§6) — the field already existed in this spec for exactly this purpose, and this is the moment it's actually wired to something.
4. **`ModelRetryMiddleware` before `ToolRetryMiddleware`** — a failed model call (rate limit, transient 5xx) is retried before this repo even attempts the tool-calling loop, since there's no point retrying a tool call built from a model response that itself needs retrying.
5. **`ToolRetryMiddleware`** — retries a failed tool invocation (an MCP server hiccup, a flaky skill) without re-invoking the model, cheaper and faster than a full model retry for the common transient-tool-failure case.
6. **`TodoListMiddleware` last** — pure task-tracking/steering scaffolding with no failure semantics of its own; it has nothing to guard against or retry, so there is no ordering constraint forcing it earlier, and keeping it last keeps the "things that can fail or interrupt" middleware grouped together ahead of it.

`SupervisorAgent` uses the same `_middleware()` default (its `_skill_middleware` is a no-op `SkillMiddleware` over an empty skill set, since `_build_static_skills()` returns `[]`, §15) — there is deliberately no special-cased middleware stack for the supervisor; the same fault-tolerance/guardrail reasoning applies to routing decisions as to domain work.

**Compiled graph shape** — every `BaseAgent` compiles to the same two-node shape regardless of how many tools/skills/middleware it has, since `create_agent()` handles the tool-calling loop and the middleware hook dispatch internally:

```
        ┌───────┐        has ToolCall?        ┌────────────┐
  START │       │ ───────────yes────────────► │            │
   ───► │ agent │                              │ tool_node  │
        │ node  │ ◄────────loop back───────── │            │
        │       │                              └────────────┘
        └───┬───┘
            │ no ToolCall — final AIMessage
            ▼
           END
```

`tool_node` executes every requested tool call from a single `AIMessage` concurrently (LangGraph's default `ToolNode` behavior) — including `load_skill` (§11) and any number of MCP/native/skill tools in the same turn — before looping back to `agent_node`. Middleware hooks (`before_model`, `wrap_model_call`, `after_model`, `wrap_tool_call`) fire around this same two-node shape without changing it — middleware composition happens *inside* `agent_node`/`tool_node`'s execution, not as additional graph nodes. `graph_recursion_limit` (`AgentConfigDocument`, §6) bounds how many times this loop may execute before LangGraph raises, guarding against a runaway tool-calling agent.

`invoke()` builds LangGraph input/config via internal `_build_lg_input()`/`_build_lg_config()` helpers, which key the LangGraph `configurable.thread_id` off `AgentInput.thread_id` (the same field that becomes `conversation_id` in `fastapi-boilerplate`'s conversations API), then calls `self._graph.ainvoke({"messages": [...], **state_extras}, config=lg_config)`. `astream()` calls `self._graph.stream_events({"messages": [...], **state_extras}, version=STREAM_EVENTS_VERSION, config=lg_config)` — the prescribed streaming contract (§18) — never the LangGraph-native `.astream(stream_mode=...)` path by default (that remains available as a documented lower-level escape hatch, §18). Both wrap the underlying call with the same tracer/audit pair regardless of which one is used: a `TraceEvent` emitted via `self._tracer.emit()` (fire-and-forget, §20) bracketing the call, and exactly one `AuditLogDocument` invocation record (§6) written per `invoke()`/`astream()` call — for `astream()`, the audit record is written once, after the terminal `STREAM_EVENT_DONE` chunk, not once per streamed chunk. Raise `AgentNotBuiltError(ERR_AGENT_NOT_BUILT)` if `invoke`/`astream` is called before `build()`; raise `StructuredOutputError(ERR_STRUCTURED_OUTPUT_PARSE...)` if the LLM's final response doesn't conform to `_result_model()` (i.e. `result["structured_response"]` failed to populate, §7); raise `AgentInvocationTimeoutError(ERR_AGENT_INVOCATION_TIMEOUT...)` if `invocation_timeout_seconds` (§6) is exceeded. `reload_skills()` re-reads `skill_flags`, calls `registry.reload()`, rebuilds and invalidates the cached prompt. `close()` closes the MCP session bundle if one exists.

## §11. Skill System

`BaseSkill(ABC)` — abstract `name`, `agent_name`, `tool_description` properties; `enabled` property defaulting `True`; abstract `get_tool() -> BaseTool`; `get_content(raw_md: str) -> str` defaulting to identity.

`DynamicSkill(BaseSkill)` (always present, §4) wraps a `SkillDocument`. `get_tool()` caches the compiled tool; if `tool_code is None`, builds a no-op tool directing the model to `load_skill`; otherwise compiles `tool_code` via `RestrictedPython.compile_restricted(code, mode="exec")` and executes it in a locked-down namespace — `safe_globals["__builtins__"]` is an explicit allowlist (`print, len, str, int, float, bool, list, dict, tuple, set, range, sum, min, max, abs, round, sorted, reversed, enumerate, zip, map, filter, any, all` — nothing else, no `__import__`, no `open`, no `exec`), plus RestrictedPython's own `_getattr_`/`_write_`/`_getiter_`/`_iter_unpack_sequence_` guards. The compiled namespace **must** define a `run` function or `SkillCompileError` is raised. Compile failures raise `SkillCompileError(ERR_SKILL_COMPILE...)`; sandbox execution failures raise `SkillSecurityError(ERR_SKILL_SECURITY...)`. `SkillMiddleware` only attempts to load any `DynamicSkill` at all when `DYNAMIC_SKILLS_ENABLED=true` (§4); agents fall back to static skills only when it's `false`. A team that will never enable it can delete this file and the `RestrictedPython` dependency by hand.

### SKILL.md Architecture

**Principle.** A skill's *tool* (the compiled `tool_code`, or the no-op stub) is deliberately thin — it's what the LLM invokes. The skill's *documentation* (the full `SKILL.md`) is what the LLM reads on demand, via the `load_skill` tool (§10's `SkillMiddleware`), rather than being force-fed into every system prompt. This keeps prompts small for agents with many skills, while still giving the model complete, example-rich instructions the moment it actually needs them.

**Canonical map** (example domain): a skill's identity in `SkillDocument.name` maps to a document location depending on `doc_source`:

| `name` | `agent_name` | `doc_source` | Location |
|---|---|---|---|
| `web_search` | `example_research` | `object_storage` | container `skill-docs`, path `example_research/web_search/SKILL.md` |
| `draft_summary` | `example_writer` | `object_storage` | container `skill-docs`, path `example_writer/draft_summary/SKILL.md` |

**Frontmatter schema** — every `SKILL.md` file begins with YAML frontmatter validated by `SkillDocLoader` against `SkillDocument` before being trusted:

```yaml
---
name: web_search               # must equal SkillDocument.name
agent_name: example_research   # must equal SkillDocument.agent_name
version: 1                     # must be <= SkillDocument.version (a lower version is a validation warning, not a hard failure)
mcp_servers: []                # must be a subset of SkillDocument.mcp_server_keys
output_format: text            # must equal SkillDocument.output_format
---
```

A frontmatter/`SkillDocument` mismatch on `name`/`agent_name` raises `SkillDocValidationError(ERR_SKILL_DOC_VALIDATION...)` — the loaded content is never trusted blind.

**`SkillDocLoader`** fetches the full `SKILL.md` content for a `SkillDocument`, dispatching on `doc_source` (§5, §6) across three backends:

| `doc_source` | Mechanism | Retry |
|---|---|---|
| `object_storage` (default) | `BaseBlobStorageProvider.download(doc_container, doc_blob_path)` (§8) | 3× exponential backoff via `tenacity`, on transient storage errors only — a 404/not-found is not retried |
| `url` | Plain `httpx.AsyncClient.get(doc_url)` — works regardless of which cloud is selected, useful for skills documented in a public/internal wiki | 3× exponential backoff via `tenacity`, on network errors and 5xx only |
| `local_path` | `Path(local_doc_path).read_text()` — local dev / air-gapped environments only, never used in a deployed environment | None — a missing local file is a hard, immediate `SkillDocLoadError` |

Every successful load is cached for `doc_cache_ttl_seconds` (`SkillDocument`, §6) and logged via `LOG_SKILL_DOC_CACHE_HIT`/`LOG_SKILL_DOC_CACHE_MISS`. Failures after retries are exhausted raise `SkillDocLoadError(ERR_SKILL_DOC_LOAD_FAILED...)`, which `SkillRegistry.load()` (below) catches per-skill so one broken doc doesn't prevent the rest of the agent's skills from loading (§28's soft-dependency rule for dynamic skills).

`SkillRegistry` — one instance per agent, constructor-injects `agent_name, skill_repository: SkillRepository, doc_loader: SkillDocLoader`. `load(skill_flags, static_skills)`: fetch DB skills (`enabled_only=True`, excluding `is_builtin`), wrap each as `DynamicSkill`, merge with `static_skills` (**static wins on name collision**), apply `skill_flags`, then concurrently pre-warm `doc_loader.load()` for every dynamic skill's document. `get_enabled()`, `get(name)`, `get_all()`, `reload(skill_flags)`.

`SkillMiddleware(AgentMiddleware)` — a genuine subclass of LangChain's `AgentMiddleware` base class (`langchain.agents.middleware`), not a bespoke wrapper that merely looks like one. Constructor takes `registry, doc_loader`. It implements three of `AgentMiddleware`'s hooks, each doing exactly the piece of work that hook is meant for rather than cramming everything into one:

- **`before_model(state: AgentState) -> dict | None`** — runs before every model call. Builds the skills-addendum string (below) from `registry.get_enabled()` and injects it into the system message that this turn's model call will see, returning `{"messages": [...]}` with the updated system content merged in. This is the hook that decides what context the model gets, which is why it must run first in the middleware stack (§10) — every other middleware should see the same fully-formed prompt this hook produces.
- **`wrap_tool_call(request, handler) -> ToolMessage`** — intercepts calls to the single `load_skill` tool this middleware registers (built once at construction time, not per-call). On a `load_skill` call: looks up the skill via `registry.get(name)`, returning `ERR_SKILL_NOT_FOUND`/`ERR_SKILL_NOT_ENABLED` templates (§5) as the tool result on miss/disabled; otherwise calls `doc_loader.load(skill)`, then `skill.get_content(raw_md)`, and returns the loaded content as the tool result. Any other tool call is passed straight through to `handler(request)` unmodified — `SkillMiddleware` only ever intercepts its own tool.
- **`after_model(state: AgentState) -> dict | None`** — runs after every model call/tool-execution round. Inspects the round's tool messages for successful `load_skill` results and appends the corresponding skill name into `state["skills_loaded"]` (returned as a state update, per the `AgentState` hook contract, §10) — this is the bookkeeping step that makes `AgentOutput.skills_loaded` (§7) and the `AUDIT_SKILLS_LOADED` audit field (§5, §6) accurate without `wrap_tool_call` itself needing to know how to merge state updates.

The skills-addendum `before_model` injects, in this concrete format:

```
## Available Skills
- **web_search**: Search the web for current information relevant to the research request.
- **draft_summary**: Draft a written summary from a set of research findings.

Call load_skill(name) to load full instructions for any skill above.
```

(`LABEL_SKILLS_SECTION_HEADER` + one bullet per enabled skill using its `tool_description` + `LABEL_SKILLS_LOAD_HINT`, §5.)

**Why this repo keeps its own skill system instead of `deepagents.SkillsMiddleware`.** LangChain's own docs describe `deepagents` as "a pre-assembled higher-level harness built on `create_agent`" — a fine default for a team that wants filesystem/state-backed skills with no persistence story of its own. This repo's skills are not just files: every skill is a `SkillDocument` in MongoDB with version history (`SkillVersionDocument`), a full CRUD audit trail (`audit_logs`, §12), enable/disable feature flags per agent (`AgentConfigDocument.skill_flags`), and a sandboxed dynamic-code path (RestrictedPython) with its own security pre-filter. None of that is something `deepagents.SkillsMiddleware`'s file/state-backed primitives provide out of the box, and all of it matters for this boilerplate's compliance-oriented healthcare lineage — "who changed this skill's behavior, when, and can we roll it back" is a requirement here, not a nice-to-have. Re-plumbing `SkillMiddleware` as a true `AgentMiddleware` subclass gets this repo the composability benefit of the new middleware ecosystem (§10) without giving up any of that DB-driven, versioned, audited behavior. §13 makes the equivalent point for Workflow/Supervisor orchestration vs. `deepagents.SubAgentMiddleware`.

## §12. Dynamic Skills — CRUD API

This is an in-process Python API on `SkillRepository` (`shared/db/repositories/skill_repository.py`), not an HTTP surface — this repo has no HTTP server (§1). If a team wants to expose skill management over HTTP, that belongs in `fastapi-boilerplate` calling into this same repository.

**Security constraints on `tool_code`, enforced at `create()`/`update()` time, before any compile attempt:** length must not exceed `SKILL_TOOL_CODE_MAX_LENGTH` (4000 characters, §5) — raises `SkillToolCodeTooLongError(ERR_SKILL_TOOL_CODE_TOO_LONG...)`; the raw source text must not contain any of `SKILL_TOOL_CODE_BLOCKED_IMPORTS` (`os, sys, subprocess, socket, shutil, pathlib, importlib, ctypes, pickle, marshal`) as an import target, nor any of `SKILL_TOOL_CODE_BLOCKED_CALLS` (`eval, exec, __import__, open`) as a call — either raises `SkillToolCodeBlockedError(ERR_SKILL_TOOL_CODE_BLOCKED...)`. This is a static pre-filter layered in front of the RestrictedPython sandbox itself (§11) — belt-and-suspenders, not a replacement for it.

```python
class SkillRepository:
    def __init__(self, audit_repository: "AuditRepository") -> None: ...

    async def create(self, skill: SkillDocument, actor: str) -> SkillDocument:
        """
        Insert a new SkillDocument. Raises SkillDuplicateError(ERR_SKILL_DUPLICATE) if a skill
        with the same (name, agent_name) already exists. Writes an audit_logs entry (SKILL_ACTION_CREATE).
        """

    async def get(self, skill_id: str) -> SkillDocument | None:
        """Fetch by Mongo _id — the stable identity used across renames."""

    async def get_by_name(self, name: str, agent_name: str) -> SkillDocument | None:
        """Fetch by the (name, agent_name) natural key — the common lookup path for SkillRegistry."""

    async def list(
        self,
        agent_name: str | None = None,
        enabled_only: bool = False,
        skip: int = 0,
        limit: int = 50,
    ) -> list[SkillDocument]:
        """Paginated listing — skip/limit so an admin tool or --demo scenario doesn't have to fetch the whole collection."""

    async def update(self, skill_id: str, updates: dict[str, Any], actor: str, change_summary: str | None = None) -> SkillDocument:
        """
        1. Snapshot the current SkillDocument into a new SkillVersionDocument (version = current + 1).
        2. Apply `updates`, bump SkillDocument.version to match, set updated_at, updated_by=actor.
        3. Write an audit_logs entry (SKILL_ACTION_UPDATE) with before/after diffs.
        """

    async def delete(self, skill_id: str, actor: str, soft: bool = True) -> None:
        """
        Raises SkillIsBuiltinError(ERR_SKILL_IS_BUILTIN) if is_builtin=True — builtins can never be
        hard-deleted, only disabled via .disable(). Soft delete sets enabled=False and a deleted flag
        rather than removing the document; hard delete (soft=False) is only permitted for non-builtin skills.
        Writes an audit_logs entry (SKILL_ACTION_DELETE) either way.
        """

    async def toggle_enabled(self, skill_id: str, enabled: bool, actor: str) -> None:
        """
        Unified enable/disable in one call — sets SkillDocument.enabled. Writes audit_logs
        (SKILL_ACTION_ENABLE or SKILL_ACTION_DISABLE depending on the new value). .enable()/.disable()
        below remain as explicit, self-documenting convenience wrappers over this method.
        """

    async def enable(self, skill_id: str, actor: str) -> None:
        """Convenience wrapper: toggle_enabled(skill_id, True, actor)."""

    async def disable(self, skill_id: str, actor: str) -> None:
        """Convenience wrapper: toggle_enabled(skill_id, False, actor). This is how builtins are turned off."""

    async def list_versions(self, skill_id: str) -> list[SkillVersionDocument]:
        """All SkillVersionDocument snapshots for this skill, newest first — the audit trail a rollback UI would render."""

    async def rollback_to_version(self, skill_id: str, version: int, actor: str) -> SkillDocument:
        """
        Fetch the SkillVersionDocument snapshot for (skill_id, version); raise
        SkillVersionNotFoundError(ERR_SKILL_VERSION_NOT_FOUND) if missing. Snapshot the CURRENT state
        as a new version first (so rollback is itself reversible), then overwrite SkillDocument fields
        from the snapshot. Writes audit_logs (SKILL_ACTION_ROLLBACK).
        """

    async def invalidate_doc_cache(self, skill_id: str, doc_loader: "SkillDocLoader") -> None:
        """
        Explicitly evict this skill's cached SKILL.md content from doc_loader ahead of its natural
        doc_cache_ttl_seconds expiry — call this after updating a skill's doc_container/doc_blob_path/
        doc_url/local_doc_path so a running agent doesn't serve stale documentation for the remainder
        of the TTL window.
        """
```

Every mutating call snapshots to `skill_versions` and writes to `audit_logs` — this is not optional, it's the mechanism that makes rollback and "who changed this and why" possible at all (§6). `SkillRegistry.reload()` (§11) must be called by the consumer after any CRUD mutation for a running agent to pick up the change — CRUD operations do not push changes into already-built agents automatically.

## §13. BaseWorkflow ABC + WorkflowState + Workflow Node Pattern

`WorkflowState` uses a generic per-agent-output map — not one fixed field per domain agent — so any workflow can be expressed regardless of which agents it composes:

```python
class WorkflowState(TypedDict):
    messages: Annotated[list[BaseMessage], add_messages]
    thread_id: str
    trace_id: str
    workflow_name: str
    request_id: str | None
    workflow_mode: str
    agent_outputs: dict[str, AgentOutput | None]
    node_statuses: dict[str, str]
    node_errors: dict[str, str]
    workflow_result: "WorkflowResult | None"
    metadata: dict[str, Any]
```

`BaseWorkflow(ABC)` — constructor: `definition: Any, agents: dict[str, Any], tracer: CompositeTracer, checkpointer: BaseCheckpointSaver, prompt_store: SharedPromptStore, audit_repository: AuditRepository`. `audit_repository` writes the one `AuditLogDocument` invocation record per `invoke()`/`astream()` call, exactly as `BaseAgent` does with its own injected `audit_repository` (§10) — a workflow's audit trail is not derived from its constituent agents' own audit records, it is its own, separate, explicit write, since "which workflow ran, in what order, with what status" is itself the fact this repo's compliance-oriented audit story needs recorded (§6, §25), independent of whatever each node's underlying agent already recorded for its own invocation. Abstract `workflow_name`, `description`, `_build_graph() -> StateGraph`. `build()` calls `_build_graph().compile(checkpointer=...)`, wrapping any failure in `WorkflowBuildError`.

**A workflow's own graph is deliberately still a hand-built `StateGraph`, not a `create_agent()` harness** — `create_agent()` is the right abstraction for one agent's internal tool-calling loop (§10), but a workflow's nodes are entire agents, not tools, and the orchestration between them (branching, aggregation, per-node retry policy) is exactly the custom logic this repo's Workflow/Supervisor system exists to own explicitly and audit (§6, §25) rather than delegate to a prebuilt harness — see the rationale paragraph below. Each node function, however, now invokes a `create_agent()`-compiled `BaseAgent` — every `agent.invoke()` call inside a node function (see the worked example below) reaches a real `CompiledStateGraph` built per §10, not a hand-rolled per-agent graph; a node that instead wants a compiled agent's streaming behavior calls `agent.astream()`, which itself is `stream_events(version="v3")` under the hood (§18) — the workflow layer never re-implements agent-level streaming, it only composes already-streaming-capable agents.

`invoke()`/`astream()` mirror `BaseAgent`'s pattern (`_build_lg_input`/`_build_lg_config` keyed on `thread_id`, fire-and-forget tracer emit), but — because the workflow's own compiled graph is LangGraph-native rather than a `create_agent()` output — `BaseWorkflow.astream()` is the one place in this repo where the LangGraph-native `.astream(stream_mode=STREAM_MODE, version=STREAM_VERSION)` escape hatch (§18) is the *correct, intentional* default, not a fallback: there is no `stream_events()` method on a bare compiled `StateGraph`, only on a `create_agent()` result. `BaseWorkflow.astream()` streams additional event types on top of that native contract: `STREAM_EVENT_WORKFLOW_START`, `STREAM_EVENT_WORKFLOW_NODE_START`/`STREAM_EVENT_WORKFLOW_NODE_END` (per LangGraph step), `STREAM_EVENT_WORKFLOW_END`, then `STREAM_EVENT_DONE`. Raise `WorkflowBuildError(ERR_WORKFLOW_NOT_BUILT.format(name=...))` if invoked before `build()`. Node functions are built via `make_*_node()` factories in `shared/workflows/workflow_node.py`, re-exported per-workflow — never inline lambdas in `_build_graph()`.

**Why this repo keeps custom Workflow/Supervisor orchestration instead of `deepagents.SubAgentMiddleware`.** The same reasoning §11 gives for keeping a custom skill system applies here: `deepagents.SubAgentMiddleware` composes sub-agents as an in-process middleware concern with no persistence or audit story of its own, whereas this repo's `WorkflowDocument`/`AuditLogDocument` (§6) give every workflow run a MongoDB-backed, versioned, queryable record of which nodes ran, in what order, with what status, and why a given routing decision was made (§15) — a hard requirement for this boilerplate's compliance-oriented lineage, not an incidental feature. Multi-agent orchestration stays a first-class, explicit, custom layer in this repo precisely so that record exists.

**Worked example — `workflows/example_workflow/nodes.py`**, showing the concrete `node_statuses`/`node_errors` bookkeeping pattern and the `from_prior_outputs()` handoff (§7) in use. **Note the explicit message-shape conversion below** — `WorkflowState["messages"]` holds LangChain `BaseMessage` objects (LangGraph's own `add_messages` reducer requires that shape, per `WorkflowState`'s definition above), but `AgentInput.messages` is typed `list[dict]` (§7) — passing `state["messages"]` straight through without converting it is a validation failure on every workflow run, not a harmless type looseness; always convert explicitly at this boundary:

```python
from langchain_core.messages.utils import convert_to_openai_messages

def make_example_research_node(agent: "ExampleResearchAgent"):
    async def research_node(state: WorkflowState) -> dict[str, Any]:
        node_statuses = dict(state["node_statuses"])
        node_errors = dict(state["node_errors"])
        try:
            agent_input = AgentInput(
                messages=convert_to_openai_messages(state["messages"]),
                thread_id=state["thread_id"],
                trace_id=state["trace_id"],
                context={"request_id": state.get("request_id")},
            )
            output = await agent.invoke(agent_input)
            node_statuses[NODE_EXAMPLE_RESEARCH] = STATUS_SUCCESS
            return {
                "agent_outputs": {**state["agent_outputs"], AGENT_EXAMPLE_RESEARCH: output},
                "node_statuses": node_statuses,
                "node_errors": node_errors,
            }
        except Exception as e:
            node_statuses[NODE_EXAMPLE_RESEARCH] = STATUS_ERROR
            node_errors[NODE_EXAMPLE_RESEARCH] = ERR_WORKFLOW_NODE_FAILED.format(
                workflow=WORKFLOW_EXAMPLE, node=NODE_EXAMPLE_RESEARCH, error=str(e)
            )
            return {"node_statuses": node_statuses, "node_errors": node_errors}
    return research_node


def make_example_writer_node(agent: "ExampleWriterAgent"):
    async def writer_node(state: WorkflowState) -> dict[str, Any]:
        node_statuses = dict(state["node_statuses"])
        node_errors = dict(state["node_errors"])
        research_output = state["agent_outputs"].get(AGENT_EXAMPLE_RESEARCH)
        if research_output is None or node_statuses.get(NODE_EXAMPLE_RESEARCH) != STATUS_SUCCESS:
            node_statuses[NODE_EXAMPLE_WRITER] = STATUS_ERROR
            node_errors[NODE_EXAMPLE_WRITER] = ERR_WORKFLOW_NODE_FAILED.format(
                workflow=WORKFLOW_EXAMPLE, node=NODE_EXAMPLE_WRITER, error="upstream research node did not succeed",
            )
            return {"node_statuses": node_statuses, "node_errors": node_errors}

        # Concrete use of AgentInput.from_prior_outputs() (§7) — the reusable handoff pattern,
        # rather than hand-assembling a context dict inline.
        agent_input = AgentInput.from_prior_outputs(
            research_output,
            request_id=state.get("request_id"),
            thread_id=state["thread_id"],
            trace_id=state["trace_id"],
        )
        try:
            output = await agent.invoke(agent_input)
            node_statuses[NODE_EXAMPLE_WRITER] = STATUS_SUCCESS
            return {
                "agent_outputs": {**state["agent_outputs"], AGENT_EXAMPLE_WRITER: output},
                "node_statuses": node_statuses,
                "node_errors": node_errors,
            }
        except Exception as e:
            node_statuses[NODE_EXAMPLE_WRITER] = STATUS_ERROR
            node_errors[NODE_EXAMPLE_WRITER] = ERR_WORKFLOW_NODE_FAILED.format(
                workflow=WORKFLOW_EXAMPLE, node=NODE_EXAMPLE_WRITER, error=str(e)
            )
            return {"node_statuses": node_statuses, "node_errors": node_errors}
    return writer_node


def make_aggregator_node():
    async def aggregator_node(state: WorkflowState) -> dict[str, Any]:
        result = WorkflowResult(
            workflow_name=state["workflow_name"],
            agent_results={
                name: (output.result if output else None)
                for name, output in state["agent_outputs"].items()
            },
            node_statuses=state["node_statuses"],
            node_errors=state["node_errors"],
        )
        return {"workflow_result": result}
    return aggregator_node
```

This is the pattern every future workflow node should follow: read prior node output from `agent_outputs`, check its corresponding `node_statuses` entry before trusting it, write both `node_statuses` and `node_errors` on every path (success or failure), and never raise out of a node function — a node's own failure is captured into state so the aggregator can report it, rather than crashing the whole graph.

## §14. WorkflowToolAdapter + WorkflowRegistry

`WorkflowToolAdapter(workflow).as_tool()` returns a LangChain tool named `f"{LABEL_WORKFLOW_TOOL_PREFIX}{workflow.workflow_name}"` (i.e. `run_workflow_{name}`), with `args_schema=WorkflowToolInput(query: str, request_id: str | None, context_json: str | None, thread_id: str | None)`, invoking the workflow and returning `output.model_dump_json()`. **`context` is deliberately not an open `dict[str, Any]` field** — Azure OpenAI's strict/structured-output constrained decoding (engaged whenever a `response_format` is bound alongside this tool on the same `create_agent()` call, §10) cannot express an unconstrained object (`additionalProperties: true`/open dict) in its grammar, and reproducibly rejects the whole request with `invalid_function_parameters` once the model's generation actually reaches that tool's schema — confirmed empirically, not just by static schema inspection, since the failure only surfaces on the specific turns where the model's decoding path touches this tool. `context_json` is instead a plain nullable string (fully strict-mode-representable): the caller passes an optional JSON-encoded object, parsed internally via `json.loads` with a safe fallback to `{}` on `None`/invalid JSON, never raising back out to the tool-calling loop.

`WorkflowRegistry(workflow_repository, shared_tool_registry)` — `register(workflow)` stores the instance, wraps it via the adapter, registers the resulting tool in `SharedToolRegistry` with `tool_type=TOOL_TYPE_WORKFLOW` (§9), upserts a `WorkflowDocument`, and raises `DuplicateWorkflowError(ERR_WORKFLOW_DUPLICATE...)` on name collision. `get(name)` raises `WorkflowNotFoundError(ERR_WORKFLOW_NOT_FOUND...)` on miss. `list_all()`, `list_enabled()` (filters on `workflow._definition.enabled`), `get_as_tools()`.

## §15. Example Agents + Supervisor Agent

Three agents ship as ordinary source files, deliberately trivial and clearly commented as replaceable — delete them once you've built your own (§4):

Each agent's `build()` (§10) calls `create_agent(model=..., tools=..., system_prompt=..., middleware=self._middleware(), response_format=self._result_model(), name=self.agent_name, checkpointer=self._checkpointer)` — every example agent below declares a real `response_format` (its own `_result_model()`), so `result["structured_response"]` is populated on every invocation, not just an illustrative possibility (§7's input/output schema reconciliation).

**`agents/example_research/agent.py::ExampleResearchAgent(BaseAgent)`** — `agent_name -> AGENT_EXAMPLE_RESEARCH`. `_result_model() -> ExampleResearchResult` (passed as `response_format=`). `_build_static_skills(mcp_tools)` returns one skill, `skills/web_search.py::WebSearchSkill(BaseSkill)` — a stub returning a fixed string, commented `# STUB — replace with a real search API`.

**`agents/example_writer/agent.py::ExampleWriterAgent(BaseAgent)`** — `agent_name -> AGENT_EXAMPLE_WRITER`. `_result_model() -> ExampleWriterResult` (passed as `response_format=`). `_build_static_skills(mcp_tools)` returns one skill, `skills/draft_summary.py::DraftSummarySkill(BaseSkill)` — a stub that echoes its input back as a "draft," commented `# STUB — replace with a real drafting/summarization implementation`. Consumes `ExampleResearchAgent`'s output via the workflow's `agent_outputs["example_research"]`, using `AgentInput.from_prior_outputs()` (§7, §13), demonstrating agent-to-agent handoff through workflow state rather than direct agent-to-agent calls.

**`agents/supervisor/agent.py::SupervisorAgent(BaseAgent)`** — `agent_name -> AGENT_SUPERVISOR`. `_result_model() -> SupervisorResult` (passed as `response_format=`). `_build_static_skills()` returns `[]` — the supervisor has no domain skills. Overrides `_build_native_tools()` (§9, §10) to return `self._tool_registry.get_for_agent(AGENT_SUPERVISOR)`, so every registered workflow becomes an LLM-callable tool without any special-case wiring. Accepts `SupervisorInput` (§7) rather than plain `AgentInput`. Its `_middleware()` (§10) omits `SkillMiddleware` entirely (no domain skills) but keeps every core fault-tolerance/guardrail/steering middleware — a routing mistake is exactly the kind of high-impact decision `HumanInTheLoopMiddleware` exists to gate in a stricter deployment.

**Routing priority — exact order, evaluated top to bottom, first match wins** (implemented as the first steps of `SupervisorAgent.invoke()`, before the compiled graph is even entered for adaptive mode):

```python
async def invoke(self, input: SupervisorInput, config: dict | None = None) -> AgentOutput:
    if input.selected_workflow is not None:
        # ROUTING_STRATEGY_FORCED — validate up front, loud failure, no LLM involved.
        if input.selected_workflow not in {wf.workflow_name for wf in self._workflow_registry.list_all()}:
            raise WorkflowNotFoundError(ERR_WORKFLOW_NOT_FOUND.format(name=input.selected_workflow))
        return await self._run_forced(input)

    if input.workflow_names:
        # ROUTING_STRATEGY_ORDERED — sequential awaits each in turn; parallel uses asyncio.gather.
        if input.workflow_mode == WORKFLOW_MODE_PARALLEL:
            return await self._run_ordered_parallel(input)
        return await self._run_ordered_sequential(input)

    if input.workflow_mode == WORKFLOW_MODE_SUPERVISOR_DECIDES:
        # ROUTING_STRATEGY_ADAPTIVE — enter the compiled graph; the LLM calls run_workflow_* tools.
        if not self._workflow_registry.list_enabled():
            raise SupervisorNoWorkflowsError(ERR_SUPERVISOR_NO_WORKFLOWS)
        return await self._run_adaptive(input)

    # ROUTING_STRATEGY_ALL — every registered, enabled workflow, unconditionally.
    return await self._run_all(input)
```

`selected_workflow`'s existence is validated **before** any LLM call or graph invocation — a forced route to a nonexistent workflow fails immediately and loudly, never silently falling through to adaptive routing. Each routing decision is logged via `LOG_SUPERVISOR_ROUTING_DECISION` and streamed as `STREAM_EVENT_SUPERVISOR_DECISION` (`AgentStreamChunk.supervisor_decision`) before execution begins, so a consumer can show "here's what the supervisor decided to do" before results arrive. Output aggregates into `SupervisorResult.workflow_executions: list[WorkflowExecutionRecord]`.

**Seed configuration values per agent** (used by `SeederService`, §25 — listed here since they're part of each agent's specification, not just the seeding mechanism):

| `agent_name` | `graph_recursion_limit` | `llm.streaming` | `llm.max_tokens` | `invocation_timeout_seconds` |
|---|---|---|---|---|
| `example_research` | 25 | `true` | 4096 | 120 |
| `example_writer` | 25 | `true` | 4096 | 120 |
| `supervisor` | 15 (routing decisions need fewer steps than domain work) | `true` | 2048 | 180 (must cover the sum of whichever workflows it may invoke) |

All three folders — `agents/example_research/`, `agents/example_writer/`, `agents/supervisor/` — are meant to be deleted and replaced with real domain agents; the supervisor's routing mechanics stay useful regardless of which agents/workflows are actually registered underneath it.

## §16. Example Workflow Spec

`workflows/example_workflow/workflow.py::ExampleWorkflow(BaseWorkflow)`. `workflow_name -> WORKFLOW_EXAMPLE`. `_build_graph()` builds a three-node `StateGraph(WorkflowState)`:

```
START ──► [ example_research_node ] ──► [ example_writer_node ] ──► [ aggregator_node ] ──► END
              (ExampleResearchAgent)         (ExampleWriterAgent)      (builds WorkflowResult)
```

`NODE_EXAMPLE_RESEARCH` (calls `ExampleResearchAgent.invoke()`, writes `agent_outputs["example_research"]`) → `NODE_EXAMPLE_WRITER` (calls `ExampleWriterAgent.invoke()`, reading `agent_outputs["example_research"]` via `AgentInput.from_prior_outputs()` as input context, writes `agent_outputs["example_writer"]`) → `NODE_AGGREGATOR` (copies both results into `workflow_result: WorkflowResult`) → `END`. This is a strictly sequential, non-conditional graph by design (`WorkflowDocument.can_run_parallel = false`, `default_mode = WORKFLOW_MODE_SEQUENTIAL`) — a conditional early-exit edge (e.g. skip the writer node if the research node's `node_statuses` entry is `STATUS_ERROR`) is a documented, natural extension point (`WorkflowDocument.conditional_edges`, §6) but is not implemented in the shipped example, to keep the reference graph as simple as possible. This is the one workflow `SupervisorAgent` can route to out of the box (§15); its `run_workflow_example_workflow` tool is what the supervisor's adaptive routing calls when it decides this workflow is the right one for a given request.

## §17. Checkpointer Backend

`shared/db/beanie_init.py::init_checkpointer(settings, config: MemoryConfig) -> BaseCheckpointSaver`. Three-way dispatch:

- `config.backend == MEMORY_BACKEND_IN_MEMORY` **or** `settings.ENVIRONMENT == ENV_DEVELOPMENT` → `InMemorySaver()`. Either condition alone is sufficient.
- `config.backend == MEMORY_BACKEND_REDIS` → a Redis-backed `BaseCheckpointSaver` (verify current package name/version against LangGraph's supported checkpoint backends at implementation time), constructed from `settings.REDIS_URL`, wrapped in `CheckpointerInitError(ERR_CHECKPOINTER_INIT...)` on failure. Only for LangGraph thread checkpoints — does not replace MongoDB for the six collections in §6 or prompts (§19).
- Otherwise → `MongoDBSaver.from_conn_string(conn_string=settings.MONGODB_URI, db_name=settings.MONGODB_DB_NAME)`.

**Naming note:** some LangGraph package versions/docs refer to the async MongoDB saver class as `AsyncMongoDBSaver` rather than `MongoDBSaver` — verify the exact class name shipped by the pinned `langgraph-checkpoint-mongodb` version at implementation time (§22 governs the pin/refresh cadence); this spec uses `MongoDBSaver.from_conn_string(...)` as the reference call shape, matching the constructor pattern regardless of which exact class name the installed version exposes.

**Lifecycle:** the saver returned by `init_checkpointer()` is an async context manager under the hood — `factory.py` (§23) is responsible for entering it (`__aenter__`) once at process startup and holding the reference for the process lifetime, then calling `__aexit__` during graceful shutdown (the same shutdown sequence that calls `CompositeTracer.flush()`, §20). Agents/workflows never open or close the checkpointer themselves — it is injected already-open, per the constructor-injection rule (§24). The exact same saver instance is threaded to both consumers of it: passed as `checkpointer=` directly into `create_agent(...)` for every agent (§10), and into `.compile(checkpointer=...)` for every workflow's hand-built `StateGraph` (§13) — one shared instance, one shared `thread_id` keyspace, so an agent invoked standalone and the same agent invoked as a workflow node resume the identical conversation history if given the same `thread_id`.

Unselected backends' imports and branches are removed entirely, not left unreachable.

## §18. Streaming Contract

Two distinct, deliberately different streaming mechanisms coexist in this repo, and which one a given `astream()` call actually uses depends entirely on whether it's streaming an **agent** (`BaseAgent`, compiled via `create_agent()`, §10) or a **workflow** (`BaseWorkflow`, still a hand-built `StateGraph`, §13). Conflating the two, or defaulting an agent to the LangGraph-native contract "because it's simpler," is a bug, not a style choice — the two compiled objects genuinely expose different streaming surfaces.

**`BaseAgent.astream()` — the prescribed default for every agent.** Every `BaseAgent` wraps `self._graph.stream_events({"messages": [...]}, version=STREAM_EVENTS_VERSION)` (`STREAM_EVENTS_VERSION = "v3"`, §5) — this is the only streaming method a `create_agent()`-compiled `CompiledStateGraph` exposes at this level of abstraction, and it is a hard requirement, not a fallback: there is no `stream_mode="updates"` call anywhere in `BaseAgent`. `BaseAgent.astream()` iterates the returned event stream and translates each snapshot into this repo's existing `AgentStreamChunk`/`STREAM_EVENT_*` vocabulary (§5, §7) so every consumer downstream of `BaseAgent` — workflows, `fastapi-boilerplate`'s SSE/WebSocket transport — keeps working against the same envelope regardless of which underlying LangChain streaming primitive produced it:

```python
async def astream(self, input: AgentInput, config: dict | None = None) -> AsyncIterator[AgentStreamChunk]:
    lg_input = self._build_lg_input(input)
    lg_config = self._build_lg_config(input, config)
    async for snapshot in self._graph.astream_events(lg_input, config=lg_config, version=STREAM_EVENTS_VERSION):
        latest = snapshot["messages"][-1]
        if latest.tool_calls:
            for tc in latest.tool_calls:
                yield AgentStreamChunk(type=STREAM_EVENT_TOOL_CALL_START, tool_name=tc["name"], ...)
        elif getattr(latest, "content_blocks", None):
            for block in latest.content_blocks:
                if block["type"] == "text":
                    yield AgentStreamChunk(type=STREAM_EVENT_TOKEN, content=block["text"], ...)
        self._tracer.emit(TraceEvent(...))  # fire-and-forget, §20 — never awaited on this path
    final_output = await self._to_agent_output(state)  # includes structured_response if response_format was set, §7
    yield AgentStreamChunk(type=STREAM_EVENT_DONE, final_output=final_output)
```

One `STREAM_EVENT_AGENT_STEP` chunk is still emitted per underlying LangGraph step regardless of content type, for parity with existing consumers that count/display steps rather than tokens. The final chunk of every `BaseAgent.astream()` call is always `STREAM_EVENT_DONE` carrying the complete `final_output: AgentOutput` (including `structured_response` when the agent declares a `response_format`, §7). `SkillMiddleware`'s `STREAM_EVENT_SKILL_LOAD` chunks (§11) are emitted from within its `before_model`/`wrap_tool_call` hooks and merged into this same stream by `BaseAgent`, not raised as a separate channel.

**`BaseWorkflow.astream()` — the LangGraph-native escape hatch, and the *correct* default there.** As established in §13, a workflow's compiled graph is a hand-built `StateGraph`, not a `create_agent()` output, and has no `stream_events()` method at all. `BaseWorkflow.astream()` therefore uses `STREAM_MODE = "updates"`, `STREAM_VERSION = "v2"` (§5) passed to `graph.astream(stream_mode=STREAM_MODE, version=STREAM_VERSION)`, exactly as this repo's streaming contract worked before `create_agent()` was adopted for agents — this has not changed and is not being deprecated. Every streamed chunk has `chunk["type"] == "updates"` with `chunk["data"]` keyed by step/node name; a workflow additionally streams `STREAM_EVENT_WORKFLOW_START`, `STREAM_EVENT_WORKFLOW_NODE_START`/`STREAM_EVENT_WORKFLOW_NODE_END` (per node, wrapping that node's internal `agent.invoke()` call — the workflow layer does not re-stream an individual agent's own tokens by default, only its start/end and status), `STREAM_EVENT_WORKFLOW_END`, then `STREAM_EVENT_DONE`.

Every `AgentStreamChunk` — whether produced by `BaseAgent.astream()`'s `stream_events()` translation or `BaseWorkflow.astream()`'s native `updates` translation — can be converted to an `Activity` via `.to_activity()` (§7) for SSE/WebSocket delivery, using the identical envelope either way. This is precisely why the translation step in `BaseAgent.astream()` exists: it lets two structurally different LangChain/LangGraph streaming primitives present one unified contract to everything above them. Delivering that unified `Activity` stream over a transport is `fastapi-boilerplate`'s responsibility, not this repo's.

## §19. Configurable Prompts

**Pinned to MongoDB.** Prompt text lives in `AgentConfigDocument.prompt` (a `PromptConfig`), a Beanie document, resolved via `SharedPromptStore` with an in-memory cache. Independent of the `checkpointer` choice (§17) — even with `checkpointer: redis` or `in_memory`, prompts are still read from and written to MongoDB. Seed defaults live in each agent's own module, marked `# DEFAULT — overridden by AgentConfigDocument.prompt once seeded` (and populated at seed time by `SeederService`, §25). `SupervisorAgent`'s `routing_instructions` field is what governs `ROUTING_STRATEGY_ADAPTIVE` decisions (§15) — it is not a separate mechanism from the rest of `PromptConfig`. No prompt string anywhere else in source, ever. `BaseAgent.build()` (§10) calls `await self._prompt_store.build_system_prompt(self.agent_name)` and passes the result straight through as `create_agent(system_prompt=..., ...)` — a plain string, matching `create_agent()`'s `system_prompt: str | SystemMessage | None` parameter exactly; there is no intermediate transformation between what `SharedPromptStore` assembles and what the compiled agent actually receives.

**`SharedPromptStore` — full method surface, including hot-reload:**

```python
class SharedPromptStore:
    def __init__(self, config_repository: "ConfigRepository") -> None: ...

    async def get_prompt_config(self, agent_name: str) -> PromptConfig:
        """Fetch the full PromptConfig for an agent, cached. Raises ERR_AGENT_CONFIG_NOT_FOUND if unseeded."""

    async def get_fragment(self, agent_name: str, key: str) -> str:
        """
        Fetch one PromptConfig field by its PROMPT_KEY_* constant (§5), e.g.
        get_fragment(AGENT_SUPERVISOR, PROMPT_KEY_ROUTING). Raises ERR_PROMPT_FRAGMENT_NOT_FOUND
        if key is not one of VALID_PROMPT_KEYS.
        """

    async def build_system_prompt(self, agent_name: str) -> str:
        """Assembles base + constraints + tools_intro + context_preamble + output_contract, in that order."""

    async def update_fragment(self, agent_name: str, key: str, value: str, actor: str) -> None:
        """
        HOT-RELOAD: writes the new fragment value directly to AgentConfigDocument.prompt in MongoDB,
        invalidates this agent's cache entry, and logs LOG_SHARED_PROMPT_HOT_RELOAD. The next
        build_system_prompt(agent_name) call (e.g. via a subsequent reload_skills(), §10) picks up
        the change WITHOUT a process restart. This is the mechanism an admin tool would call to tune
        an agent's behavior live — the alternative to editing agent source and redeploying.
        """

    def invalidate(self, agent_name: str) -> None:
        """Drop this agent's cached PromptConfig/system prompt, forcing a re-fetch on next access."""

    def invalidate_all(self) -> None:
        """Drop every agent's cached prompt — used after a bulk config migration/seed re-run (§25)."""
```

## §20. Observability — Zero-Latency Contract

The observability layer must add **no synchronous latency** to any agent or workflow invocation, under any configuration, including with `platform_observability=none` all the way up to both axes enabled simultaneously. This is a hard contract, not a best-effort goal:

- `CompositeTracer.emit(event)` is **synchronous but non-blocking** — it schedules `asyncio.create_task(self._emit_all(event))` and returns immediately without awaiting it. `invoke()`/`astream()` call `emit()` and move on in the same statement; they never `await` a tracer call on the hot path.
- Per-backend failures inside `_emit_all()` are caught and logged as warnings via `asyncio.gather(..., return_exceptions=True)` — a slow or unreachable backend (Langfuse down, App Insights throttled, an OTLP collector unreachable) cannot slow down or fail any single invocation.
- The **only** blocking observability call anywhere in the codebase is `CompositeTracer.flush()`, and it is called exactly once, during graceful shutdown — never mid-request. It awaits all pending emit tasks with a 30-second timeout and logs (never raises) if that timeout is hit.
- `CompositeTracer(tracers=[])` (both axes set to `none`) is a fully supported, tested no-op configuration — `emit()` short-circuits immediately when `self.tracers` is empty, with no per-invocation overhead beyond that one `if` check.
- Worst-case impact of a completely unreachable observability stack is bounded: individual invocations are unaffected; only process shutdown is delayed, by at most the 30-second `flush()` timeout.
- **PHI/PII guard**: regardless of backend, raw `messages` content, `context`, and any field the agent's `ObservabilityConfig.emit_phi_fields` leaves `false` (the default) is stripped from the emitted `TraceEvent` before it reaches any backend — only structural metadata (token counts, durations, status, tool/skill names, model names) is emitted by default. Setting `emit_phi_fields=true` is an explicit, per-agent, auditable opt-in (the change itself goes through `AgentConfigDocument` and is therefore subject to the same audit trail as any other config mutation, §6).

Verification: the `--demo observability` scenario in `main.py` (§27) measures the wall-clock time of the `emit()` call itself (not the background task it schedules) and asserts it stays in the sub-millisecond range regardless of backend reachability — this is the concrete, runnable proof of the contract above, not just documentation of intent.

**Verify the Langfuse client surface against the installed SDK version at implementation time.** Langfuse's Python SDK made a breaking API change between v2 and v4: the v2 client-object methods `.trace()`, `.generation()`, and `.span()` were removed in v3/v4 in favor of an OTel-based model — `start_observation()`/`start_as_current_observation()` (context-manager style, mirroring `opentelemetry`'s own span API) is the v4 way to create a Langfuse observation. `langfuse_tracer.py` (§26 step 20) must be written against whichever major version is actually pinned in `requirements.txt`/`pyproject.toml` (§22) — do not assume the v2 `.trace()`/`.generation()`/`.span()` surface still exists just because older reference material (including this spec's own earlier drafts) may describe it that way. This is the same category of caveat as §8's LangChain provider-prefix table and the LiteLLM Proxy config note: pin the version, then read that version's actual client API before writing the integration, rather than coding against a remembered API shape.

## §21. Settings & .env.example

`shared/config/settings.py::Settings(BaseSettings)`. **A secrets provider is mandatory, in every environment, with no exception and no "none" value — this cannot be emphasized too strongly.** `SECRETS_PROVIDER` always resolves to one of the four real providers (§4, §8); local development is not an exemption, and never has been — see §8's local-dev-vs-deployed credential subsection and §28's setup walkthrough, both of which are hard requirements, not optional convenience steps. **Only the active secrets provider's own connection config belongs in `.env`** — e.g. `AZURE_KEY_VAULT_URL`, never `ANTHROPIC_API_KEY`'s actual value. Every other secret field declared on `Settings` starts as an empty placeholder and is populated **in memory, at process startup, by `resolve_secrets()`** (§8) reading from the configured vault — it is never read from `.env` for that field, in any environment, and must never be typed into `.env`/`.env.example` as a real value under any circumstances, including "just for local testing." A `.env` file with a real API key value in it is a policy violation of this spec, not a convenience shortcut. `model_config = SettingsConfigDict(env_file=".env", case_sensitive=True, extra="ignore")`.

Always-present fields: `MONGODB_URI, MONGODB_DB_NAME, MONGODB_MAX_POOL_SIZE, MONGODB_MIN_POOL_SIZE, MONGODB_CONNECT_TIMEOUT_MS, LANGGRAPH_CHECKPOINTS_COLLECTION, DEFAULT_LLM_PROVIDER, MEMORY_BACKEND, STREAM_MODE, STREAM_VERSION, WORKFLOW_ENABLED, WORKFLOW_DEFAULT_MODE, WORKFLOW_PARALLEL_MAX_CONCURRENCY, AUTO_SEED_PROMPTS, ENVIRONMENT, PACKAGE_VERSION, LOG_LEVEL`. `ENVIRONMENT` is one of `development` / `staging` / `production` (`VALID_ENVIRONMENTS`, §5) — `staging` behaves like `production` for every purpose except that it is a legitimate target for the CI/CD pipeline's pre-production deployment stage (§29).

Every field below is a real field on `Settings` at all times — since every provider ships as real
code (§4, v0.6.0), there is no "only the selected option's fields exist" behavior anymore. Which
block is actually *used* at runtime is controlled entirely by `SECRETS_PROVIDER` /
`OBJECT_STORAGE_PROVIDER` / `CHECKPOINTER` / `LLM_ROUTING` / `LLM_OBSERVABILITY` /
`PLATFORM_OBSERVABILITY` (§4) — an unused block's fields are simply left blank/default in `.env`.

| Provider/axis value | Settings fields (present in `.env.example` regardless of which axis value is active) |
|---|---|
| `SECRETS_PROVIDER=azure_keyvault` | `AZURE_KEY_VAULT_URL` |
| `SECRETS_PROVIDER=aws_secrets_manager` | `AWS_SECRETS_MANAGER_REGION`, `AWS_SECRETS_MANAGER_PREFIX` |
| `SECRETS_PROVIDER=gcp_secret_manager` | `GCP_SECRET_MANAGER_PROJECT_ID` |
| `SECRETS_PROVIDER=hashicorp_vault` | `VAULT_ADDR`, `VAULT_ROLE_ID`, `VAULT_SECRET_ID` |
| `OBJECT_STORAGE_PROVIDER=azure_blob` | `AZURE_BLOB_ACCOUNT_URL`, `AZURE_BLOB_CONNECTION_STRING`, `AZURE_BLOB_USE_MANAGED_IDENTITY`, `SKILL_DOC_DEFAULT_CONTAINER`, `SKILL_DOC_CACHE_TTL_SECONDS`, `SKILL_DOC_HTTP_TIMEOUT_SECONDS` |
| `OBJECT_STORAGE_PROVIDER=aws_s3` | `AWS_S3_BUCKET`, `AWS_REGION` |
| `OBJECT_STORAGE_PROVIDER=gcp_cloud_storage` | `GCP_GCS_BUCKET`, `GCP_PROJECT_ID` |
| `OBJECT_STORAGE_PROVIDER=minio` | `MINIO_ENDPOINT_URL`, `MINIO_ACCESS_KEY`, `MINIO_SECRET_KEY`, `MINIO_BUCKET` |
| `CHECKPOINTER=redis` | `REDIS_URL`, `REDIS_TTL_SECONDS` |
| Anthropic (per-agent `LLMConfig.provider=anthropic`) | `ANTHROPIC_API_KEY`, `DEFAULT_LLM_MODEL` |
| OpenAI (`LLMConfig.provider=openai`) | `OPENAI_API_KEY`, `OPENAI_DEFAULT_MODEL` |
| Azure OpenAI (`LLMConfig.provider=azure_openai`) | `AZURE_OPENAI_API_KEY`, `AZURE_OPENAI_ENDPOINT`, `AZURE_OPENAI_API_VERSION`, `AZURE_OPENAI_DEPLOYMENT_NAME` |
| AWS Bedrock (`LLMConfig.provider=aws_bedrock`) | `AWS_REGION` (shared with S3 if both are in use) |
| GCP Vertex AI (`LLMConfig.provider=gcp_vertex_ai`) | `GCP_PROJECT_ID` (shared with GCS if both are in use), `GCP_VERTEX_LOCATION` |
| Ollama self-hosted (`LLMConfig.provider=ollama_self_hosted`) | `OLLAMA_BASE_URL` |
| `LLM_ROUTING=litellm_auto_router` | `LITELLM_PROXY_BASE_URL`, `LITELLM_PROXY_API_KEY` |
| `LLM_OBSERVABILITY=langfuse` | `LANGFUSE_ENABLED`, `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`, `LANGFUSE_HOST`, `LANGFUSE_TRACE_LEVEL` |
| `PLATFORM_OBSERVABILITY=appinsights` | `APPINSIGHTS_ENABLED`, `APPINSIGHTS_CONNECTION_STRING`, `APPINSIGHTS_TRACE_LEVEL` |
| `PLATFORM_OBSERVABILITY=aws_cloudwatch` | `AWS_CLOUDWATCH_LOG_GROUP` |
| `PLATFORM_OBSERVABILITY=gcp_cloud_monitoring` | (uses `GCP_PROJECT_ID`) |
| `PLATFORM_OBSERVABILITY=otel_prometheus` | `OTEL_EXPORTER_OTLP_ENDPOINT` |
| always | `EMIT_PHI_FIELDS`, `MONGO_TRACES_ENABLED` |

Every field above ships in `.env.example`, always — there is no conditional rendering. If you've
trimmed unused provider files out of your clone (§4), delete the matching block from your own
`.env`/`.env.example` too, but that is a manual cleanup step you choose to take, not something the
file's structure depends on. `Settings.apply_secrets(provider)` maps the active secrets provider's
native secret names to these fields; every secret field must have a mapping entry or it silently
stays empty. **For the LLM-provider API-key fields specifically** (`ANTHROPIC_API_KEY`,
`OPENAI_API_KEY`, `AZURE_OPENAI_API_KEY`, `LITELLM_PROXY_API_KEY`), `apply_secrets()` must also
write the resolved value into `os.environ`, in addition to the `Settings` attribute — see §8's
"`resolve_secrets()` must export API-key-shaped secrets to `os.environ`" paragraph for exactly why
(`init_chat_model`'s underlying provider clients read these directly from the process environment,
with no `api_key=` kwarg passed). Setting only the `Settings` attribute and stopping there is an
incomplete implementation of this mapping, not a valid alternative to it.

**`.env.example`** (every field present; the active axis values shown are this repo's defaults —
`SECRETS_PROVIDER=azure_keyvault`, `OBJECT_STORAGE_PROVIDER=azure_blob`, `CHECKPOINTER=mongodb`,
`LLM_ROUTING=direct`, `LLM_OBSERVABILITY=langfuse`, `PLATFORM_OBSERVABILITY=none`, with all three
example-domain agents inheriting `LLMConfig`'s class default, `azure_openai` — §25's seed table
does not currently override provider per agent, see §25 and the `.env.example` LLM-providers
comment below for the full explanation):

```dotenv
# ══════════════════════════════════════════════════════════════════════════
# mhlabs_agents — environment configuration
#
# Every provider/backend axis below is real, working code regardless of which
# value you set here (§4) — set SECRETS_PROVIDER / OBJECT_STORAGE_PROVIDER /
# CHECKPOINTER / LLM_ROUTING / LLM_OBSERVABILITY / PLATFORM_OBSERVABILITY to
# whichever value you're actually running, and only fill in that block's
# fields; leave the other providers' blocks blank (or delete them, along with
# the matching source file, if you've trimmed a provider out per §4 STEP 4).
#
# Only the active SECRETS PROVIDER's own connection config belongs here in a
# real deployment. Every other secret (API keys, connection strings) is
# resolved at startup by resolve_secrets() (§8) from whichever provider is
# configured below — do not commit real API keys to this file.
# ══════════════════════════════════════════════════════════════════════════

# ── Core ──────────────────────────────────────────────────────────────────
ENVIRONMENT=development
PACKAGE_VERSION=0.1.0
LOG_LEVEL=INFO

# ── MongoDB (hard dependency — always required, §6) ────────────────────────
MONGODB_URI=mongodb://localhost:27017
MONGODB_DB_NAME=mhlabs_agents
MONGODB_MAX_POOL_SIZE=50
MONGODB_MIN_POOL_SIZE=5
MONGODB_CONNECT_TIMEOUT_MS=5000
LANGGRAPH_CHECKPOINTS_COLLECTION=langgraph_checkpoints

# ── Checkpointer — set CHECKPOINTER to mongodb | redis | in_memory ─────────
CHECKPOINTER=mongodb
MEMORY_BACKEND=mongodb
REDIS_URL=
REDIS_TTL_SECONDS=86400

# ── Secrets provider — set SECRETS_PROVIDER to azure_keyvault |
#    aws_secrets_manager | gcp_secret_manager | hashicorp_vault ────────────
SECRETS_PROVIDER=azure_keyvault
# azure_keyvault (active default): local dev — run `az login` first,
# DefaultAzureCredential picks up your CLI session.
AZURE_KEY_VAULT_URL=https://<your-vault-name>.vault.azure.net/
# aws_secrets_manager (unused by default — fill in if you switch SECRETS_PROVIDER)
AWS_SECRETS_MANAGER_REGION=
AWS_SECRETS_MANAGER_PREFIX=
# gcp_secret_manager (unused by default)
GCP_SECRET_MANAGER_PROJECT_ID=
# hashicorp_vault (unused by default)
VAULT_ADDR=
VAULT_ROLE_ID=
VAULT_SECRET_ID=

# ── Object storage provider — set OBJECT_STORAGE_PROVIDER to azure_blob |
#    aws_s3 | gcp_cloud_storage | minio ─────────────────────────────────────
OBJECT_STORAGE_PROVIDER=azure_blob
# azure_blob (active default)
AZURE_BLOB_ACCOUNT_URL=https://<your-account>.blob.core.windows.net/
AZURE_BLOB_CONNECTION_STRING=
AZURE_BLOB_USE_MANAGED_IDENTITY=false
SKILL_DOC_DEFAULT_CONTAINER=skill-docs
SKILL_DOC_CACHE_TTL_SECONDS=300
SKILL_DOC_HTTP_TIMEOUT_SECONDS=10
# aws_s3 (unused by default)
AWS_S3_BUCKET=
AWS_REGION=
# gcp_cloud_storage (unused by default)
GCP_GCS_BUCKET=
GCP_PROJECT_ID=
# minio (unused by default)
MINIO_ENDPOINT_URL=
MINIO_ACCESS_KEY=
MINIO_SECRET_KEY=
MINIO_BUCKET=

# ── LLM providers — every provider below is real code; each AGENT's own
#    LLMConfig.provider (seeded per-agent by SeederService, §25) picks which
#    one it actually calls. §25's seed table does not currently override
#    provider/azure_deployment/azure_endpoint/azure_api_version per agent, so
#    all three example agents (research, writer, supervisor) inherit
#    LLMConfig's class default, azure_openai (§6) — populate the
#    AZURE_OPENAI_* block below for the example domain to actually run.
#    ANTHROPIC_API_KEY is still declared here since anthropic is one of the
#    six always-present providers (§4) and a real, valid choice for any agent
#    you seed to it yourself — it just isn't what the shipped example domain
#    uses out of the box. ─────────────────────────────────────────────────
DEFAULT_LLM_PROVIDER=azure_openai
ANTHROPIC_API_KEY=
DEFAULT_LLM_MODEL=claude-sonnet-5
OPENAI_API_KEY=
OPENAI_DEFAULT_MODEL=gpt-4o
AZURE_OPENAI_API_KEY=
AZURE_OPENAI_ENDPOINT=https://<your-resource>.openai.azure.com/
AZURE_OPENAI_API_VERSION=2024-10-21
AZURE_OPENAI_DEPLOYMENT_NAME=gpt-4o
# aws_bedrock (unused by default — reuses AWS_REGION above if also using S3)
# gcp_vertex_ai (unused by default — reuses GCP_PROJECT_ID above if also using GCS)
GCP_VERTEX_LOCATION=
# ollama_self_hosted (unused by default)
OLLAMA_BASE_URL=

# ── LLM routing — set LLM_ROUTING to direct | litellm_auto_router ──────────
LLM_ROUTING=direct
LITELLM_PROXY_BASE_URL=
LITELLM_PROXY_API_KEY=

# ── Workflow defaults ────────────────────────────────────────────────────────
WORKFLOW_ENABLED=true
WORKFLOW_DEFAULT_MODE=sequential
WORKFLOW_PARALLEL_MAX_CONCURRENCY=5

# ── Prompts ──────────────────────────────────────────────────────────────────
AUTO_SEED_PROMPTS=true

# ── Streaming ────────────────────────────────────────────────────────────────
STREAM_MODE=updates
STREAM_VERSION=v2

# ── MCP + dynamic skills — both real code always; these two flags are the
#    only "on/off" switches left, and they're runtime, not generation-time ──
MCP_ENABLED=true
DYNAMIC_SKILLS_ENABLED=true

# ── Observability — set LLM_OBSERVABILITY to langfuse | none, and
#    PLATFORM_OBSERVABILITY to none | appinsights | aws_cloudwatch |
#    gcp_cloud_monitoring | otel_prometheus ─────────────────────────────────
LLM_OBSERVABILITY=langfuse
LANGFUSE_ENABLED=true
LANGFUSE_PUBLIC_KEY=
LANGFUSE_SECRET_KEY=
LANGFUSE_HOST=https://cloud.langfuse.com
LANGFUSE_TRACE_LEVEL=full
PLATFORM_OBSERVABILITY=none
APPINSIGHTS_ENABLED=false
APPINSIGHTS_CONNECTION_STRING=
APPINSIGHTS_TRACE_LEVEL=full
AWS_CLOUDWATCH_LOG_GROUP=
OTEL_EXPORTER_OTLP_ENDPOINT=
EMIT_PHI_FIELDS=false
MONGO_TRACES_ENABLED=true
```

Every axis's every value has a field block present above, always — trimming a provider you don't
need (§4 STEP 4) means deleting both its source file and its block here, but the file's structure
never depends on any generation-time selection to decide what to include.

## §22. pyproject.toml / requirements.txt Policy

**Reconciled with the source repo's actual, proven mechanism** (this project family's parent `CLAUDE.md` rule 8, and the real `healthcare_agents` repo's own §26a): the earlier draft of this section proposed floating `>=` version floors plus a separately generated lockfile. Comparing against how the source repo actually solves "always start on recent versions without losing reproducibility" shows a cleaner, already-battle-tested pattern, which this boilerplate now adopts as primary:

- **`requirements.txt`** uses **exact pins** (`package==X.Y.Z`) for every dependency, always — this is what actually gets installed to run or build this repo, so it must be fully reproducible on its own, with no separate lockfile artifact required.
- **`pyproject.toml[project.dependencies]`** also uses **exact pins** (`package==X.Y.Z`), mirroring `requirements.txt` entry-for-entry — this repo is the project, not a library published for third-party consumers to resolve against with floor constraints, so `pyproject.toml` and `requirements.txt` must always agree exactly, pin-for-pin, with zero drift between them.
- **"Always latest" is achieved through process, not through unpinned specifiers**: a documented, recurring "dependency refresh" story (mirroring the source repo's `US-026b`-style version-refresh pattern) periodically re-pins every entry in `requirements.txt` to whatever is currently latest-compatible on PyPI, and the matching pin in `pyproject.toml` is bumped to the identical version in the same commit. Between refreshes, both `requirements.txt` and `pyproject.toml` are fully reproducible, exactly-pinned artifacts — never a moving target.
- The floating-pin + generated-`requirements.lock.txt` idea from the earlier draft is **not deleted** as a concept, but is superseded as the *primary* mechanism: a team that prefers CI-generated lockfiles over a manual refresh story may still adopt that variant — note it here as a valid alternative, but the pattern this SPEC now prescribes by default is the source-validated exact-pin-plus-refresh-process approach, since it is what has actually run in production in the reference codebase.

**Example `pyproject.toml` dependency block** (illustrative — exact versions are refreshed per the process above, so treat these as placeholders to replace at implementation time, kept identical to the matching `requirements.txt` pins, not as floor constraints):

```toml
[project]
name = "mhlabs-agents"
version = "0.1.0"
requires-python = ">=3.11"
dependencies = [
    "langchain==0.3.0",
    "langchain-community==0.3.0",
    "langgraph==1.2.0",
    "langgraph-checkpoint==2.0.0",
    "langgraph-checkpoint-mongodb==1.0.0",
    "beanie==1.27.0",
    "pymongo==4.9.0",
    "pydantic==2.9.0",
    "pydantic-settings==2.6.0",
    "httpx==0.27.0",
    "tenacity==9.0.0",
    "structlog==24.4.0",
    "anyio==4.6.0",
    "uuid6==2024.7.0",
]
```

Since every provider ships as real code (§4, v0.6.0), there is no conditional-by-generation-choice
dependency list anymore — every package below is always in `requirements.txt`/`pyproject.toml`,
always installed by `pip install -r requirements.txt`, regardless of which `SECRETS_PROVIDER`/
`OBJECT_STORAGE_PROVIDER`/`CHECKPOINTER`/`LLM_ROUTING`/`LLM_OBSERVABILITY`/`PLATFORM_OBSERVABILITY`
value is active at runtime. A team that has trimmed a provider file out of `shared/` per §4 STEP 4
removes that provider's line from both manifests in the same commit as their own housekeeping —
this spec does not (and cannot) know in advance which provider a given clone will keep.

Core, always-needed regardless of any provider choice: `langchain, langchain-community, langgraph,
langgraph-checkpoint, langgraph-checkpoint-mongodb` (MongoDB is a hard dependency for every other
collection even when `CHECKPOINTER` picks a different thread-checkpoint backend, §6), `beanie,
pymongo`, `pydantic, pydantic-settings`, `httpx, tenacity`, `structlog`, `anyio`, `uuid6`.

Provider/backend packages, every one always present: `langchain-anthropic`, `langchain-openai`
(also used for the Azure OpenAI provider and for `LLM_ROUTING=litellm_auto_router`),
`langchain-aws`, `langchain-google-vertexai`, `langchain-ollama` (the six LLM providers);
`langchain-mcp-adapters`, `mcp`; `restrictedpython`; `azure-identity`, `azure-keyvault-secrets`,
`boto3` (covers `aws_secrets_manager`/`aws_s3`/minio-as-S3-compatible), `google-cloud-secret-manager`,
`hvac` (the four secrets providers); `azure-storage-blob`, `google-cloud-storage` (the object
storage providers not already covered by `boto3`); a Redis LangGraph checkpoint package; `langfuse`;
`azure-monitor-opentelemetry`; `google-cloud-monitoring`, `google-cloud-logging`;
`opentelemetry-sdk`, `opentelemetry-exporter-otlp`; `watchtower` or equivalent (the observability
backends).

`requirements-dev.txt` begins with `-r requirements.txt` and adds only dev/test tooling (`ruff`, `mypy`, `pip-tools` or `uv`, etc.) — never runtime packages.

## §23. Factory Functions

A single `factory.py` wires the whole dependency graph at process start, in this order: `resolve_secrets(settings)` using the selected `BaseSecretsProvider` (unconditional, first) → `init_beanie_db(settings)` → `init_checkpointer(settings, memory_config)` (§17) → build the selected `BaseBlobStorageProvider` → build `CompositeTracer` from the selected `llm_observability`/`platform_observability` backends → build `LLMProviderFactory(settings)` (and, if `llm_routing=litellm_auto_router`, verify the proxy is reachable before proceeding) → (if `mcp_enabled`) build `MCPServerRegistry()` + `MCPClientFactory(...)` → build `SharedPromptStore` (§19) → build `SharedToolRegistry()` (§9) → build each agent (`SkillRegistry` per agent, assemble its `_middleware()` list — `SkillMiddleware` plus the five core `langchain.agents.middleware` instances, §10 — then `.build()`, which calls `create_agent(...)` and registers the agent's assembled tools into the shared registry) → build each workflow (`.build()`, still `.compile(checkpointer=...)` on a hand-built `StateGraph`, §13) → register workflows in `WorkflowRegistry` (which also registers their tools into `SharedToolRegistry`) → build `SupervisorAgent` last (it depends on workflow tools already being registered). `main.py` calls this same factory — no second, divergent bootstrap path.

**Explicit per-component factory function signatures** (all in `factory.py`, all async, all pure composition — no business logic):

```python
async def create_example_research_agent(settings: Settings, deps: "SharedDeps") -> ExampleResearchAgent: ...
async def create_example_writer_agent(settings: Settings, deps: "SharedDeps") -> ExampleWriterAgent: ...
async def create_supervisor_agent(
    settings: Settings, deps: "SharedDeps", workflow_registry: WorkflowRegistry
) -> SupervisorAgent: ...
async def create_example_workflow(
    settings: Settings, deps: "SharedDeps", agents: dict[str, BaseAgent]
) -> ExampleWorkflow: ...

async def create_full_system(
    settings: Settings,
) -> tuple[SupervisorAgent, dict[str, BaseAgent], dict[str, BaseWorkflow]]:
    """
    Runs the full wiring order described above end-to-end and returns
    (supervisor, {agent_name: agent}, {workflow_name: workflow}) — the one
    entry point main.py (§27) and fastapi-boilerplate's app startup both call.
    `SharedDeps` bundles every shared, constructor-injected collaborator
    (checkpointer, tracer, tool_registry, prompt_store, mcp_client_factory,
    secrets provider, blob storage provider) built once and threaded through
    every create_*_agent/create_*_workflow call above.
    """
```

## §24. SOLID/OOP Constraints

| Principle | Enforcement in this codebase |
|---|---|
| **S — Single Responsibility** | `BaseAgent` orchestrates one agent's graph; `SkillRegistry` only resolves which skills are active; `SkillDocLoader` only fetches document content; `SkillRepository` only persists/audits skill CRUD. No class does two of these jobs. |
| **O — Open/Closed** | Adding a new agent means adding a folder under `agents/`, a result model to the `AgentResult` union (§7), and constants (§5) — `shared/` is never touched. Adding a new workflow the supervisor can route to means registering it in `WorkflowRegistry` (§14) — `SupervisorAgent` needs zero code changes, since it discovers workflow tools through `SharedToolRegistry.get_for_agent()` (§9). |
| **L — Liskov Substitution** | Any `BaseSecretsProvider`/`BaseBlobStorageProvider`/`BaseTracer`/`BaseSkill`/`BaseAgent`/`BaseWorkflow` concrete implementation is swappable for another without the calling code changing — this is what makes it safe for a team to delete a provider file it doesn't need (§4) by hand, without touching `shared/`. |
| **I — Interface Segregation** | `BaseSkill` doesn't force `BaseAgent`-shaped methods onto skills; `BaseTracer` exposes only `emit()`/`flush()`, not a full observability SDK surface; `WorkflowToolAdapter` exposes only what's needed to present a workflow as a tool, not the workflow's full internal API. |
| **D — Dependency Inversion** | Every class in `shared/` and `agents/`/`workflows/` depends on an ABC or a Pydantic model passed via its constructor, never on a concrete class it constructs itself or a module-level singleton — `factory.py` (§23) is the one place concrete types are chosen and wired. |

**Middleware composition is a second, orthogonal instance of Open/Closed and Liskov, layered on top of the table above.** Every entry in a `BaseAgent`'s `_middleware()` list (§10) — `SkillMiddleware` and the five core `langchain.agents.middleware` classes — is a genuine `AgentMiddleware` subclass implementing the same `before_model`/`after_model`/`wrap_tool_call` hook contract; `create_agent(middleware=[...])` never inspects which concrete middleware it received, only that each one honors that contract. Adding a new cross-cutting concern to every agent (a new guardrail, a new fault-tolerance policy) means adding one more `AgentMiddleware` to the list this repo assembles in `factory.py` — never modifying `BaseAgent` itself, and never modifying any individual agent's own class body.

One abstract base per concern — `BaseAgent`, `BaseSkill`, `BaseWorkflow`, `BaseTracer`, `BaseSecretsProvider`, `BaseBlobStorageProvider` — no concrete class skips its ABC. Constructor injection only; no service reaches for a global singleton or constructs its own collaborators; every dependency is built once, in `factory.py` (§23), and passed in.

## §25. SeederService — MongoDB Seeding

**Purpose.** Every collection in §6 that agents/workflows depend on at build time (`agent_configs`, `skills`, `workflows`) must exist and be populated *before* `factory.py` (§23) runs — an agent whose `AgentConfigDocument` hasn't been seeded fails immediately and loudly (`ERR_AGENT_CONFIG_NOT_FOUND`, §5) rather than falling back to some in-code default, because prompts/config are pinned to MongoDB as the single source of truth (§19) and no shadow default path is allowed to exist in source. `SeederService` is the one, idempotent mechanism that populates these collections — for local dev bootstrap, for CI's `main.py --demo all` run (§27), and for standing up a fresh environment.

**A real lesson baked into this design**: the source `healthcare_agents` repo hit a production bug where a seeding script omitted `AgentConfigDocument.agent_name`/`display_name`/`description` — fields with **no Pydantic defaults** — causing a silent validation failure that only surfaced at first agent build. `SeederService` (below) therefore treats those three fields as required, explicit arguments to `seed_agent_configs()`, never optional kwargs with a fallback, and raises `SeedMissingRequiredFieldError(ERR_SEED_MISSING_REQUIRED_FIELD...)` immediately if a caller's seed table omits any of them — fail at seed time, in a loud and specific way, not at first use three layers away.

```python
class SeedReport(BaseModel):
    collection: str
    inserted: int = 0
    skipped_existing: int = 0
    errors: list[str] = []

class SeederService:
    def __init__(
        self,
        config_repository: "ConfigRepository",
        skill_repository: "SkillRepository",
        workflow_repository: "WorkflowRepository",
        settings: Settings,
    ) -> None: ...

    async def seed_all(self, actor: str = "system") -> list[SeedReport]:
        """Runs seed_agent_configs(), seed_skills(), seed_workflows() in that order, returns one SeedReport each."""

    async def seed_agent_configs(self, actor: str = "system") -> SeedReport:
        """
        Upserts one AgentConfigDocument per entry in the required-fields table below.
        Idempotent: an agent_name that already has a document is left untouched and
        counted in skipped_existing — seeding never silently overwrites a config an
        operator may have already customized in Mongo.
        """

    async def seed_skills(self, actor: str = "system") -> SeedReport:
        """Upserts the two builtin SkillDocuments below (is_builtin=True), same idempotency rule."""

    async def seed_workflows(self, actor: str = "system") -> SeedReport:
        """Upserts the one builtin WorkflowDocument below (is_builtin=True), same idempotency rule."""
```

**Required-field seed table — `agent_configs`** (every row below is a mandatory, explicit argument; there is no fallback default for any of these three fields at the Document level):

| `agent_name` | `display_name` | `description` |
|---|---|---|
| `example_research` | "Example Research Agent" | "Gathers findings and sources for a research request via web_search (stub)." |
| `example_writer` | "Example Writer Agent" | "Drafts a written summary from prior research findings via draft_summary (stub)." |
| `supervisor` | "Supervisor Agent" | "Routes requests to one or more registered workflows, adaptively or on explicit instruction." |

Every seeded `AgentConfigDocument` also gets its `llm`/`memory`/`observability`/`mcp` sub-models at their class defaults except the per-agent overrides listed in the seed configuration table in §15 (`graph_recursion_limit`, `llm.streaming`, `llm.max_tokens`, `invocation_timeout_seconds`), and a `prompt.base` value copied from that agent's own module-level `# DEFAULT` constant (§19) — never left blank, since `PromptConfig.base` has no default and a blank system prompt would compile but produce a useless agent.

**Why `SeederService` needs `settings: "Settings"` injected.** `LLMConfig`'s class default provider is `azure_openai` (§6), and `AzureChatOpenAI` construction requires `azure_deployment`/`azure_endpoint`/`azure_api_version` to be non-empty — these three fields have no sensible hardcoded default (they're environment-specific), so `seed_agent_configs()` must populate each seeded `AgentConfigDocument.llm.azure_deployment`/`azure_endpoint`/`azure_api_version` from the equivalent `Settings` fields (already resolved via `resolve_secrets()`, §8) at seed time, not leave them at empty-string/`None` class defaults. Omitting this — seeding `LLMConfig` with its bare class defaults and no `Settings`-sourced values — is what caused `AzureChatOpenAI` construction to crash at first agent build in practice; `settings` is a required constructor argument for exactly this reason, not an optional convenience.

**Seeded `SkillDocument` defaults:**

| `name` | `agent_name` | `is_builtin` | `tool_code` | `doc_source` |
|---|---|---|---|---|
| `web_search` | `example_research` | `true` | `None` (no-op stub tool, directs to `load_skill`) | `object_storage` |
| `draft_summary` | `example_writer` | `true` | `None` | `object_storage` |

**Seeded `WorkflowDocument`:** `workflow_name=example_workflow`, `is_builtin=true`, `agent_names=["example_research", "example_writer"]`, `node_order=["example_research_node", "example_writer_node", "aggregator_node"]`, `default_mode=WORKFLOW_MODE_SEQUENTIAL`, `can_run_parallel=false`.

`main.py`'s `--demo all` (§27) calls `seed_all()` before any agent/workflow `--demo` scenario runs, so a completely fresh MongoDB instance is a valid starting point for the full verification suite — this is also how a new environment is bootstrapped in practice, before the first real deployment.

## §26. Implementation Order

Granular, one-file-per-step where practical — this is both the build sequence and, per §1, the execution backlog:

1. `shared/constants.py` (§5).
2. `shared/config/settings.py` (§21).
3. `shared/secrets/base_secrets_provider.py` + all four concrete providers (§4, §8) + `create_secrets_provider()`.
4. `shared/config/startup.py::resolve_secrets()` (§8).
5. `shared/models/pydantic_io.py` — `AgentInput`/`AgentOutput`/`AgentStreamChunk`/`SupervisorInput`, including `from_activity()`/`from_prior_outputs()` (§7).
6. `shared/models/activity.py` — `Activity`/`ActivitySet`/`ChannelAccount`/`ConversationAccount`/`Attachment` (§7).
7. `shared/models/agent_config_document.py` — `LLMConfig` (with `as_model_string()`), `MemoryConfig`, `SkillFeatureFlag`, `ObservabilityConfig`, `MCPConfig`, `PromptConfig`, `AgentConfigDocument` (§6).
8. `shared/models/skill_document.py`, `shared/models/skill_version_document.py` (§6).
9. `shared/models/workflow_document.py` — including `WorkflowNodeConfig` (§6).
10. `shared/models/audit_log_document.py`, `shared/models/trace_document.py` — including `SkillCallRecord`/`LLMCallRecord` (§6).
11. `shared/db/beanie_init.py::init_beanie_db()` (§6).
12. `shared/db/beanie_init.py::init_checkpointer()` (§17).
13. `shared/db/repositories/config_repository.py`.
14. `shared/db/repositories/audit_repository.py`.
15. `shared/db/repositories/skill_repository.py` — full CRUD surface including pagination, `toggle_enabled`, `list_versions`, `rollback_to_version`, `invalidate_doc_cache`, and the `tool_code` security pre-filter (§12).
16. `shared/db/repositories/workflow_repository.py`.
17. `shared/db/seeder.py::SeederService` (§25).
18. `shared/storage/base_blob_storage_provider.py` + all four concrete providers (§4, §8) + `create_blob_storage_provider()`.
19. `shared/observability/base_tracer.py`, `tracer_composite.py` (§20).
20. All `llm_observability` backend file(s), always present (`langfuse_tracer.py`) (§4, §8, §20).
21. All `platform_observability` backend files, always present (§4, §8, §20).
22. `shared/llm/llm_provider_factory.py` (§8).
23. `litellm_config.yaml` + `shared/llm/litellm_router_client.py` — always built; only invoked when `LLM_ROUTING=litellm_auto_router` (§8).
24. `shared/mcp/mcp_registry.py`, `shared/mcp/mcp_client_factory.py`, `shared/mcp/mcp_tool_adapter.py` — always built; `MCPServerRegistry` only initializes any servers when `MCP_ENABLED=true`.
25. `shared/tools/shared_tool_registry.py` — full `ToolRegistration`/`SharedToolRegistry` surface including scoping/tags/enable-disable (§9).
26. `shared/skills/base_skill.py` (§11).
27. `shared/skills/dynamic_skill.py` — always built; only loaded by `SkillMiddleware` when `DYNAMIC_SKILLS_ENABLED=true` (§11, §12).
28. `shared/skills/skill_doc_loader.py` — all three `doc_source` backends with `tenacity` retry (§11).
29. `shared/skills/skill_registry.py` (§11).
30. `shared/skills/skill_middleware.py` (§11).
31. `shared/prompts/shared_prompt_store.py` — including `update_fragment()` hot-reload (§19).
32. `shared/agents/base_agent.py` — `build()`'s `create_agent(...)` call, `_middleware()`'s standard ordered list (`SkillMiddleware` + the five core `langchain.agents.middleware` classes), `invoke()`/`astream()` (§10, §18).
33. `shared/workflows/base_workflow.py` (§13).
34. `shared/workflows/workflow_node.py` — `make_*_node()` factories (§13).
35. `shared/workflows/workflow_tool_adapter.py`, `workflow_registry.py` (§14).
36. `factory.py` — shared dependency wiring plus all `create_*` functions (§23).
37. `agents/example_research/skills/web_search.py`, `agents/example_research/agent.py` (§15).
38. `agents/example_writer/skills/draft_summary.py`, `agents/example_writer/agent.py` (§15).
39. `workflows/example_workflow/nodes.py`, `workflows/example_workflow/workflow.py` (§13, §16).
40. `agents/supervisor/agent.py` (§15) — depends on step 39's workflow being registerable first.
41. `main.py` with the full demo-scenario set (§27) — the verification gate for every step above.
42. `shared/config/settings.py`'s remaining provider-selection fields + the small `if`/`elif`/`raise` factory function per axis in `shared/secrets/`, `shared/storage/`, `shared/db/` (§4, §23) — the runtime dispatch mechanism that replaced any generation-time scaffolding.
43. `.env.example` (§21).
44. `pyproject.toml`, `requirements.txt`, `requirements-dev.txt` (§22).
45. `azure-pipelines.yml` (§29).
46. `CLAUDE.md` for this repo — documenting the §22 pin-policy reconciliation explicitly, so a future contributor doesn't "fix" it back to the parent org's default without knowing this was a deliberate, source-validated choice.

## §27. main.py Spec — the sole verification mechanism

**Rules** (non-negotiable, mirroring the confirmed decision in §1/§3 to have no `tests/` directory):

- All test/demo data lives in `main.py` only — `SAMPLE_RESEARCH_REQUEST` and any other canned input, never imported by library code under `shared/`/`agents/`/`workflows/`.
- Every `demo_*` function is independently callable and independently useful as a runnable example of that abstraction — this file doubles as executable documentation, not just a CI gate.
- `main.py` reads configuration exclusively via `Settings()` (§21) — no hardcoded connection strings, no bypassing `resolve_secrets()`.
- Output goes through `structlog`, matching the rest of the codebase's logging style — no bare `print()` except for the deliberately human-readable summary lines each `demo_*` function prints at the end of its own run.
- `main.py` must exit non-zero on any unhandled exception from any `demo_*` function — this is what makes `python main.py --demo all` usable as a CI gate (§29) in the absence of `pytest`.

**Sample data** (defined at module level in `main.py`):

```python
SAMPLE_RESEARCH_REQUEST: dict[str, Any] = {
    "messages": [{"role": "user", "content": "Summarize the current state of open-source LLM routing tools."}],
    "context": {"request_id": "demo-001"},
}
```

**Full structure** (illustrative — every `demo_*` function follows this shape: build via `factory.py`, invoke, print a human-readable summary, return nothing/raise on failure):

```python
import argparse
import asyncio
import structlog

from shared.config.settings import Settings
from shared.config.startup import resolve_secrets
from shared.models.pydantic_io import AgentInput, SupervisorInput
from shared.constants import WORKFLOW_EXAMPLE, ROUTING_STRATEGY_FORCED, STREAM_EVENT_DONE
import factory

logger = structlog.get_logger(__name__)


async def demo_secrets(settings: Settings) -> None:
    provider = await factory.build_secrets_provider(settings)
    await resolve_secrets(settings, provider)
    logger.info("demo.secrets.complete", resolved=list(provider._cache.keys()))


async def demo_seed(settings: Settings) -> None:
    reports = await factory.build_seeder(settings).seed_all()
    for report in reports:
        logger.info("demo.seed.report", collection=report.collection,
                    inserted=report.inserted, skipped=report.skipped_existing)


async def demo_research_agent(settings: Settings) -> None:
    supervisor, agents, workflows = await factory.create_full_system(settings)
    output = await agents["example_research"].invoke(AgentInput(**SAMPLE_RESEARCH_REQUEST))
    logger.info("demo.research_agent.complete", summary=output.result.summary)


async def demo_workflow(settings: Settings) -> None:
    supervisor, agents, workflows = await factory.create_full_system(settings)
    output = await workflows[WORKFLOW_EXAMPLE].invoke(AgentInput(**SAMPLE_RESEARCH_REQUEST))
    logger.info("demo.workflow.complete", node_statuses=output.result.node_statuses)


async def demo_supervisor_forced(settings: Settings) -> None:
    supervisor, agents, workflows = await factory.create_full_system(settings)
    result = await supervisor.invoke(SupervisorInput(
        **SAMPLE_RESEARCH_REQUEST, selected_workflow=WORKFLOW_EXAMPLE,
    ))
    logger.info("demo.supervisor_forced.complete", strategy=result.result.routing_strategy)


async def demo_observability(settings: Settings) -> None:
    tracer = await factory.build_tracer(settings)
    import time
    start = time.perf_counter()
    tracer.emit(factory.build_sample_trace_event())
    elapsed_ms = (time.perf_counter() - start) * 1000
    await tracer.flush()
    logger.info("demo.observability.complete", emit_call_ms=round(elapsed_ms, 3))


async def demo_structured_output(settings: Settings) -> None:
    supervisor, agents, workflows = await factory.create_full_system(settings)
    output = await agents["example_research"].invoke(AgentInput(**SAMPLE_RESEARCH_REQUEST))
    assert output.structured_response is not None, "response_format did not populate structured_response (§7)"
    assert isinstance(output.structured_response, agents["example_research"]._result_model())
    logger.info("demo.structured_output.complete", structured_response=output.structured_response.model_dump())


async def demo_streaming(settings: Settings) -> None:
    supervisor, agents, workflows = await factory.create_full_system(settings)
    event_types_seen: set[str] = set()
    async for chunk in agents["example_research"].astream(AgentInput(**SAMPLE_RESEARCH_REQUEST)):
        event_types_seen.add(chunk.type)
    assert STREAM_EVENT_DONE in event_types_seen, "astream() never yielded STREAM_EVENT_DONE (§18)"
    logger.info("demo.streaming.complete", event_types_seen=sorted(event_types_seen))


async def demo_middleware(settings: Settings) -> None:
    # Exercises each of the five core langchain.agents.middleware classes plus SkillMiddleware,
    # one at a time, confirming each actually intercepts what it's supposed to (§10):
    # ModelRetryMiddleware -> forces one transient failure, confirms a retry actually occurs;
    # ToolRetryMiddleware -> same, for a tool call; PIIMiddleware -> sends a prompt containing
    # a fake email address, confirms it's redacted before reaching the model; TodoListMiddleware
    # -> confirms a todo-list-shaped state field appears; HumanInTheLoopMiddleware -> confirms
    # invoking against an `interrupt_on`-configured tool actually pauses for approval rather than
    # executing immediately.
    supervisor, agents, workflows = await factory.create_full_system(settings)
    report = await factory.run_middleware_smoke_checks(agents["example_research"])
    for middleware_name, passed in report.items():
        logger.info("demo.middleware.check", middleware=middleware_name, passed=passed)
    assert all(report.values()), f"one or more middleware checks failed: {report}"


DEMO_SCENARIOS = {
    "secrets": demo_secrets,
    "seed": demo_seed,
    # "storage", "checkpointer", "mcp", "tools", "skills", "skills-crud",
    # "llm", "llm-router", "activity" follow the same one-function-per-scenario shape.
    "research-agent": demo_research_agent,
    # "writer-agent" follows the same shape as research-agent.
    "workflow": demo_workflow,
    "supervisor": demo_supervisor_forced,
    # a second supervisor scenario exercises ROUTING_STRATEGY_ADAPTIVE explicitly.
    "observability": demo_observability,
    "structured-output": demo_structured_output,
    "streaming": demo_streaming,
    "middleware": demo_middleware,
}


async def demo_all(settings: Settings) -> None:
    for name, fn in DEMO_SCENARIOS.items():
        logger.info("demo.all.running", scenario=name)
        await fn(settings)


def main() -> None:
    parser = argparse.ArgumentParser(description="mhlabs_agents demo/verification runner")
    parser.add_argument("--demo", required=True, choices=[*DEMO_SCENARIOS.keys(), "all"])
    args = parser.parse_args()
    settings = Settings()
    scenario = demo_all if args.demo == "all" else DEMO_SCENARIOS[args.demo]
    asyncio.run(scenario(settings))


if __name__ == "__main__":
    main()
```

**Prerequisites** (must hold before `python main.py --demo <anything other than secrets>` will succeed): a reachable MongoDB instance matching `MONGODB_URI`; the selected secrets provider reachable and populated (local dev: `az login` for `azure_keyvault`, or equivalent for the selected alternative); the selected object storage provider reachable if any `--demo` scenario touches skill docs; `--demo seed` run at least once against a fresh database before any agent/workflow/supervisor scenario, since those depend on seeded `AgentConfigDocument`/`SkillDocument`/`WorkflowDocument` records existing (§25).

**Full `--demo` scenario table:**

| `--demo` value | What it exercises |
|---|---|
| `secrets` | `resolve_secrets()` against the configured provider; prints which secret names resolved. |
| `seed` | Runs `SeederService.seed_all()` against a fresh database — the prerequisite for every scenario below (§25). |
| `storage` | Round-trip upload/download through the configured `BaseBlobStorageProvider`. |
| `checkpointer` | Round-trip a dummy thread checkpoint through the configured backend. |
| `mcp` | If `MCP_ENABLED=true`, connect to every registered MCP server and list tools; otherwise print that MCP is disabled and exit 0 (still a pass — this scenario never fails just because MCP is off). |
| `tools` | Print the full `SharedToolRegistry` catalog grouped by `tool_type`, confirming MCP/native/skill/workflow tools all appear, and exercising `get_for_agent()`/`get_by_tags()`. |
| `skills` | Build `SkillRegistry`; exercise `DynamicSkill` compile+sandbox happy path and one deliberately-broken `tool_code` (including one that trips the `SKILL_TOOL_CODE_BLOCKED_IMPORTS` pre-filter, §12). |
| `skills-crud` | Create, update, roll back, disable, and (soft) delete a skill via `SkillRepository`, printing the resulting `audit_logs`/`skill_versions` entries, including `list_versions()`/`invalidate_doc_cache()`. |
| `observability` | Emit one synthetic `TraceEvent`, call `flush()`, and print the measured `emit()` call latency to demonstrate the §20 zero-latency contract. |
| `llm` | Build the configured LLM client(s) and send one trivial prompt per configured provider. |
| `llm-router` | If `LLM_ROUTING=litellm_auto_router`, send one SIMPLE-tier and one COMPLEX/REASONING-tier prompt and print which underlying model handled each; otherwise print that direct routing is active and exit 0. |
| `activity` | Build a sample `AgentOutput`, convert via `.to_activity()`, reconstruct via `.from_activity()` — confirms the §7 round-trip is lossless. |
| `research-agent` | Build `ExampleResearchAgent`, `invoke()` and `astream()`. |
| `writer-agent` | Build `ExampleWriterAgent`, `invoke()` and `astream()` against a canned research result, exercising `AgentInput.from_prior_outputs()`. |
| `workflow` | Build `ExampleWorkflow`, `invoke()` and `astream()`, confirming the research→writer handoff. |
| `supervisor` | Build `SupervisorAgent`; run one `ROUTING_STRATEGY_FORCED` call, one `ROUTING_STRATEGY_ADAPTIVE` call, printing the routing decision each time — and one deliberately-invalid `selected_workflow` to confirm `WorkflowNotFoundError` raises before any LLM call. |
| `structured-output` | Invoke an agent with a `response_format` set (§7, §10) and assert `output.structured_response` is populated and correctly typed — proves `create_agent()`'s structured-output contract actually round-trips, not just that a schema is declared. |
| `streaming` | Consume `agent.astream()` (§18) end to end and assert `STREAM_EVENT_DONE` is the terminal chunk — proves the `stream_events(version="v3")` → `AgentStreamChunk` translation actually works, not just that `astream()` doesn't raise. |
| `middleware` | Exercise each of the five core `langchain.agents.middleware` classes plus `SkillMiddleware` (§10, §11) one at a time — forced retry, PII redaction, todo-list state, and a human-in-the-loop interrupt — and assert each one actually intercepted what it's supposed to, not merely that the agent still runs with it attached. |
| `all` | Every scenario above, in the order listed (seed first), stopping at the first failure. |

## §28. Real Services Contract

| Integration | Graceful degradation rule |
|---|---|
| MongoDB | Hard dependency, always — regardless of `checkpointer` choice (§6, §17). No degradation. |
| Secrets provider (selected) | Hard dependency in every environment — no bypass (§8). Fatal `StartupError` if required config is missing. See per-provider table below. |
| Object storage provider (selected) | Hard for `load_skill`/SKILL.md content; failure surfaces to that one `load_skill` call, not the whole agent. |
| Checkpointer backend (selected) | Hard dependency for thread continuity; connection failure at startup is fatal, not silently downgraded (only `ENVIRONMENT=development` downgrades, §17). |
| LLM provider(s) (selected, direct mode) | Hard dependency for any agent invocation — failures propagate as-is. |
| LiteLLM Proxy (if `llm_routing=litellm_auto_router`) | Hard dependency while this mode is active; the proxy has its own fallback/retry configuration, not duplicated here. |
| MCP servers | Soft dependency — `(None, [])` for agents with no registered servers; a registered server's connection failure raises loud at `build()` time, retried 3× with exponential backoff via `tenacity` before that failure is surfaced. |
| `llm_observability`/`platform_observability` backends (selected) | Soft dependency, always, per the §20 zero-latency contract. |
| Dynamic skills (RestrictedPython) | Soft per-skill — a single skill's compile/sandbox failure must not prevent the agent from building with its other skills. |
| Workflow tools consumed by `SupervisorAgent` | Soft in the sense that a missing/unregistered workflow simply isn't offered as a routing option; `ROUTING_STRATEGY_FORCED` against a workflow that doesn't exist raises `WorkflowNotFoundError` loud, not silently. |

**Secrets — concrete per-provider table** (which native secret name maps to which `Settings` field, and whether it's required for the process to start at all):

| Provider | Native secret name | Maps to `Settings` field | Required? |
|---|---|---|---|
| `azure_keyvault` | `mongodb-uri` | `MONGODB_URI` | Yes |
| `azure_keyvault` | `anthropic-api-key` | `ANTHROPIC_API_KEY` | Only if `anthropic` selected |
| `azure_keyvault` | `azure-openai-api-key` | `AZURE_OPENAI_API_KEY` | Only if `azure_openai` selected |
| `azure_keyvault` | `langfuse-secret-key` | `LANGFUSE_SECRET_KEY` | Only if `llm_observability=langfuse` |
| `aws_secrets_manager` | `{prefix}/mongodb-uri` | `MONGODB_URI` | Yes |
| `gcp_secret_manager` | `mongodb-uri` | `MONGODB_URI` | Yes |
| `hashicorp_vault` | `secret/data/mongodb#uri` | `MONGODB_URI` | Yes |

Minimum required secrets for any environment to start at all: `MONGODB_URI` plus at least one configured LLM provider's API key/credential. Everything else in the table is required only for whichever `SECRETS_PROVIDER`/`OBJECT_STORAGE_PROVIDER`/etc. value is actually active at runtime, per §21's field table.

**Local dev setup walkthrough — a HARD REQUIREMENT in every environment, not an optional convenience** (§4, §8, §21): there is no local-dev bypass of the active secrets provider, ever. Per §8's "Local-dev vs. deployed credentials" subsection:

- `azure_keyvault` (default): (1) `az login` to establish a CLI session `DefaultAzureCredential` picks up automatically; (2) confirm access with `az keyvault secret list --vault-name <your-vault-name>`; (3) ensure the secret names above exist in that vault; (4) set only `AZURE_KEY_VAULT_URL` in `.env` — nothing else in the secrets block.
- `aws_secrets_manager`: (1) `aws configure sso` (or select an existing named profile) to establish a session `boto3`'s default credential chain picks up automatically; (2) confirm access with `aws secretsmanager list-secrets`; (3) ensure the secret names exist under the configured prefix; (4) set only `AWS_SECRETS_MANAGER_REGION`/`AWS_SECRETS_MANAGER_PREFIX` in `.env`.
- `gcp_secret_manager`: (1) `gcloud auth application-default login` to establish ADC; (2) confirm access with `gcloud secrets list`; (3) ensure the secret names exist in that project; (4) set only `GCP_SECRET_MANAGER_PROJECT_ID` in `.env`.
- `hashicorp_vault`: (1) `vault login` to obtain a short-lived local CLI token (or set `VAULT_TOKEN` directly); (2) confirm access with `vault kv list secret/`; (3) ensure the secret paths exist; (4) set only `VAULT_ADDR` in `.env` — never `VAULT_TOKEN`, which is a per-developer local credential, not a shared `.env` value, and never `VAULT_ROLE_ID`/`VAULT_SECRET_ID` for local dev (those are the deployed AppRole path, §8).

In every case, step 4 is the same shape: only the provider's own connection info goes in `.env`; every actual secret value is resolved from the vault at startup, per §21's hardened language.

## §29. Azure DevOps CI/CD Pipeline

### Trigger Strategy

```
   PR opened/updated against develop/main
        │
        ▼
   ┌─────────────────────────┐
   │  PR Validation stage    │   ruff + mypy + `python main.py --demo all`
   │  (pr: develop, main)    │   (includes --demo seed against an ephemeral MongoDB)
   └───────────┬─────────────┘
               │ merge
               ▼
   Tag pushed matching v* on release/*
        │
        ▼
   ┌─────────────────────────┐      ┌──────────────────────────┐
   │        Build stage      │ ───► │       Publish stage       │
   │  build wheel, twine     │      │  twine upload to Azure    │
   │  check dist/*            │      │  Artifacts feed            │
   └─────────────────────────┘      └──────────────────────────┘
```

PRs never trigger Build/Publish — only a `v*` tag on a `release/*` branch does, and only after that branch's own PR Validation stage has already passed once (tags are not accepted on unvalidated commits).

### Pipeline Variables

| Variable | Source | Purpose |
|---|---|---|
| `pythonVersion` | Pipeline YAML literal | Python version for `UsePythonVersion@0` (e.g. `3.11`) |
| `artifactFeedName` | Pipeline YAML literal | Target Azure Artifacts feed for `twine upload` |
| `MONGODB_URI` | Pipeline variable group (secret) | Ephemeral test MongoDB connection string for `--demo all` in CI |
| `AZURE_KEY_VAULT_URL` (or the selected provider's equivalent) | Pipeline variable group (plain, not secret — it's a URL, not a credential) | Points CI's `resolve_secrets()` at a dedicated CI-scoped vault/secrets store, never production's — the pipeline authenticates to it via the service connection below, never a stored key/secret of its own |
| `TWINE_REPOSITORY_URL` | Derived from `artifactFeedName` at publish time | Where `twine upload` sends the built wheel |

**No long-lived secret authenticates this pipeline to the CI-scoped vault — this is the same principle §8 states for deployed workloads, applied to CI itself.** The `LintAndVerify` job runs under an Azure DevOps **ARM service connection configured with Workload Identity Federation** (Azure DevOps's federated-credential mechanism — the pipeline run exchanges a short-lived OIDC token for an Azure AD token, no client secret stored anywhere in Azure DevOps), granted `Key Vault Secrets User` on the CI-scoped vault only. `AzureCLI@2`/`AzureKeyVault@2` pipeline tasks (or, equivalently, `az login --service-principal --federated-token $(idToken)` in a script step) establish that identity before `resolve_secrets()` runs, so `DefaultAzureCredential` resolves it the same way it would resolve a deployed workload's managed identity (§8) — CI is simply another "deployed" context from the credential chain's point of view, not a special-cased local-dev-style exemption.

### Pipeline Stages

1. **Lint & Verify (PR-triggered)** — `ruff check .`, `mypy src/`, then `python main.py --demo all` as the verification gate (no `pytest` step — no `tests/` directory exists, §27). This stage running `--demo all` (which itself calls `--demo seed` first, §25/§27) means CI needs a real, reachable ephemeral MongoDB — provisioned via a pipeline-scoped container resource or a shared CI MongoDB instance, never production's.
2. **Build (tag-triggered)** — `python -m build` to produce a wheel, `twine check dist/*` to validate metadata before attempting upload.
3. **Publish (tag-triggered, depends on Build)** — `TwineAuthenticate@1` against `artifactFeedName`, then `twine upload --skip-existing dist/*` — `--skip-existing` makes re-running a publish stage after a partial failure safe (won't error on already-uploaded files).

### Pre-requisites

- An Azure Artifacts feed created for this package (or equivalent for another Azure DevOps org's artifact hosting) — `artifactFeedName` in the pipeline variables must match exactly.
- A service connection (or Azure Artifacts' built-in `TwineAuthenticate@1` token flow) granting the pipeline's identity **Contributor** access to that feed — no broader scope needed.
- A **separate** ARM service connection, configured with Workload Identity Federation (no stored client secret), granting `Key Vault Secrets User` on a CI-scoped Key Vault (or the equivalent role for whichever secrets provider is selected) — this is the identity `resolve_secrets()` runs under in CI, per the principle above.
- A pipeline variable group holding `MONGODB_URI` for the ephemeral test database (marked as a secret variable) and the selected secrets provider's own connection var (e.g. `AZURE_KEY_VAULT_URL` — plain, not secret, since it authenticates via the service connection above, not a stored key).
- Downstream projects consuming this package add the same Artifacts feed as a `pip` index URL (`--extra-index-url` pointing at the feed's PyPI-compatible endpoint) and `pip install mhlabs-agents==<version>`.

### `azure-pipelines.yml`

```yaml
trigger:
  branches:
    include: [refs/tags/v*]
  paths:
    exclude: ['*']  # tags only trigger Build/Publish; branch pushes alone do not

pr:
  branches:
    include: [develop, main]

variables:
  pythonVersion: '3.11'
  artifactFeedName: 'mhlabs_agents-feed'

stages:
  - stage: LintAndVerify
    condition: eq(variables['Build.Reason'], 'PullRequest')
    jobs:
      - job: LintAndVerify
        pool:
          vmImage: 'ubuntu-latest'
        steps:
          - task: UsePythonVersion@0
            inputs:
              versionSpec: '$(pythonVersion)'
          - script: pip install -r requirements-dev.txt
            displayName: 'Install dependencies'
          - script: ruff check .
            displayName: 'Lint (ruff)'
          - script: mypy src/
            displayName: 'Type check (mypy)'
          - task: AzureCLI@2
            displayName: 'Authenticate to CI-scoped Key Vault (Workload Identity Federation, no stored secret)'
            inputs:
              azureSubscription: 'ci-keyvault-federated-connection'  # the WIF-configured ARM service connection above
              scriptType: bash
              scriptLocation: inlineScript
              inlineScript: |
                # az login already established by the AzureCLI@2 task's own service-connection
                # federation — DefaultAzureCredential picks up this session identically to how it
                # would pick up az login locally or a managed identity when deployed (§8).
                python main.py --demo all
              env:
                MONGODB_URI: $(MONGODB_URI)
                AZURE_KEY_VAULT_URL: $(AZURE_KEY_VAULT_URL)
                ENVIRONMENT: development

  - stage: Build
    condition: startsWith(variables['Build.SourceBranch'], 'refs/tags/v')
    jobs:
      - job: Build
        pool:
          vmImage: 'ubuntu-latest'
        steps:
          - task: UsePythonVersion@0
            inputs:
              versionSpec: '$(pythonVersion)'
          - script: pip install build twine
            displayName: 'Install build tooling'
          - script: python -m build
            displayName: 'Build wheel'
          - script: twine check dist/*
            displayName: 'Validate package metadata'
          - publish: dist
            artifact: dist

  - stage: Publish
    dependsOn: Build
    condition: startsWith(variables['Build.SourceBranch'], 'refs/tags/v')
    jobs:
      - job: Publish
        pool:
          vmImage: 'ubuntu-latest'
        steps:
          - download: current
            artifact: dist
          - task: TwineAuthenticate@1
            inputs:
              artifactFeed: '$(artifactFeedName)'
          - script: |
              pip install twine
              twine upload --skip-existing -r $(artifactFeedName) --config-file $(PYPIRC_PATH) dist/*
            displayName: 'Publish to Azure Artifacts feed'
```

The PR-gated `main.py --demo all` step is a deliberate improvement over the reference codebase's own pipeline, which has no PR gate at all (`pr: none`) — this boilerplate treats "every PR runs the full verification suite" as non-negotiable, precisely because there is no `tests/` directory to fall back on; skipping this gate would mean nothing catches a regression before merge.

## §30. Open Items for Review

Confirm the exact Redis LangGraph checkpoint package/version at implementation time (§17, §22). Confirm the exact `auto_router`/`complexity_router` config schema against current LiteLLM Proxy docs before implementing (§8) — fast-moving feature (v1.94.x). Confirm whether `aws_cloudwatch` platform observability should use raw `boto3` or `watchtower` (§8, §20, §22). Confirm the dependency-refresh cadence in §22 (every merge to a release branch, or on a fixed schedule, or only on-demand) before writing the actual refresh-story runbook. Confirm whether `ROUTING_STRATEGY_ALL` should be reachable via `SupervisorInput` at all, or only via an internal smoke-test path, since running every workflow unconditionally has cost implications once real (non-stub) LLM calls are involved. Confirm the exact async checkpointer saver class name (`MongoDBSaver` vs `AsyncMongoDBSaver`, §17) against the pinned `langgraph-checkpoint-mongodb` version at implementation time. Confirm whether `SeederService` (§25) should be exposed as its own `--demo seed` idempotent re-run in normal operation, or gated behind an explicit `--force` flag once a real (non-example) domain's seed data carries actual business risk if accidentally re-applied.
