# US-050 — Re-plumb `SkillMiddleware` as a real `AgentMiddleware` subclass

```
You are implementing US-050, story 2 of 6 in the `create_agent()` migration (US-049 through
US-054; read SPEC.md §0's v0.7.0 entry if you haven't already, from a prior session). This story
depends on US-049 being merged first — `BaseAgent._middleware()` already references
`self._skill_middleware` and expects it to compose inside `create_agent(middleware=[...])`; this
story is what makes that actually true, by making `SkillMiddleware` a genuine subclass of
LangChain's `AgentMiddleware` rather than whatever bespoke shape it had before.

STEP 1 — Read SPEC.md completely. Pay close attention to:
  §11 (Skill System — the full `SkillMiddleware(AgentMiddleware)` rewrite: constructor, the three
       hooks it implements, and the rationale paragraph on why this repo keeps a custom DB-driven
       skill system instead of `deepagents.SkillsMiddleware`)
  §10 (BaseAgent ABC — confirms exactly how `_middleware()` expects to consume `self._skill_middleware`)
Read CLAUDE.md completely.

STEP 2 — Read the existing `shared/skills/skill_middleware.py` in full before changing anything —
  this file already exists and does real work (loading enabled skills' addendum into the prompt,
  presumably some `load_skill` tool-call interception); your job is to preserve every piece of that
  existing behavior while changing WHERE it hooks in, from whatever pre-`create_agent()` mechanism
  it used before to LangChain's actual `AgentMiddleware` hook contract.

STEP 3 — Branch:
  git checkout develop && git pull origin develop
  git checkout -b feature/phase16-skill-middleware-agentmiddleware

STEP 4 — Rewrite `SkillMiddleware` to subclass `langchain.agents.middleware.AgentMiddleware`,
  implementing real hooks per SPEC.md §11 — read that section's exact hook list and match it
  precisely (do not guess at hook names; §11 names exactly which of `before_model`/`after_model`/
  `wrap_tool_call` it uses and what each one does). Preserve the existing constructor signature
  (`registry, doc_loader`) and existing behavior (skills addendum injection, `load_skill` handling,
  `STREAM_EVENT_SKILL_LOAD` chunk emission per SPEC.md §18's note that these chunks are "emitted
  from within its `before_model`/`wrap_tool_call` hooks and merged into [`BaseAgent.astream()`'s]
  stream by `BaseAgent`, not raised as a separate channel" — confirm your hook implementation
  actually produces something `BaseAgent.astream()` can pick up and translate, per that contract).

STEP 5 — Confirm `BaseAgent.build()`'s step 6 (SPEC.md §10) — constructing
  `self._skill_middleware = SkillMiddleware(registry, doc_loader, state_ref)` — still works
  against the new class shape; adjust the constructor call site in `base_agent.py` if the
  `AgentMiddleware` base class requires anything additional (e.g. a `name` for the middleware
  instance, if LangChain's `AgentMiddleware` base requires one — verify against the installed
  package).

STEP 6 — Verify:
  ruff check .
  python main.py --demo skills
  python main.py --demo research-agent
  python main.py --demo writer-agent
  Confirm skill loading/injection still works identically to before this migration — this is a
  re-plumbing story, not a behavior-change story. If any existing `--demo skills`/`--demo
  skills-crud` assertion about skill-loading behavior fails, that's a regression to fix, not an
  acceptable side effect of "the API changed."

STEP 7 — git add -A
          git commit -m "US-050: re-plumb SkillMiddleware as a real AgentMiddleware subclass per SPEC.md §11"
          git push origin feature/phase16-skill-middleware-agentmiddleware

ACCEPTANCE CRITERIA:
- `SkillMiddleware` is a genuine `langchain.agents.middleware.AgentMiddleware` subclass — `isinstance(
  skill_middleware, AgentMiddleware)` is `True` — implementing real hooks, not a bespoke wrapper
  class that merely happens to expose similarly-named methods.
- Every hook SPEC.md §11 names is implemented, doing exactly the piece of work that hook is
  documented to do — no single hook doing more than one job.
- `STREAM_EVENT_SKILL_LOAD` chunks still surface correctly through `BaseAgent.astream()`'s
  translated event stream (SPEC.md §18).
- `python main.py --demo skills`, `--demo skills-crud`, `--demo research-agent`, `--demo
  writer-agent` all still pass, with identical externally-observable behavior to before this story.
- No dependency on the separate `deepagents` package was introduced.
```
