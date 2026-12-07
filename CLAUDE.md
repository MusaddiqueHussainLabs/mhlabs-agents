# Claude Code — mhlabs_agents

This file is read automatically by Claude Code at the start of every session.
It is the permanent contract between you and every engineer (human or AI) working in this repo.

This repository contains the `mhlabs_agents` framework, a reusable, domain-agnostic multi-agent Python package. This `CLAUDE.md` mirrors that repo's own governance file, adjusted for two deliberate differences that apply here and nowhere else in the project family: (1) there is no `tests/` directory — `main.py` is the verification gate (§27 below references `SPEC.md`'s own numbering); (2) `requirements.txt`/`pyproject.toml` versions are refreshed on a periodic cadence rather than pinned once at repo creation and left static — see `SPEC.md` §22 for the exact mechanism, which is fully reconciled with, not an exception to, rule 8 below.

---

## Non-negotiable rules (apply to every session, every story)

1. **Read `SPEC.md` completely** before writing a single line of code.
   The spec is the single source of truth — all 31 sections, not just the ones your story touches.
   Every pattern, every class name, every field name, every constant key, every error message
   template, every provider/backend and its runtime-selection field is defined there. If something
   is not in the spec, ask — do not invent.

2. **One story per session.** Implement exactly the scope of the assigned user story.
   Do not refactor adjacent files, do not add "nice to have" improvements,
   do not implement the next story speculatively, and do not scaffold a `tests/` directory —
   that decision is final (`SPEC.md` §1, §3, §27).

3. **Constants first.** Every English string (error messages, log event names,
   status literals, user-facing labels, prompt fragment keys) must live in
   `src/<package_name>/shared/constants.py`. Add the constant there first, then reference it.
   Never define a string inline — including in the per-provider factory functions (§4, §23)
   that dispatch on `Settings` values at runtime.

