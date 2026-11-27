# US-025 — `shared/tools/shared_tool_registry.py`

```
You are implementing US-025: the single catalog every tool source (MCP, native LangChain,
skill, workflow) registers into — including agent_scope/workflow_scope/tags-based lookup, which
is what lets SupervisorAgent (built later, US-040) discover workflow tools with zero
special-case code.

STEP 1 — Read SPEC.md completely. Pay close attention to:
  §9  (Tool Registry — the FULL ToolRegistration + SharedToolRegistry method surface, the four
       registration-path table, and the "this is what makes SupervisorAgent possible" paragraph)
  §24 (SOLID/OOP — Open/Closed row: adding a workflow needs zero SupervisorAgent code changes)
Read CLAUDE.md completely, in particular the rule about never wiring workflow routing by hand.

STEP 2 — Read these existing files before making any change:
  src/mhlabs_agents/shared/constants.py   (US-001 — TOOL_TYPE_*, ERR_TOOL_*, LOG_TOOL_REGISTERED)

STEP 3 — Branch:
  git checkout develop && git pull origin develop
  git checkout -b feature/phase6-shared-tool-registry

STEP 4 — Create src/mhlabs_agents/shared/tools/__init__.py (empty).

STEP 5 — Create src/mhlabs_agents/shared/tools/shared_tool_registry.py implementing,
  EXACTLY per SPEC.md §9:
  - ToolRegistration(BaseModel, arbitrary_types_allowed=True): name, tool_type, tool: BaseTool,
    description, source, agent_scope: list[str] = [], workflow_scope: list[str] = [],
    enabled: bool = True, tags: list[str] = [].
  - SharedToolRegistry with: register() (raises ERR_TOOL_DUPLICATE on name collision, logs
    LOG_TOOL_REGISTERED), register_many(), get() (raises ERR_TOOL_NOT_FOUND), get_all(),
    get_by_type(), get_for_agent() (tools whose agent_scope is [] OR contains agent_name, AND
    enabled=True), get_for_workflow() (same logic, workflow_scope), get_by_tags() (any-match),
    get_mcp_tools()/get_langchain_tools()/get_workflow_tools()/get_skill_tools() (thin filters
    over get_by_type()), enable(name)/disable(name) (flip ToolRegistration.enabled — disabled
    tools must be excluded from EVERY get_* method, not just get_all()), list_all() (returns full
    ToolRegistration objects, not just BaseTool, for introspection).

STEP 6 — Verify:
  python -c "
  from langchain_core.tools import tool as lc_tool
  from mhlabs_agents.shared.tools.shared_tool_registry import SharedToolRegistry, ToolRegistration

  @lc_tool
  def dummy_workflow_tool(query: str) -> str:
      '''Dummy workflow tool for smoke testing.'''
      return query

  registry = SharedToolRegistry()
  registry.register(ToolRegistration(
      name='run_workflow_example_workflow', tool_type='workflow', tool=dummy_workflow_tool,
      description='d', source='example_workflow',
  ))
  assert len(registry.get_for_agent('supervisor')) == 1, 'empty agent_scope must be usable by all agents'
  registry.disable('run_workflow_example_workflow')
  assert len(registry.get_for_agent('supervisor')) == 0, 'disabled tools must be excluded'
  try:
      registry.register(ToolRegistration(name='run_workflow_example_workflow', tool_type='workflow',
                                            tool=dummy_workflow_tool, description='d'))
      raise SystemExit('expected ERR_TOOL_DUPLICATE, got none')
  except Exception as e:
      print('Correct duplicate rejection:', type(e).__name__)
  print('shared_tool_registry.py OK')
  "

STEP 7 — git add -A
          git commit -m "US-025: shared/tools/shared_tool_registry.py per SPEC.md §9"
          git push origin feature/phase6-shared-tool-registry

ACCEPTANCE CRITERIA:
- get_for_agent()/get_for_workflow() treat an empty scope list as "usable by everyone", not
  "usable by no one" — verify this explicitly, it is the exact mechanism SupervisorAgent relies on.
- disable() excludes a tool from every get_* method, not just get_all().
- register() raises ERR_TOOL_DUPLICATE on name collision, never silently overwrites.
- No hardcoded strings outside constants.py.
- ruff clean.
```
