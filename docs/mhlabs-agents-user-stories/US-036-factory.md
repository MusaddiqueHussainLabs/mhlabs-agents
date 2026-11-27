# US-036 — `factory.py`

```
You are implementing US-036: factory.py, the single place the whole dependency graph is wired —
this is the story that turns 35 previously-independent files into one working system.

STEP 1 — Read SPEC.md completely. Pay close attention to:
  §23 (Factory Functions — the ENTIRE section: the wiring order paragraph AND the explicit
       per-component factory function signatures, including create_full_system()'s exact
       return shape)
  §17 (Checkpointer lifecycle — __aenter__ once at startup, __aexit__ at shutdown)
  §24 (SOLID/OOP — Dependency Inversion row: factory.py is the ONE place concrete types are chosen)
Read CLAUDE.md completely, in particular rule 5 (constructor injection everywhere, factory.py
wiring order).

STEP 2 — Read ALL of these files before making any change (this story integrates nearly
  everything built so far):
  src/mhlabs_agents/shared/config/settings.py
  src/mhlabs_agents/shared/config/startup.py
  src/mhlabs_agents/shared/secrets/azure_keyvault_provider.py
  src/mhlabs_agents/shared/db/beanie_init.py
  src/mhlabs_agents/shared/db/repositories/*.py
  src/mhlabs_agents/shared/db/seeder.py
  src/mhlabs_agents/shared/storage/azure_blob_provider.py
  src/mhlabs_agents/shared/observability/build_tracer.py
  src/mhlabs_agents/shared/llm/llm_provider_factory.py
  src/mhlabs_agents/shared/llm/litellm_router_client.py
  src/mhlabs_agents/shared/mcp/mcp_registry.py
  src/mhlabs_agents/shared/mcp/mcp_client_factory.py
  src/mhlabs_agents/shared/tools/shared_tool_registry.py
  src/mhlabs_agents/shared/skills/skill_registry.py
  src/mhlabs_agents/shared/skills/skill_doc_loader.py
  src/mhlabs_agents/shared/prompts/shared_prompt_store.py
  src/mhlabs_agents/shared/agents/base_agent.py
  src/mhlabs_agents/shared/workflows/base_workflow.py
  src/mhlabs_agents/shared/workflows/workflow_registry.py

  NOTE: agents/example_research, agents/example_writer, agents/supervisor, and
  workflows/example_workflow do NOT exist yet (US-037 through US-040 build them next) — write
  factory.py's create_example_research_agent()/create_example_writer_agent()/
  create_supervisor_agent()/create_example_workflow() functions calling into those modules'
  future import paths now (e.g. `from mhlabs_agents.agents.example_research.agent import
  ExampleResearchAgent`), accepting that this story's own verification step (STEP 6) can only
  confirm the SHARED wiring up through SharedToolRegistry — full end-to-end create_full_system()
  becomes runnable once US-037–040 land. Do not skip writing these four functions now just
  because their targets don't exist yet; that would violate the "one place wires everything" rule
  and create a second, divergent bootstrap path later.

STEP 3 — Branch:
  git checkout develop && git pull origin develop
  git checkout -b feature/phase9-factory

STEP 4 — Create src/mhlabs_agents/factory.py implementing, in this EXACT order (§23):
  1. async def resolve_secrets_step(settings) -> None: calls shared.config.startup.resolve_secrets(settings).
  2. async def build_beanie(settings) -> AsyncMongoClient: calls init_beanie_db(settings).
  3. async def build_checkpointer(settings, memory_config) -> BaseCheckpointSaver: calls init_checkpointer(...).
  4. def build_blob_storage_provider(settings) -> BaseBlobStorageProvider: constructs AzureBlobProvider.
  5. def build_tracer(settings) -> CompositeTracer: calls shared.observability.build_tracer.build_composite_tracer(settings).
  6. def build_llm_provider_factory(settings) -> LLMProviderFactory; if settings implies
     llm_routing=litellm_auto_router, await verify_litellm_proxy_reachable(settings) before returning.
  7. def build_mcp(settings) -> tuple[MCPServerRegistry, MCPClientFactory] | tuple[None, None]:
     only if mcp_enabled (this reference build: True).
  8. def build_prompt_store(config_repository) -> SharedPromptStore.
  9. def build_shared_tool_registry() -> SharedToolRegistry.
  10. A private @dataclass SharedDeps bundling everything from steps 2-9 (checkpointer, tracer,
      tool_registry, prompt_store, mcp_client_factory, blob_storage_provider, secrets provider,
      config/skill/workflow/audit repositories) — this is what every create_*_agent/
      create_*_workflow function below accepts as its `deps` argument, per §23's explicit
      signatures.

  Then the explicit per-component functions from §23, verbatim signatures:
  async def create_example_research_agent(settings, deps) -> "ExampleResearchAgent"
  async def create_example_writer_agent(settings, deps) -> "ExampleWriterAgent"
  async def create_supervisor_agent(settings, deps, workflow_registry) -> "SupervisorAgent"
  async def create_example_workflow(settings, deps, agents) -> "ExampleWorkflow"
  async def create_full_system(settings) -> tuple["SupervisorAgent", dict[str, Any], dict[str, Any]]:
      """
      Runs the full order: resolve_secrets -> beanie -> checkpointer -> blob storage -> tracer ->
      llm factory (+litellm check) -> mcp -> prompt store -> tool registry -> SeederService.seed_all()
      -> build each agent (build(), which registers tools) -> build each workflow (build()) ->
      register workflows in WorkflowRegistry (also registers their tools) -> build SupervisorAgent
      LAST (depends on workflow tools already being registered). Returns
      (supervisor, {agent_name: agent}, {workflow_name: workflow}).
      """

STEP 5 — Verify (this story's own scope — full create_full_system() is exercised once US-037–040
  land, in main.py's --demo all, US-041):
  python -c "
  import asyncio
  from mhlabs_agents.factory import (
      build_beanie, build_checkpointer, build_tracer, build_llm_provider_factory,
      build_shared_tool_registry,
  )
  from mhlabs_agents.shared.config.settings import Settings
  from mhlabs_agents.shared.models.agent_config_document import MemoryConfig
  import os
  os.environ.setdefault('MONGODB_URI', 'mongodb://localhost:27017')
  os.environ.setdefault('MONGODB_DB_NAME', 'mhlabs_agents_dev')
  os.environ['ENVIRONMENT'] = 'development'
  os.environ.setdefault('AZURE_KEY_VAULT_URL', '')
  async def run():
      settings = Settings()
      await build_beanie(settings)
      cp = await build_checkpointer(settings, MemoryConfig())
      tracer = build_tracer(settings)
      llm_factory = build_llm_provider_factory(settings)
      registry = build_shared_tool_registry()
      print('factory.py shared-wiring functions OK — checkpointer:', type(cp).__name__)
  asyncio.run(run())
  "

STEP 6 — git add -A
          git commit -m "US-036: factory.py per SPEC.md §23"
          git push origin feature/phase9-factory

ACCEPTANCE CRITERIA:
- The wiring order matches §23 exactly — resolve_secrets first, SupervisorAgent last.
- Every create_*_agent/create_*_workflow function matches §23's explicit signature.
- create_full_system() is the ONLY entry point main.py (US-041) will call — no second bootstrap path.
- No hardcoded strings outside constants.py.
- ruff clean (import errors for not-yet-existing agents/ modules are expected and fine at this
  point — those resolve once US-037–040 land; ruff itself should still be clean on syntax/style).
```