4. **Prompts from MongoDB.** All system prompt text lives in `AgentConfigDocument.prompt`
   (a `PromptConfig`), resolved via `SharedPromptStore` (`SPEC.md` §19). Seed defaults live in
   each agent's module, clearly marked `# DEFAULT — overridden by AgentConfigDocument.prompt once
   seeded`, and are only ever written to MongoDB by `SeederService` (`SPEC.md` §25). No prompt
   string anywhere else in source.

5. **Respect existing patterns.** Read the files your story touches before editing them.
   Match the constructor injection pattern, the ABC pattern (`BaseAgent`, `BaseSkill`,
   `BaseWorkflow`, `BaseTracer`, `BaseSecretsProvider`, `BaseBlobStorageProvider`), the Beanie
   ODM pattern, the canonical `AgentInput`/`AgentOutput`/`AgentStreamChunk` envelope (with its
   optional `input_schema`/`response_format` structured I/O hooks, `SPEC.md` §7), the
   `make_*_node()` workflow-node factory pattern, the `SharedToolRegistry` registration pattern,
   and the `factory.py` wiring order (`SPEC.md` §23). Every agent is built via `create_agent()`
   (`langchain.agents`) with a fixed-order `AgentMiddleware` stack, never a hand-assembled
   `StateGraph` (`SPEC.md` §10) — a workflow's own graph stays hand-built (`SPEC.md` §13), which is
   the one deliberate exception, not a precedent to extend elsewhere. Streaming follows `SPEC.md`
   §18's split exactly: agents use `stream_events(version="v3")` by default, workflows use the
   LangGraph-native `astream(stream_mode="updates", version="v2")` escape hatch — do not default an
   agent to the workflow's contract or vice versa. Do not introduce a pattern that contradicts any
   of the above — e.g. never construct an LLM client inline inside an agent class instead of going
   through `LLMProviderFactory`/`init_chat_model` (§8), and never add a middleware to an agent's
   stack outside the ordered list `_middleware()` documents (§10).

6. **`main.py` is the test suite.** There is no `tests/` directory in this repo — this is a
   confirmed, deliberate decision (`SPEC.md` §1, §3), not something to "fix" by adding one back.
   Every story that adds or modifies logic must add or update the corresponding `--demo` scenario
   in `main.py` (`SPEC.md` §27), and `python main.py --demo all` must pass before the PR is raised.

7. **No direct merges to `main`.** All work goes to `develop` via PR.

8. **requirements.txt and pyproject.toml must always agree, on the reconciled policy in
   `SPEC.md` §22:**
   - `requirements.txt` uses **exact pins** (`package==X.Y.Z`) for every dependency — this is
     what actually builds/runs this repo, and must be fully reproducible on its own at all times.
   - `pyproject.toml [project.dependencies]` uses **floor constraints** (`package>=X.Y`) — this
     is what a consumer of this package as a library resolves against.
   - "Always latest" is achieved through a periodic, documented dependency-refresh pass (see
     `SPEC.md` §22's refresh-story pattern), never through leaving `requirements.txt` unpinned.
   - If you add a new dependency anywhere in source code, add it to BOTH `requirements.txt`
     (exact pin) AND `pyproject.toml` (matching floor) in the same commit.
   - If you bump a version in one file during a refresh pass, bump it in the other in the same commit.
   - `requirements-dev.txt` begins with `-r requirements.txt` and then adds only dev/test tools.
     Never add runtime packages to `requirements-dev.txt`.

9. **Provider modules stay swappable, and nothing is a permanent fixture — except the secrets
   provider itself, which is never optional.** There is no scaffolding engine — this repo IS the
   project (`SPEC.md` §0 v0.6.0, §3, §4). Every LLM provider, `secrets_provider`,
   `object_storage_provider`, `checkpointer`, and observability backend lives behind its ABC
   (`BaseSecretsProvider`/`BaseBlobStorageProvider`/`BaseTracer`/`BaseCheckpointSaver`) and is
   selected at runtime by a plain `.env` value (`SPEC.md` §4) — never by a templating engine, and
   never via `match`/`case` in the dispatching factory function (a `match` with zero `case` arms is
   a `SyntaxError`; a plain `if`/`elif`/`else: raise` chain always has a valid final branch, see
   `SPEC.md` §0 v0.5.1/§4). Deleting a provider file you don't need, or the entire example domain
   (`agents/`, `workflows/example_workflow/`), is a normal, supported code change a team makes by
   hand after cloning — never make `shared/` depend on anything under `agents/`/`workflows/` so
   that deletion stays safe in either direction. **`SECRETS_PROVIDER` is the one axis with no
   "delete it" option and no `none` value, in any environment, including local dev** (`SPEC.md`
   §4, §8, §21, §28) — never write code, a demo scenario, or a local dev shortcut that bypasses
   `resolve_secrets()`, and never place a real secret value in `.env`/`.env.example` under any
   circumstances. Local dev vs. deployed is a credential-source distinction only (cloud CLI login
   vs. managed identity/IAM role/Workload Identity, resolved transparently by each cloud SDK's own
   default credential chain; HashiCorp Vault is the sole provider with an explicit `ENVIRONMENT`
   branch, `SPEC.md` §8) — it is never a reason to skip configuring a real secrets provider.

---

## Session start checklist

Run this in your head (or literally, as comments) at the start of every session:

```
[ ] Read SPEC.md §0 through §30 (all sections) — not just the ones your story references.
[ ] Identify the assigned story ID and its SPEC.md section references.
[ ] Read existing files the story depends on.
[ ] Confirm the correct branch is checked out (feature/phaseN-slug).
[ ] Identify which constants.py entries are needed and add them first.
[ ] Implement the story.
[ ] Add or update the matching --demo scenario in main.py (§27).
[ ] Run `python main.py --demo all` — confirm it exits 0.
[ ] If a dependency changed: update requirements.txt (exact pin) AND pyproject.toml (floor), same commit.
[ ] Draft PR description using the template below.
```

---

## Branch naming

```
feature/phase{N}-{story-slug}     <- all new work
release/v{semver}                  <- QA + hotfixes only
hotfix/{slug}                      <- emergency fixes from main
```

Examples:
- `feature/phase1-constants`
- `feature/phase2-base-agent`
- `feature/phase3-shared-tool-registry`
- `feature/phase4-seeder-service`
- `hotfix/fix-mcp-retry-logic`

Always branch from `develop`:
```bash
git checkout develop
git pull origin develop
git checkout -b feature/phaseN-{slug}
```

---

## PR description template

Copy this exactly for every PR:

```
## Story
US-{ID} — {title}

## SPEC.md sections
§{N} — {section title}
§{M} — {section title}

## What changed
- `path/to/file.py` — {one-line description}
- `main.py` — {which --demo scenario was added/updated}

## Checklist
- [ ] All strings reference constants.py
- [ ] No prompt text hardcoded in source (MongoDB via SharedPromptStore only)
- [ ] Existing patterns followed (DI, ABCs, canonical I/O, factory functions, SharedToolRegistry)
- [ ] main.py --demo scenario added/updated for this change
- [ ] `python main.py --demo all` passes
- [ ] requirements.txt / pyproject.toml still agree (exact pin / floor, §22)
- [ ] No direct changes to main
- [ ] No tests/ directory added

