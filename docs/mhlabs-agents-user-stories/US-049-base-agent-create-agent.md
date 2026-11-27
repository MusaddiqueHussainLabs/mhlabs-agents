# US-049 — Rebuild `BaseAgent` on `create_agent()` + the standard middleware stack

```
You are implementing US-049, the first of a six-story migration (US-049 through US-054) that
retrofits this already-implemented repo onto LangChain's prebuilt `create_agent()` API, per
SPEC.md §0's v0.7.0 changelog entry. Read that entry in full before anything else — it is the
single best summary of everything this migration changes and why, grounded against LangChain's
own current docs (fetched and read in full at spec-authoring time, not assumed from training data).

This story's scope is `BaseAgent` itself (SPEC.md §10) and the SOLID/middleware-composition
argument in §24. It does NOT touch the Skill system's `SkillMiddleware` implementation (US-050),
the Workflow/Supervisor layer (US-051), `LLMProviderFactory`/structured I/O (US-052), the
secrets/credential hardening (US-053), or `main.py`'s demo scenarios (US-054) — those are separate
stories specifically so this one stays reviewable in isolation. It is fine, and expected, for this
story to leave `_middleware()` and `create_agent(...)` referencing things (`SkillMiddleware`,
`_result_model()`, `config.llm.as_model_string()`) that later stories finish wiring correctly — as
long as `BaseAgent` itself matches SPEC.md §10 exactly.

STEP 1 — Read SPEC.md completely. Pay close attention to:
  §0  (v0.7.0 changelog entry — the full rationale and grounding for this whole migration)
  §10 (BaseAgent ABC + AgentState — the complete rewritten section: the shared `AgentState`
       convention, the full `BaseAgent` class body, `build()`'s 9 numbered steps, the standard
       middleware stack code block AND its ordering rationale (1-6), the compiled two-node graph
       shape, `invoke()`/`astream()`'s exact behavior)
  §18 (Streaming Contract — specifically the `BaseAgent.astream()` half; you need this to
       implement `astream()` correctly even though §18's full rewrite, including the workflow
       half, isn't this story's scope)
  §24 (SOLID/OOP Constraints — the new middleware-composition paragraph)
Read CLAUDE.md completely, in particular the rewritten rule 5.

STEP 2 — Read the existing `shared/agents/base_agent.py` (and `skill_mixin.py`/`agent_middleware.py`
  if they still exist as separate files from before this migration) in full before changing
  anything — you are replacing a working, previously-implemented hand-built `StateGraph` approach,
  not writing this file from scratch. Note precisely what `_build_graph()` currently does so you
  can confirm every piece of existing behavior (tracer emission, audit logging, timeout handling,
  `AgentNotBuiltError`/`StructuredOutputError`/`AgentInvocationTimeoutError`) has a home in the new
  `create_agent()`-based implementation — this migration must not silently drop behavior.

STEP 3 — Branch:
  git checkout develop && git pull origin develop
  git checkout -b feature/phase16-base-agent-create-agent

STEP 4 — Rewrite `shared/agents/base_agent.py`:
  - `AgentState(TypedDict)` exactly as SPEC.md §10 defines it — one shared state, not per-agent
    subclasses (confirm this convention against §10's rationale paragraph before writing it).
  - `BaseAgent(ABC)`'s constructor, unchanged from before (this migration does not change
    constructor injection — same nine collaborators).
  - `agent_name`, `_result_model()`, `_build_static_skills()` stay abstract, unchanged in shape.
  - Add `_build_native_tools()` (already existed), `_input_schema()` (new — default `None`, per
    §10/§7's structured-input hook; do not implement the actual validation call here if it depends
    on §7 changes not yet made by US-052 — a `None`-returning default is sufficient for this story).
  - Add `_middleware()` returning the ordered list SPEC.md §10 specifies — `self._skill_middleware`
    (constructed in `build()`, may still be the OLD `SkillMiddleware` shape at this point in the
    migration; US-050 fixes its internals), `PIIMiddleware("email")`, `HumanInTheLoopMiddleware(
    interrupt_on=self._hitl_tools())`, `ModelRetryMiddleware(max_retries=...)`,
    `ToolRetryMiddleware(max_retries=2)`, `TodoListMiddleware()` — import the five core ones from
    `langchain.agents.middleware`.
  - Rewrite `build()` to follow SPEC.md §10's 9 numbered steps exactly, ending in the
    `create_agent(...)` call shown there, storing the result as `self._graph` (a `CompiledStateGraph`).
  - Rewrite `invoke()` to call `self._graph.ainvoke(...)` per §10's description, preserving the
    existing tracer-emit-and-audit-log behavior around the call.
  - Rewrite `astream()` to follow SPEC.md §18's `BaseAgent.astream()` code shape — `stream_events(
    version=STREAM_EVENTS_VERSION)`, translating snapshots into `AgentStreamChunk`/`STREAM_EVENT_*`.
  - Keep `reload_skills()`, `close()`, `__aenter__`/`__aexit__` — their existing behavior is
    unaffected by this migration and should not change shape.
  - Add the new constants this story needs to `shared/constants.py` FIRST (rule 3): confirm
    `STREAM_EVENTS_VERSION` (§5) already exists from the spec-authoring pass — if it's missing from
    the actual codebase, add it now, exact value `"v3"`.
  - Delete `shared/agents/skill_mixin.py`/`agent_middleware.py` if they exist as separate files
    from before this migration and their responsibilities are now fully absorbed into
    `base_agent.py`'s `_middleware()` — confirm nothing else imports them before deleting.

STEP 5 — Update `agents/supervisor/agent.py`, `agents/example_research/agent.py`,
  `agents/example_writer/agent.py` ONLY as far as required to keep them compiling against the new
  `BaseAgent` — e.g. if any of them previously overrode `_build_graph()` directly, remove that
  override (none of §10's abstract/hook methods are `_build_graph()` anymore). Do not otherwise
  change their behavior — full alignment with SPEC.md §15 (response_format wiring, name=, etc.) is
  this migration's later stories' job where it depends on §7/§8 changes; where it depends only on
  `BaseAgent` itself (e.g. `name=self.agent_name` in `create_agent(...)`), it's fine to complete
  it here since `agent_name` already exists as an abstract property today.

STEP 6 — Verify:
  pip install -r requirements.txt   # confirm langchain's create_agent/AgentMiddleware/the five
                                     # core middleware classes are importable at the pinned version
  ruff check .
  python main.py --demo research-agent
  python main.py --demo writer-agent
  python main.py --demo supervisor
  Confirm each agent still builds, `invoke()` still returns a real `AgentOutput`, and `astream()`
  still yields a terminal `STREAM_EVENT_DONE` chunk — even if `response_format`/structured output
  isn't fully wired yet (US-052), the mechanical migration itself must not break existing scenarios.

STEP 7 — git add -A
          git commit -m "US-049: rebuild BaseAgent on langchain.agents.create_agent() + standard middleware stack per SPEC.md §10"
          git push origin feature/phase16-base-agent-create-agent

ACCEPTANCE CRITERIA:
- `BaseAgent.build()` calls `create_agent(...)` and stores a real `CompiledStateGraph` — no
  hand-built `StateGraph`/`_build_graph()` remains anywhere in `shared/agents/`.
- `_middleware()` returns the exact six-item ordered list SPEC.md §10 specifies, using the five
  core `langchain.agents.middleware` classes with no `deepagents` dependency introduced.
- `AgentState` is the single, shared, unsubclassed state schema used by every agent — no
  per-agent `AgentState` subclass exists yet (that remains a documented, unused extension point).
- `astream()` uses `stream_events(version=STREAM_EVENTS_VERSION)` internally, never
  `stream_mode="updates"` — that contract stays exclusive to `BaseWorkflow` (US-051).
- Every existing `--demo research-agent`/`--demo writer-agent`/`--demo supervisor` scenario still
  passes — this migration changes HOW agents are built and streamed, not what they do.
- `python main.py --demo all` passes (accepting that `structured-output`/`streaming`/`middleware`
  demo scenarios from SPEC.md §27 don't exist yet until US-054 — do not add them in this story).
```
