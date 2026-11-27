# US-041 — `main.py`

```
You are implementing US-041: main.py, the sole verification mechanism for this entire repo (no
tests/ directory exists — this file both demonstrates and verifies every abstraction built in
US-001 through US-040). This is the story where everything gets exercised together for the first
time.

STEP 1 — Read SPEC.md completely. Pay close attention to:
  §27 (main.py Spec — the ENTIRE section: Rules, Sample data, the full illustrative structure
       code block, Prerequisites, and the FULL --demo scenario table)
  §25 (SeederService — --demo seed must run before any agent/workflow/supervisor scenario)
  §20 (--demo observability measures emit() latency directly)
  §7  (--demo activity round-trip)
Read CLAUDE.md completely, in particular rule 6 (main.py is the test suite).

STEP 2 — Read ALL of these files before making any change:
  src/mhlabs_agents/factory.py                                  (US-036)
  src/mhlabs_agents/shared/config/settings.py                    (US-002)
  src/mhlabs_agents/shared/db/seeder.py                          (US-017)
  src/mhlabs_agents/shared/models/pydantic_io.py                 (US-005/006)
  src/mhlabs_agents/shared/observability/tracer_composite.py    (US-019)
  src/mhlabs_agents/agents/example_research/agent.py            (US-037)
  src/mhlabs_agents/agents/example_writer/agent.py              (US-038)
  src/mhlabs_agents/workflows/example_workflow/workflow.py      (US-039)
  src/mhlabs_agents/agents/supervisor/agent.py                  (US-040)

STEP 3 — Branch:
  git checkout develop && git pull origin develop
  git checkout -b feature/phase11-main

STEP 4 — Create main.py at the repo root implementing, per §27:
  - SAMPLE_RESEARCH_REQUEST module-level dict.
  - One demo_* async function per row of §27's FULL scenario table: secrets, seed, storage,
    checkpointer, mcp, tools, skills, skills-crud, observability, llm, activity, research-agent,
    writer-agent, workflow, supervisor. (llm-router is conditional on llm_routing=
    litellm_auto_router — this reference build's default is direct, so implement it anyway per
    the same "build every branch, Copier prunes later" approach used for US-023, but mark it
    clearly as exercising the non-default path.)
  - Every demo_* function: build via factory.py (create_full_system() or a narrower factory
    function where a full system isn't needed, e.g. demo_secrets only needs resolve_secrets),
    invoke/exercise the target abstraction, print ONE human-readable structlog summary line, and
    raise on any unexpected failure (no silent pass).
  - demo_supervisor must run BOTH a ROUTING_STRATEGY_FORCED call and a ROUTING_STRATEGY_ADAPTIVE
    call, printing the routing decision each time, PLUS one deliberately-invalid
    selected_workflow to confirm WorkflowNotFoundError raises before any LLM call (per §27's table).
  - demo_skills must include one deliberately-broken tool_code AND one that trips
    SKILL_TOOL_CODE_BLOCKED_IMPORTS, per §27's table.
  - DEMO_SCENARIOS dict mapping each --demo string to its function.
  - demo_all(settings): runs seed FIRST, then every other scenario in the table's listed order,
    stopping at the first failure.
  - argparse CLI: --demo {*DEMO_SCENARIOS.keys(), all}, required. Exits non-zero on any
    unhandled exception (this is what makes it a usable CI gate — see US-045).
  - Output via structlog exclusively, no bare print() except the one human-readable summary line
    per demo_* function, per §27's Rules.

STEP 5 — Verify (the whole point of this story — run these in order):
  python main.py --demo secrets
  python main.py --demo seed
  python main.py --demo activity
  python main.py --demo observability
  python main.py --demo tools
  python main.py --demo skills
  python main.py --demo research-agent
  python main.py --demo writer-agent
  python main.py --demo workflow
  python main.py --demo supervisor
  python main.py --demo all
  Every command above must exit 0. If any live LLM/MongoDB/Key Vault dependency is unavailable in
  your environment, fix that dependency rather than weakening the demo scenario to skip it — the
  whole point of §27 is that these are real, not mocked, checks.

STEP 6 — git add -A
          git commit -m "US-041: main.py per SPEC.md §27"
          git push origin feature/phase11-main

ACCEPTANCE CRITERIA:
- Every scenario in §27's FULL --demo table has a corresponding function, including the ones
  easy to forget (skills-crud, activity, llm-router).
- `python main.py --demo all` exits 0 end-to-end, seeding first.
- No pytest/tests/ dependency anywhere in this file — this genuinely is the whole verification story.
- No hardcoded strings outside constants.py (demo scenario names as CLI choices are fine as
  plain strings — argparse choices aren't "user-facing labels" in the constants.py sense, but any
  printed message text should still route through constants.py where it's reused elsewhere).
- ruff clean.
```
