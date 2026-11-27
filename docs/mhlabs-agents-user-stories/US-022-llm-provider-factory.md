# US-022 — `shared/llm/llm_provider_factory.py`

```
You are implementing US-022: LLMProviderFactory, dispatching per-agent LLMConfig to the correct
LangChain chat model client — for this reference build's selected providers (anthropic,
azure_openai) plus the litellm_router branch's plumbing (wired fully in US-023).

STEP 1 — Read SPEC.md completely. Pay close attention to:
  §8  (LLMProviderFactory — the full dispatch table, the "two ways BaseAgent.build() can hand a
       model to create_agent()" paragraph, the LiteLLM auto-routing code block)
  §6  (LLMConfig.as_model_string())
Read CLAUDE.md completely.

STEP 2 — Read these existing files before making any change:
  src/mhlabs_agents/shared/constants.py                       (US-001 — LLM_PROVIDER_*)
  src/mhlabs_agents/shared/config/settings.py                  (US-002)
  src/mhlabs_agents/shared/models/agent_config_document.py    (US-007 — LLMConfig)

STEP 3 — Branch:
  git checkout develop && git pull origin develop
  git checkout -b feature/phase5-llm-provider-factory

STEP 4 — Create src/mhlabs_agents/shared/llm/__init__.py (empty).

STEP 5 — Create src/mhlabs_agents/shared/llm/llm_provider_factory.py:
  class LLMProviderFactory:
      def __init__(self, settings: Settings) -> None: ...
      def build(self, config: LLMConfig) -> BaseChatModel:
          """
          Dispatch on config.provider using LLM_PROVIDER_* constants (never string literals):
          - LLM_PROVIDER_ANTHROPIC -> ChatAnthropic(temperature=, max_tokens=, timeout=timeout_seconds, max_retries=)
          - LLM_PROVIDER_AZURE_OPENAI -> AzureChatOpenAI(deployment_name=, azure_endpoint=, api_version=, plus the shared params)
          - LLM_PROVIDER_LITELLM_ROUTER -> see US-023 (ChatOpenAI pointed at the LiteLLM proxy) —
            leave this branch calling a not-yet-defined self._build_litellm_router(config) method
            that US-023 will implement; do not inline it here.
          Any other provider not selected in this reference build (openai, aws_bedrock,
          gcp_vertex_ai, ollama_self_hosted) raises LLMProviderError(ERR_LLM_PROVIDER_UNKNOWN)
          for now — those branches are Copier-time alternatives, not built in this reference run.
          Unknown providers also raise LLMProviderError(ERR_LLM_PROVIDER_UNKNOWN).
          """
      def build_for_agent(self, config: AgentConfigDocument) -> BaseChatModel:
          return self.build(config.llm)

STEP 6 — Add langchain-anthropic, langchain-openai to requirements.txt (exact pin) and
  pyproject.toml (floor), §22. (AzureChatOpenAI ships from langchain-openai too — no separate
  package needed.)

STEP 7 — Verify (no live API keys required — this proves dispatch/error-path shape; constructing
  a ChatAnthropic/AzureChatOpenAI instance does not itself make a network call):
  python -c "
  import os
  os.environ.setdefault('ANTHROPIC_API_KEY', 'fake-key-for-construction-only')
  os.environ.setdefault('AZURE_OPENAI_API_KEY', 'fake-key')
  os.environ.setdefault('MONGODB_URI', 'mongodb://localhost:27017')
  os.environ.setdefault('MONGODB_DB_NAME', 'x')
  os.environ['ENVIRONMENT'] = 'development'
  os.environ.setdefault('AZURE_KEY_VAULT_URL', '')
  from mhlabs_agents.shared.config.settings import Settings
  from mhlabs_agents.shared.llm.llm_provider_factory import LLMProviderFactory
  from mhlabs_agents.shared.models.agent_config_document import LLMConfig
  factory = LLMProviderFactory(Settings())
  model = factory.build(LLMConfig(provider='anthropic', model='claude-sonnet-5'))
  print('LLMProviderFactory OK —', type(model).__name__)
  try:
      factory.build(LLMConfig(provider='not_a_real_provider'))
      raise SystemExit('expected LLMProviderError, got none')
  except Exception as e:
      print('Correct unknown-provider rejection:', type(e).__name__)
  "

STEP 8 — git add -A
          git commit -m "US-022: shared/llm/llm_provider_factory.py per SPEC.md §8"
          git push origin feature/phase5-llm-provider-factory

ACCEPTANCE CRITERIA:
- build() dispatches strictly on LLM_PROVIDER_* constants, never raw string comparisons.
- Unknown/unselected providers raise LLMProviderError(ERR_LLM_PROVIDER_UNKNOWN) with the valid
  set included in the message.
- The litellm_router branch calls out to a method US-023 will define, rather than being stubbed
  inline with dead code.
- requirements.txt/pyproject.toml agree on langchain-anthropic/langchain-openai.
- No hardcoded strings outside constants.py.
- ruff clean.
```
