# US-038 — `agents/example_writer/`

```
You are implementing US-038: ExampleWriterAgent — the second agent, which consumes
ExampleResearchAgent's output via AgentInput.from_prior_outputs() once wired into a workflow.

STEP 1 — Read SPEC.md completely. Pay close attention to:
  §15 (Example Agents — ExampleWriterAgent's paragraph: agent_name, _result_model,
       _build_static_skills returning DraftSummarySkill, and the "consumes
       ExampleResearchAgent's output via agent_outputs[...] using from_prior_outputs()" note)
  §7  (ExampleWriterResult)
  §13 (make_example_writer_node — the caller of from_prior_outputs(), built in US-034)
Read CLAUDE.md completely.

STEP 2 — Read these existing files before making any change:
  src/mhlabs_agents/shared/agents/base_agent.py               (US-032)
  src/mhlabs_agents/shared/skills/base_skill.py               (US-026)
  src/mhlabs_agents/shared/models/pydantic_io.py              (US-005 — ExampleWriterResult)
  src/mhlabs_agents/agents/example_research/agent.py         (US-037 — for reference/consistency)
  src/mhlabs_agents/shared/constants.py                       (US-001 — AGENT_EXAMPLE_WRITER, SKILL_DRAFT_SUMMARY)

STEP 3 — Branch:
  git checkout develop && git pull origin develop
  git checkout -b feature/phase10-example-writer-agent

STEP 4 — Create src/mhlabs_agents/agents/example_writer/__init__.py (empty),
  src/mhlabs_agents/agents/example_writer/skills/__init__.py (empty).

STEP 5 — Create src/mhlabs_agents/agents/example_writer/skills/draft_summary.py:
  class DraftSummarySkill(BaseSkill):
      # name -> SKILL_DRAFT_SUMMARY, agent_name -> AGENT_EXAMPLE_WRITER
      # tool_description -> "Draft a written summary from a set of research findings."
      def get_tool(self) -> BaseTool:
          """# STUB — replace with a real drafting/summarization implementation. Echoes its
          input back prefixed with 'DRAFT: ' so the pipeline is fully exercisable without a
          second real capability being built."""

STEP 6 — Create src/mhlabs_agents/agents/example_writer/agent.py:
  DEFAULT_SYSTEM_PROMPT = (
      "You are a writing agent. Given prior research findings (available in your input context "
      "under 'prior_results'), draft a concise, well-organized written summary."
  )

  class ExampleWriterAgent(BaseAgent):
      @property
      def agent_name(self) -> str:
          return AGENT_EXAMPLE_WRITER
      def _result_model(self):
          return ExampleWriterResult
      def _build_static_skills(self, mcp_tools):
          return [DraftSummarySkill()]

STEP 7 — Update shared/db/seeder.py (US-017): example_writer's prompt.base now imports
  DEFAULT_SYSTEM_PROMPT from this file instead of the placeholder text.

STEP 8 — Verify:
  python -c "
  from mhlabs_agents.agents.example_writer.agent import ExampleWriterAgent
  assert ExampleWriterAgent.__abstractmethods__ == frozenset()
  print('ExampleWriterAgent OK — concrete subclass complete')
  "

STEP 9 — git add -A
          git commit -m "US-038: agents/example_writer/ per SPEC.md §15"
          git push origin feature/phase10-example-writer-agent

ACCEPTANCE CRITERIA:
- ExampleWriterAgent.__abstractmethods__ is empty.
- DraftSummarySkill is clearly commented as a stub.
- SeederService's example_writer prompt.base now comes from this file's DEFAULT_SYSTEM_PROMPT.
- No hardcoded strings outside constants.py.
- ruff clean.
```
