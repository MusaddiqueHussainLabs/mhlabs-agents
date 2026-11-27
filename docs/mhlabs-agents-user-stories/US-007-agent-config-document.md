# US-007 — `shared/models/agent_config_document.py`

```
You are implementing US-007: the per-agent Mongo config document, including LLMConfig with
as_model_string() — the method BaseAgent.build() (a later story) will call.

STEP 1 — Read SPEC.md completely. Pay close attention to:
  §6  (MongoDB Collections — AgentConfigDocument, LLMConfig, MemoryConfig, SkillFeatureFlag,
       ObservabilityConfig, MCPConfig, PromptConfig — full field lists, and the
       "switching an agent's LLM provider" paragraph)
  §8  (as_model_string() usage in create_agent(model=...), the two-path model construction rule)
  §19 (PromptConfig field names correspond 1:1 to PROMPT_KEY_* constants)
Read CLAUDE.md completely.

STEP 2 — Read these existing files before making any change:
  src/mhlabs_agents/shared/constants.py   (US-001 — LLM_PROVIDER_*, MEMORY_BACKEND_*,
                                                     PROMPT_KEY_*)

STEP 3 — Branch:
  git checkout develop && git pull origin develop
  git checkout -b feature/phase2-agent-config-document

STEP 4 — Create src/mhlabs_agents/shared/models/agent_config_document.py implementing,
  EXACTLY per SPEC.md §6: LLMConfig (with as_model_string() implemented per its docstring —
  "azure_openai:{azure_deployment}" / "anthropic:{model}" / "openai:{model}" / etc., dispatching
  on self.provider using the LLM_PROVIDER_* constants, not string literals), MemoryConfig,
  SkillFeatureFlag, ObservabilityConfig, MCPConfig, PromptConfig (field names must be
  base/constraints/output_contract/tools_intro/context_preamble/fallback_instructions/
  routing_instructions — matching PROMPT_KEY_* exactly), AgentConfigDocument(Document) with the
  full field list and the three IndexModel entries from §6.

STEP 5 — Verify (Document subclassing works without a live Mongo connection — Beanie models can
  be constructed as plain Pydantic objects before init_beanie() runs):
  python -c "
  from mhlabs_agents.shared.models.agent_config_document import (
      AgentConfigDocument, LLMConfig, PromptConfig,
  )
  llm = LLMConfig(provider='azure_openai', azure_deployment='gpt-4o')
  assert llm.as_model_string() == 'azure_openai:gpt-4o'
  llm2 = LLMConfig(provider='anthropic', model='claude-sonnet-5')
  assert llm2.as_model_string() == 'anthropic:claude-sonnet-5'
  cfg = AgentConfigDocument(
      agent_name='example_research', display_name='Example Research Agent',
      description='d', prompt=PromptConfig(base='You are a research agent.'),
  )
  assert cfg.graph_recursion_limit == 25
  print('agent_config_document.py OK — as_model_string() dispatches correctly')
  "

STEP 6 — git add -A
          git commit -m "US-007: shared/models/agent_config_document.py per SPEC.md §6, §8"
          git push origin feature/phase2-agent-config-document

ACCEPTANCE CRITERIA:
- LLMConfig.as_model_string() correctly handles at minimum azure_openai and anthropic providers
  (the two selected in this reference build's llm_providers list) — dispatch on the
  LLM_PROVIDER_* constants, never bare string comparisons like `if provider == "anthropic"`.
- PromptConfig field names exactly match PROMPT_KEY_* constants (this is required for
  SharedPromptStore.get_fragment()/update_fragment(), built later, to work via getattr/setattr).
- AgentConfigDocument.Settings.indexes matches §6 exactly (unique agent_name, is_active,
  updated_at).
- No hardcoded strings outside constants.py.
- ruff clean.
```
