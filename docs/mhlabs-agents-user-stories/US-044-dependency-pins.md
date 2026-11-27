# US-044 — `pyproject.toml`, `requirements.txt`, `requirements-dev.txt` (plain, flat)

```
You are implementing US-044 (rewritten for v0.6.0 — see SPEC.md §0): every dependency is a plain,
always-present entry — there is no `.jinja` templating and no per-axis conditional dependency
list. Every provider ships as real code (US-042), so every provider's SDK is always installed by
`pip install -r requirements.txt`, regardless of which provider a given clone actually uses.
Establishing the exact-pin/floor policy as a real, repeatable process is still this story's other
half, unchanged from before.

STEP 1 — Read SPEC.md completely. Pay close attention to:
  §22 (pyproject.toml / requirements.txt Policy — exact pins in requirements.txt, floor
       constraints in pyproject.toml, the periodic refresh-process rationale, the "core" and
       "provider/backend" dependency lists, now both always-present rather than conditional)
Read CLAUDE.md completely, in particular rule 8.

STEP 2 — Read these existing files before making any change:
  Every requirements.txt/pyproject.toml edit made incidentally in earlier stories — collect the
  FULL set of packages already added, so this story doesn't duplicate or drop any of them.

STEP 3 — Branch:
  git checkout develop && git pull origin develop
  git checkout -b feature/phase13-dependency-pins

STEP 4 — Write `pyproject.toml`'s `[project.dependencies]` with floor constraints (`>=`) covering
  BOTH lists from §22 in full, always present, no conditionals: the core list (langchain,
  langchain-community, langgraph, langgraph-checkpoint, langgraph-checkpoint-mongodb, beanie,
  pymongo, pydantic, pydantic-settings, httpx, tenacity, structlog, anyio, uuid6) and the full
  provider/backend list (langchain-anthropic, langchain-openai, langchain-aws,
  langchain-google-vertexai, langchain-ollama, langchain-mcp-adapters, mcp, restrictedpython,
  azure-identity, azure-keyvault-secrets, boto3, google-cloud-secret-manager, hvac,
  azure-storage-blob, google-cloud-storage, a Redis LangGraph checkpoint package, langfuse,
  azure-monitor-opentelemetry, google-cloud-monitoring, google-cloud-logging, opentelemetry-sdk,
  opentelemetry-exporter-otlp, watchtower or equivalent).

STEP 5 — Write `requirements.txt` mirroring the exact same full list with EXACT pins (`==`)
  instead of floors — look up the current latest stable version of every package on PyPI right
  now and pin to that; confirm the full set resolves together with zero conflicts (this repo
  installs every provider's SDK simultaneously, so a real conflict here is now a real blocker,
  not something a generation-time prune would have hidden). Add the header comment: "# Exact
  pins, refreshed periodically — see SPEC.md §22. Do not hand-edit floors here; this file must
  always be fully reproducible on its own."

STEP 6 — Create `requirements-dev.txt`:
  -r requirements.txt
  ruff==<latest>
  mypy==<latest>
  build==<latest>
  twine==<latest>
  (pip-tools or uv, optional, per §22's complementary-detail note)

STEP 7 — Write a short docs/DEPENDENCY_REFRESH.md (or a section in CLAUDE.md) documenting the
  periodic refresh PROCESS per §22: how often, who runs it, what command re-resolves latest
  versions, and the rule that a bump requiring a `pyproject.toml` floor change must be called out
  explicitly in that refresh's PR description.

STEP 8 — Verify:
  pip install -r requirements.txt   # must resolve with zero conflicts, installing every provider's SDK
  python main.py --demo secrets
  python main.py --demo all

STEP 9 — git add -A
          git commit -m "US-044: pyproject.toml + requirements.txt (plain, always-present) + requirements-dev.txt per SPEC.md §22"
          git push origin feature/phase13-dependency-pins

ACCEPTANCE CRITERIA:
- requirements.txt uses exact == pins everywhere, no >= or unpinned entries.
- pyproject.toml uses >= floors everywhere in [project.dependencies], no exact pins.
- Every package from §22's core and provider/backend lists is present, always — no conditional
  inclusion, no `.jinja` file anywhere.
- `pip install -r requirements.txt` resolves with zero conflicts installing the full set.
- requirements-dev.txt begins with `-r requirements.txt` and adds ONLY dev/test tooling.
- The refresh-process documentation exists and is discoverable.
```