## Breaking changes
None | {describe if any}
```

---

## Project structure reminder

```
src/<package_name>/
├── shared/
│   ├── constants.py           <- ALWAYS update here first
│   ├── agents/                 base_agent.py (create_agent() + the standard AgentMiddleware stack)
│   ├── skills/                  base_skill.py, dynamic_skill.py, skill_registry.py,
│   │                            skill_middleware.py, skill_doc_loader.py
│   ├── workflows/               base_workflow.py, workflow_node.py, workflow_registry.py,
│   │                            workflow_tool_adapter.py
│   ├── llm/                      llm_provider_factory.py, litellm_router_client.py
│   ├── mcp/                      mcp_registry.py, mcp_client_factory.py, mcp_tool_adapter.py
│   ├── tools/                     shared_tool_registry.py
│   ├── prompts/                   shared_prompt_store.py
│   ├── secrets/                    base_secrets_provider.py + all four concrete providers (mandatory axis, §4/§8)
│   ├── storage/                     base_blob_storage_provider.py + all four concrete providers
│   ├── config/                       settings.py, startup.py
│   ├── db/                            beanie_init.py, seeder.py, repositories/
│   ├── models/                         agent_config_document.py, skill_document.py,
│   │                                   skill_version_document.py, workflow_document.py,
│   │                                   audit_log_document.py, trace_document.py,
│   │                                   pydantic_io.py, activity.py
│   └── observability/                 base_tracer.py, tracer_composite.py, logging.py
├── agents/
│   ├── example_research/
│   ├── example_writer/
│   └── supervisor/
├── workflows/
│   └── example_workflow/
├── main.py                    <- the only verification mechanism, see rule 6
├── azure-pipelines.yml        <- this repo's own pipeline
├── pyproject.toml, requirements.txt, requirements-dev.txt
└── .env.example
```

The tree above IS the repo root — there is no separate template repository and no generation
step. `SPEC.md`/`CLAUDE.md`/`docs/` sit alongside it at the same root:

```
mhlabs_agents/
├── src/mhlabs_agents/            <- the tree above
├── SPEC.md, CLAUDE.md
├── docs/
└── azure-pipelines.yml                    <- this repo's own pipeline
```

There is no `tests/` directory. Do not add one. There is no scaffolding tool to run — clone this
repo, follow `SPEC.md` §4's "making this repo your own" steps (rename the package if you want,
fill in `.env`, optionally delete providers/the example domain you don't need), then
`pip install -r requirements.txt` and `python main.py --demo all` to verify before you build on
top of it.

---

## When a requirement changes

**You** update `SPEC.md` only. Then tell Claude Code:

> "SPEC.md has been updated. Read it completely. Implement the change described in
> §{N}. Follow all existing patterns. Branch: feature/phaseN-{slug}."

Claude Code must not carry forward assumptions from a previous session.
Every session starts with a fresh read of the full `SPEC.md`.

---

## What Claude Code must never do

- Skip any section of `SPEC.md`.
- Hardcode a string outside `constants.py`.
- Hardcode a prompt string outside MongoDB (`AgentConfigDocument.prompt` via `SharedPromptStore`).
- Introduce a pattern that contradicts an established one (e.g. constructing an LLM client inside
  an agent class instead of using `LLMProviderFactory`; bypassing `SharedToolRegistry` when
  registering a new tool source; writing to `agent_configs`/`skills`/`workflows` outside
  `SeederService` or the relevant repository's CRUD methods).
- Add a `tests/` directory, speculatively or otherwise — verification is `main.py --demo all`, full stop.
- Modify files outside the story scope.
- Raise a PR against `main`.
- Merge without `python main.py --demo all` passing.
- Leave a TODO or placeholder in production code paths.
- Leave `requirements.txt` and `pyproject.toml` disagreeing, or drift `requirements.txt` away
  from exact pins (`SPEC.md` §22).
- Wire a new agent's tools, skills, or workflow routing by hand in `SupervisorAgent` — new
  workflows must become routable purely by registering in `WorkflowRegistry` (`SPEC.md` §14, §24).
- Build an agent's compiled graph by hand instead of calling `create_agent()`, or add/remove/reorder
  a middleware in `_middleware()`'s standard stack without updating `SPEC.md` §10 first.
- Add a `none`/bypass value for `SECRETS_PROVIDER`, or place a real secret value anywhere in
  `.env`/`.env.example`, in any environment — this includes "just for a quick local test"
  (`SPEC.md` §4, §8, §21, §28).
