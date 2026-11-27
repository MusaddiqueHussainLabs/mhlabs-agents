# US-023 — `litellm_config.yaml` + `shared/llm/litellm_router_client.py`

```
You are implementing US-023: the LiteLLM auto-routing integration. This reference build's Copier
selection is llm_routing=direct (SPEC.md §4 default), so this component is NOT wired into
factory.py's active path by default — but it must exist, be complete, and be independently
verifiable, exactly as the llm_routing=litellm_auto_router alternative would require, since a
Copier consumer choosing that option gets this file as-is.

STEP 1 — Read SPEC.md completely. Pay close attention to:
  §8  (LiteLLM auto-routing — the ChatOpenAI construction code block AND the full
       litellm_config.yaml example)
  §23 (factory.py wiring order — "verify the proxy is reachable before proceeding")
  §30 (Open Items — confirm exact auto_router/complexity_router schema against current docs
       before treating the shipped config as final)
Read CLAUDE.md completely.

STEP 2 — Read these existing files before making any change:
  src/mhlabs_agents/shared/llm/llm_provider_factory.py  (US-022 — the litellm_router
                                                                    branch calls out to this story)
  src/mhlabs_agents/shared/config/settings.py            (US-002)

STEP 3 — Branch:
  git checkout develop && git pull origin develop
  git checkout -b feature/phase5-litellm-router

STEP 4 — Create litellm_config.yaml at the repo root with EXACTLY the content from SPEC.md §8's
  code block (model_list, smart-router, auto_router/complexity_router, tiers, classifier,
  keyword_tier_rules, semantic_keyword_matching, adaptive/session_affinity options). Add a
  one-line header comment noting this file is inert unless llm_routing=litellm_auto_router and a
  LiteLLM Proxy is actually deployed pointing at it.

STEP 5 — Create src/mhlabs_agents/shared/llm/litellm_router_client.py:
  async def verify_litellm_proxy_reachable(settings: Settings, timeout_seconds: float = 5.0) -> None:
      """
      Called by factory.py (US-036) immediately after building LLMProviderFactory, ONLY if
      llm_routing=litellm_auto_router. Issues a lightweight health/model-list request against
      settings.LITELLM_PROXY_BASE_URL. Raises LiteLLMRouterUnreachableError
      (ERR_LITELLM_ROUTER_UNREACHABLE.format(url=..., error=...)) on failure/timeout.
      """

STEP 6 — Complete the litellm_router branch left open in US-022's llm_provider_factory.py:
  def _build_litellm_router(self, config: LLMConfig) -> BaseChatModel:
      from langchain_openai import ChatOpenAI
      return ChatOpenAI(
          model="smart-router", base_url=self._settings.LITELLM_PROXY_BASE_URL,
          api_key=self._settings.LITELLM_PROXY_API_KEY, temperature=config.temperature,
          max_tokens=config.max_tokens, timeout=config.timeout_seconds, max_retries=config.max_retries,
      )

STEP 7 — Verify (no live LiteLLM Proxy required for the construction half; the reachability
  check is expected to fail loudly against a fake URL, which is the correct behavior):
  python -c "
  import asyncio, os
  os.environ.setdefault('LITELLM_PROXY_BASE_URL', 'http://localhost:4000')
  os.environ.setdefault('LITELLM_PROXY_API_KEY', 'fake')
  os.environ.setdefault('MONGODB_URI', 'mongodb://localhost:27017')
  os.environ.setdefault('MONGODB_DB_NAME', 'x')
  os.environ['ENVIRONMENT'] = 'development'
  os.environ.setdefault('AZURE_KEY_VAULT_URL', '')
  from mhlabs_agents.shared.config.settings import Settings
  from mhlabs_agents.shared.llm.llm_provider_factory import LLMProviderFactory
  from mhlabs_agents.shared.llm.litellm_router_client import verify_litellm_proxy_reachable
  from mhlabs_agents.shared.models.agent_config_document import LLMConfig
  factory = LLMProviderFactory(Settings())
  model = factory.build(LLMConfig(provider='litellm_router'))
  print('litellm_router construction OK —', type(model).__name__)
  try:
      asyncio.run(verify_litellm_proxy_reachable(Settings(), timeout_seconds=1.0))
      print('WARNING: expected unreachable-proxy error but none was raised (is something actually listening on :4000?)')
  except Exception as e:
      print('Correct unreachable-proxy error:', type(e).__name__)
  "

STEP 8 — git add -A
          git commit -m "US-023: litellm_config.yaml + shared/llm/litellm_router_client.py per SPEC.md §8"
          git push origin feature/phase5-litellm-router

ACCEPTANCE CRITERIA:
- litellm_config.yaml matches SPEC.md §8's example exactly (tiers, classifier, keyword rules,
  adaptive/session_affinity options).
- verify_litellm_proxy_reachable() raises a clear, constant-templated error against an
  unreachable proxy rather than hanging or raising a raw httpx traceback.
- LLMProviderFactory.build() with provider=litellm_router now fully resolves (no more
  "calls a not-yet-defined method" gap from US-022).
- No hardcoded strings outside constants.py.
- ruff clean.
```
