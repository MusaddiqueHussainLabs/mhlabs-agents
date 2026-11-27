# US-042 — Runtime provider selection: Settings fields + per-axis factory functions

```
You are implementing US-042 (rewritten for v0.6.0 — see SPEC.md §0): this repo no longer uses any
scaffolding engine (Cookiecutter/cruft/Copier are gone entirely, per SPEC.md §0's v0.6.0 entry).
Every provider/backend axis that used to be a generation-time choice is now real, complete,
always-present Python code, selected at RUNTIME via plain `.env` values read by `Settings`
(pydantic-settings). This story builds that runtime-selection mechanism and every concrete
provider implementation it dispatches to. If your session previously saw an older version of this
story about `copier/copier.yml`, `cookiecutter.json`, or `hooks/`, disregard it completely — none
of that exists in this codebase anymore.

STEP 1 — Read SPEC.md completely. Pay close attention to:
  §4  (Runtime Configuration & Provider Selection — the full Settings field table, the
       `if`/`elif`/`raise` factory function shape, and the "making this repo your own" steps)
  §8  (Shared Infrastructure Layer — `BaseSecretsProvider`, `BaseBlobStorageProvider` ABC
       signatures and the concrete-implementation tables for each)
  §17 (Checkpointer Backend)
  §20 (Observability — Zero-Latency Contract, `CompositeTracer`)
  §23 (Factory Functions — the full `factory.py` wiring order)
Read CLAUDE.md completely, in particular rule 9 (provider modules stay swappable) and rule 5
(respect existing patterns — the factory-function pattern this story establishes for every axis).

STEP 2 — Read these existing files before making any change (they define the ABCs and constants
  this story's concrete classes must implement against):
  src/mhlabs_agents/shared/secrets/base_secrets_provider.py
  src/mhlabs_agents/shared/storage/base_blob_storage_provider.py
  src/mhlabs_agents/shared/observability/base_tracer.py
  src/mhlabs_agents/shared/config/settings.py (as it exists so far)
  src/mhlabs_agents/shared/constants.py

STEP 3 — Branch:
  git checkout develop && git pull origin develop
  git checkout -b feature/phase12-runtime-provider-selection

STEP 4 — Add every Settings field from §4's table to `shared/config/settings.py`:
  SECRETS_PROVIDER, OBJECT_STORAGE_PROVIDER, CHECKPOINTER, LLM_ROUTING, LLM_OBSERVABILITY,
  PLATFORM_OBSERVABILITY, MCP_ENABLED, DYNAMIC_SKILLS_ENABLED — each with the exact allowed string
  values (or bool) §4 lists, and the matching default. Add validation (a `field_validator` or
  equivalent) that rejects any value not in the allowed set, raising a constants-first error
  message (rule 3) rather than letting an invalid string silently reach a factory function's
  `else: raise` branch at first use.

STEP 5 — Implement all four `BaseSecretsProvider` concrete classes in `shared/secrets/` (§8's
  table): `AzureKeyVaultProvider`, `AwsSecretsManagerProvider`, `GcpSecretManagerProvider`,
  `HashicorpVaultProvider`. Each is real, working code — not a stub — implementing `load_all()`,
  `get()`, `get_optional()` against its actual SDK. Add the matching factory function (constants-
  first error message on the `else` branch):
  def create_secrets_provider(settings: Settings) -> BaseSecretsProvider:
      if settings.secrets_provider == "azure_keyvault": return AzureKeyVaultProvider(settings)
      elif settings.secrets_provider == "aws_secrets_manager": return AwsSecretsManagerProvider(settings)
      elif settings.secrets_provider == "gcp_secret_manager": return GcpSecretManagerProvider(settings)
      elif settings.secrets_provider == "hashicorp_vault": return HashicorpVaultProvider(settings)
      else: raise ValueError(ERR_UNKNOWN_SECRETS_PROVIDER.format(value=settings.secrets_provider))
  Never `match`/`case` for this dispatch (SPEC.md §0 v0.5.1 / §4 — an `if`/`elif`/`else: raise`
  chain always has a valid final branch; a `match` with zero matching `case` arms does not apply
  here since Python allows a wildcard `case _`, but this repo standardizes on `if`/`elif` for every
  provider-dispatch factory regardless, for consistency across all six axes below).

STEP 6 — Implement all four `BaseBlobStorageProvider` concrete classes in `shared/storage/`:
  `AzureBlobProvider`, `AwsS3Provider`, `GcpCloudStorageProvider`, `MinioProvider` (MinIO is
  S3-API-compatible — implement via the same `boto3` client as `AwsS3Provider` with a configurable
  endpoint URL, per §8). Add `create_blob_storage_provider(settings)` following the same
  if/elif/raise shape as STEP 5.

STEP 7 — Implement the `CHECKPOINTER` dispatch in `shared/db/`: a `create_checkpointer_saver(
  settings, memory_config)` factory returning the right `BaseCheckpointSaver` for `mongodb` /
  `redis` / `in_memory` (§17), same if/elif/raise shape.

STEP 8 — Implement the observability backends in `shared/observability/`: one tracer file per
  `LLM_OBSERVABILITY`/`PLATFORM_OBSERVABILITY` value (`LangfuseTracer`, `AppInsightsTracer`,
  `AwsCloudwatchTracer`, `GcpCloudMonitoringTracer`, `OtelPrometheusTracer`, all subclassing
  `BaseTracer`), and update `CompositeTracer`'s construction in `factory.py` (§23) to build the
  list of active tracers by checking `settings.llm_observability`/`settings.platform_observability`
  directly (no factory-function indirection needed here since more than one tracer can be active
  simultaneously — `CompositeTracer` just conditionally appends).

STEP 9 — Implement `LLMProviderFactory` (`shared/llm/llm_provider_factory.py`) with a real,
  working branch for all six providers (`anthropic`, `openai`, `azure_openai`, `aws_bedrock`,
  `gcp_vertex_ai`, `ollama_self_hosted`), dispatched on the per-agent `LLMConfig.provider` value
  (§8, §23 — this was never a repo-wide setting; it's the same per-agent Mongo config it always
  was, just with all six branches always present now instead of generation-time-pruned). Use
  if/elif/raise, never match/case. Implement `shared/llm/litellm_router_client.py` +
  `litellm_config.yaml` as real, working code too — only actually invoked when
  `settings.llm_routing == "litellm_auto_router"` (§8).

STEP 10 — Wire `MCP_ENABLED` and `DYNAMIC_SKILLS_ENABLED` as plain runtime checks (not factory
  dispatch, since they're booleans, not multi-way choices): `startup.py` only initializes
  `MCPServerRegistry`/`MCPClientFactory` if `settings.mcp_enabled`; `SkillMiddleware` only attempts
  to load any `DynamicSkill` if `settings.dynamic_skills_enabled`.

STEP 11 — Update `factory.py`'s wiring order (§23) to call the new factory functions from STEPs
  5-9 in the documented order, and to gate STEP 10's two flags correctly.

STEP 12 — Verify — this is a local repo, not a generated one, so verification is direct:
  pip install -r requirements.txt
  python -c "import ast, pathlib; [ast.parse(p.read_text(), filename=str(p)) for p in pathlib.Path('src').rglob('*.py')]"
  ruff check .
  Configure `.env` for each of a few different axis combinations in turn (e.g.
  SECRETS_PROVIDER=hashicorp_vault, then back to azure_keyvault; CHECKPOINTER=redis, then back to
  mongodb) and confirm `python main.py --demo secrets` / `--demo checkpointer` / `--demo storage`
  pass under each, proving the factory functions actually dispatch correctly at runtime — not just
  that the code imports cleanly.
  python main.py --demo all

STEP 13 — git add -A
           git commit -m "US-042: runtime provider selection via Settings + per-axis factory functions per SPEC.md §4/§23"
           git push origin feature/phase12-runtime-provider-selection

ACCEPTANCE CRITERIA:
- Every provider/backend in SPEC.md §4's table is real, working code — no stubs, no
  `NotImplementedError` placeholders.
- Every factory function is a plain `if`/`elif`/`else: raise` chain with a constants-first error
  message on the final branch — never `match`/`case`.
- Switching `SECRETS_PROVIDER`/`OBJECT_STORAGE_PROVIDER`/`CHECKPOINTER` in `.env` and re-running
  the matching `--demo` scenario actually exercises the newly-selected provider, proving runtime
  dispatch works, not just that all branches exist syntactically.
- `MCP_ENABLED`/`DYNAMIC_SKILLS_ENABLED` correctly gate whether their subsystems initialize/load
  anything at all, without requiring any code deletion to "turn off."
- `python main.py --demo all` passes with the repo's default `.env` values.
```
