# US-052 — `LLMProviderFactory` on `init_chat_model()` + structured input/output envelope

```
You are implementing US-052, story 4 of 6 in the `create_agent()` migration (read SPEC.md §0's
v0.7.0 entry first if you haven't in a prior session). This story depends on US-049. Its scope is
two related but separable pieces of work — do both, they're grouped in one story because they both
touch `AgentConfigDocument.llm`/`AgentInput`/`AgentOutput` and are easiest to review together:
(1) rewriting `LLMProviderFactory` around `init_chat_model()`, and (2) formalizing structured
input/output on the canonical envelope.

STEP 1 — Read SPEC.md completely. Pay close attention to:
  §6  (MongoDB Collections — `LLMConfig`, especially `as_model_string()`'s docstring)
  §7  (Canonical I/O Schemas — the full "Reconciling structured input/output with the canonical
       envelope" subsection: `AgentInput`'s optional strict input schema hook, `AgentOutput`'s
       `structured_response` field)
  §8  (Shared Infrastructure Layer — the full `LLMProviderFactory` rewrite: the `init_chat_model`
       table of provider prefixes/kwargs/credential mechanisms, the "verify at implementation
       time" caveat, the two ways `BaseAgent.build()` can hand a model to `create_agent()`, the
       LiteLLM auto-routing section unchanged from before)
  §10 (BaseAgent ABC — `_input_schema()`'s hook, `_result_model()`'s existing hook, and how
       `build()`'s step 9 chooses between `config.llm.as_model_string()` and a pre-built
       `BaseChatModel` from `LLMProviderFactory`)
Read CLAUDE.md completely.

STEP 2 — Read the existing `shared/llm/llm_provider_factory.py`, `shared/models/pydantic_io.py`,
  `shared/models/agent_config_document.py` (specifically `LLMConfig`) in full before changing
  anything.

STEP 3 — Branch:
  git checkout develop && git pull origin develop
  git checkout -b feature/phase16-llm-factory-structured-io

STEP 4 — Rewrite `LLMProviderFactory.build()` around `init_chat_model("<provider>:<model>",
  **provider_kwargs)` for all six providers, per SPEC.md §8's table. Implement
  `LLMConfig.as_model_string()` (§6) if not already present — it must already exist per the spec's
  note that earlier work anticipated this shape; confirm its exact output format
  (`"azure_openai:{azure_deployment}"`, etc.) matches §8's table precisely. Implement
  `build_for_agent(self, config: AgentConfigDocument) -> BaseChatModel` as `self.build(config.llm)`.
  Raise `LLMProviderError(ERR_LLM_PROVIDER_UNKNOWN...)` on an unrecognized provider — add that
  constant to `shared/constants.py` first if it doesn't already exist (rule 3). Verify the exact
  `init_chat_model` provider-prefix strings and required kwargs (`azure_deployment`,
  `azure_endpoint`, `region_name`, `project`/`location`, `base_url`) against the actual installed
  `langchain`/`langchain-<provider>` package version — do not trust SPEC.md §8's table blindly if
  it disagrees with what the installed package actually accepts; SPEC.md itself says to verify
  this at implementation time, and this is that time. If a discrepancy is found, note it in your
  PR description rather than silently reconciling it without comment.

STEP 5 — Update `BaseAgent.build()`'s step 9 (already stubbed by US-049) to actually implement the
  two-path logic SPEC.md §8 describes: try `config.llm.as_model_string()` passed straight to
  `create_agent(model=...)` first; fall back to a pre-built `BaseChatModel` from
  `LLMProviderFactory.build_for_agent(config)` when `config.llm.provider` is one of
  `{azure_openai, aws_bedrock, gcp_vertex_ai, ollama_self_hosted, litellm_router}`.

STEP 6 — Implement the structured I/O reconciliation on `shared/models/pydantic_io.py` per SPEC.md
  §7: add an optional input-schema validation hook to `AgentInput` (`validated_payload(schema)`, or
  whatever exact method name §7 specifies — match it precisely, don't invent a different name), and
  add `structured_response: BaseModel | None` to `AgentOutput`, populated from
  `result["structured_response"]` when the agent declared a `response_format`. Confirm both hooks
  are additive/opt-in — an agent with no `_input_schema()` override and no `response_format` must
  continue producing exactly the same `AgentInput`/`AgentOutput` shape as before this migration;
  existing consumers that only ever deal in the generic envelope must not need any change.

STEP 7 — Wire `_result_model()` into `create_agent(response_format=self._result_model(), ...)` in
  `BaseAgent.build()` (this may already be partially done by US-049 as a stub — confirm/complete
  it here) and confirm `invoke()`/`astream()`'s terminal output actually populates
  `AgentOutput.structured_response` from the compiled graph's `result["structured_response"]`.
  Raise `StructuredOutputError(ERR_STRUCTURED_OUTPUT_PARSE...)` if it fails to populate (§10) —
  add that constant to `shared/constants.py` first if missing.

STEP 8 — Verify:
  ruff check .
  python main.py --demo llm
  python main.py --demo llm-router
  python main.py --demo research-agent
  python main.py --demo writer-agent
  python main.py --demo supervisor
  Manually confirm (e.g. via a throwaway script or a REPL session, not committed) that
  `agents["example_research"].invoke(...)`'s returned `AgentOutput.structured_response` is a real,
  populated `ExampleResearchResult` instance — this is the concrete proof this story actually
  works end to end, beyond "the code imports and doesn't crash."

STEP 9 — git add -A
          git commit -m "US-052: LLMProviderFactory on init_chat_model() + structured input/output envelope per SPEC.md §7/§8"
          git push origin feature/phase16-llm-factory-structured-io

ACCEPTANCE CRITERIA:
- `LLMProviderFactory` builds every one of the six LLM providers via `init_chat_model(...)`, with
  provider-specific kwargs verified against the actually-installed LangChain version, any
  discrepancy from SPEC.md §8's table called out explicitly in the PR.
- `BaseAgent.build()` correctly chooses between a bare model string and a pre-built `BaseChatModel`
  per SPEC.md §8's two-path rule.
- `AgentOutput.structured_response` is populated whenever an agent declares a `response_format`,
  and is `None`/absent with zero behavior change for agents that don't (backward compatible).
- `AgentInput`'s optional input-schema hook is implemented, opt-in, and does not affect any
  existing agent that doesn't override `_input_schema()`.
- `python main.py --demo llm`, `--demo llm-router`, `--demo research-agent`, `--demo writer-agent`,
  `--demo supervisor` all pass.
```
