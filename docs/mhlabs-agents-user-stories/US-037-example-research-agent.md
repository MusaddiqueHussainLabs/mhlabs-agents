# US-037 — `agents/example_research/`

```
You are implementing US-037: the first concrete BaseAgent subclass — ExampleResearchAgent —
proving the entire shared/ layer actually works end-to-end for the first time in this backlog.

STEP 1 — Read SPEC.md completely. Pay close attention to:
  §15 (Example Agents — ExampleResearchAgent's paragraph: agent_name, _result_model,
       _build_static_skills returning WebSearchSkill, the seed configuration table)
  §7  (ExampleResearchResult)
  §19 (Configurable Prompts — "# DEFAULT — overridden by AgentConfigDocument.prompt once seeded")
Read CLAUDE.md completely.

STEP 2 — Read these existing files before making any change:
  src/mhlabs_agents/shared/agents/base_agent.py       (US-032)
  src/mhlabs_agents/shared/skills/base_skill.py       (US-026)
  src/mhlabs_agents/shared/models/pydantic_io.py      (US-005 — ExampleResearchResult)
  src/mhlabs_agents/shared/constants.py                (US-001 — AGENT_EXAMPLE_RESEARCH, SKILL_WEB_SEARCH)

STEP 3 — Branch:
  git checkout develop && git pull origin develop
  git checkout -b feature/phase10-example-research-agent

STEP 4 — Create src/mhlabs_agents/agents/__init__.py (empty),
  src/mhlabs_agents/agents/example_research/__init__.py (empty),
  src/mhlabs_agents/agents/example_research/skills/__init__.py (empty).

STEP 5 — Create src/mhlabs_agents/agents/example_research/skills/web_search.py:
  class WebSearchSkill(BaseSkill):
      # name -> SKILL_WEB_SEARCH, agent_name -> AGENT_EXAMPLE_RESEARCH
      # tool_description -> "Search the web for current information relevant to the research request."
      def get_tool(self) -> BaseTool:
          """# STUB — replace with a real search API (e.g. Tavily, Bing, SerpAPI). Returns a
          fixed placeholder string so the rest of the pipeline is fully exercisable without any
          external API key."""

STEP 6 — Create src/mhlabs_agents/agents/example_research/agent.py:
  # DEFAULT — overridden by AgentConfigDocument.prompt once seeded (SeederService, US-017)
  DEFAULT_SYSTEM_PROMPT = (
      "You are a research agent. Given a request, use your available skills to gather findings "
      "and sources, then produce a concise summary."
  )

  class ExampleResearchAgent(BaseAgent):
      @property
      def agent_name(self) -> str:
          return AGENT_EXAMPLE_RESEARCH
      def _result_model(self):
          return ExampleResearchResult
      def _build_static_skills(self, mcp_tools):
          return [WebSearchSkill()]

STEP 7 — Update shared/db/seeder.py (US-017) so seed_agent_configs()'s example_research row uses
  `from mhlabs_agents.agents.example_research.agent import DEFAULT_SYSTEM_PROMPT` instead
  of the inline placeholder text that story left as a TODO — replace that placeholder now that
  the real constant exists.

STEP 8 — Verify (requires reachable MongoDB, Anthropic or Azure OpenAI credentials available via
  env/Key Vault — if you don't have live LLM credentials yet, this step at minimum must prove the
  agent BUILDS successfully; invoke() against a real LLM is optional here and fully covered later
  by main.py's --demo research-agent, US-041):
  python -c "
  import asyncio
  from mhlabs_agents.agents.example_research.agent import ExampleResearchAgent
  from mhlabs_agents.shared.models.agent_config_document import AgentConfigDocument, PromptConfig
  # Construct with whatever minimal fakes/stubs are needed for registry/doc_loader/tracer/
  # checkpointer/mcp_client_factory/prompt_store/tool_registry per BaseAgent's constructor —
  # confirm agent_name and _result_model() resolve correctly without needing a live LLM call:
  assert ExampleResearchAgent.__abstractmethods__ == frozenset()  # all abstract members implemented
  print('ExampleResearchAgent OK — concrete subclass complete')
  "

STEP 9 — git add -A
          git commit -m "US-037: agents/example_research/ per SPEC.md §15"
          git push origin feature/phase10-example-research-agent

ACCEPTANCE CRITERIA:
- ExampleResearchAgent.__abstractmethods__ is empty — every BaseAgent abstract member is implemented.
- WebSearchSkill is clearly commented as a stub, not presented as production-ready.
- SeederService's example_research prompt.base now comes from this file's DEFAULT_SYSTEM_PROMPT
  constant, not the placeholder text from US-017.
- No hardcoded strings outside constants.py (DEFAULT_SYSTEM_PROMPT is prompt text, which is
  correctly exempt from constants.py per §19 — it belongs in the agent's own module as a marked default).
- ruff clean.
```
