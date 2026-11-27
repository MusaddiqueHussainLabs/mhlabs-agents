# US-043 — `.env.example` (plain, flat, no templating)

```
You are implementing US-043 (rewritten for v0.6.0 — see SPEC.md §0): `.env.example` is a plain,
ordinary text file with every field always present — there is no Jinja, no `.jinja` suffix, no
conditional rendering of any kind. Every provider/backend axis ships as real code (US-042), so
every field for every provider belongs in this one file, always, regardless of which value each
axis is actually set to.

STEP 1 — Read SPEC.md completely. Pay close attention to:
  §21 (Settings & .env.example — the full field table AND the complete, literal `.env.example`
       content to reproduce exactly)
  §4  (Runtime Configuration & Provider Selection — confirms which Settings fields exist and what
       each one's allowed values are)
Read CLAUDE.md completely.

STEP 2 — Read these existing files before making any change:
  .env.example (if a prior draft exists)
  shared/config/settings.py (US-042 — confirm every field name here matches a real Settings field)

STEP 3 — Branch:
  git checkout develop && git pull origin develop
  git checkout -b feature/phase13-env-example

STEP 4 — Write `.env.example` to reproduce SPEC.md §21's rendered block exactly: every field for
  every provider present, grouped by axis with a comment header, the active-by-default axis
  values (`SECRETS_PROVIDER=azure_keyvault`, `OBJECT_STORAGE_PROVIDER=azure_blob`,
  `CHECKPOINTER=mongodb`, `LLM_ROUTING=direct`, `LLM_OBSERVABILITY=langfuse`,
  `PLATFORM_OBSERVABILITY=none`, `MCP_ENABLED=true`, `DYNAMIC_SKILLS_ENABLED=true`) filled with
  real placeholder-shaped values, and every other provider's fields present but blank — never
  omitted. Include the per-provider local-dev auth hint comments (`az login` for azure_keyvault,
  etc.) next to each secrets-provider block, even the inactive ones, so a team that switches
  `SECRETS_PROVIDER` later has the hint already there instead of needing to look it up in §21.

STEP 5 — Verify:
  cp .env.example .env
  python -c "from shared.config.settings import Settings; Settings()"   # loads without error
  Edit a copy of .env to flip SECRETS_PROVIDER to each of the other three values in turn and
  confirm Settings() still loads without a validation error (the fields exist even when blank;
  only actually calling `resolve_secrets()` against a blank provider should fail, not `Settings()`
  construction itself).
  python main.py --demo secrets   # against the default azure_keyvault block

STEP 6 — git add -A
          git commit -m "US-043: plain, flat .env.example covering every provider always, per SPEC.md §21"
          git push origin feature/phase13-env-example

ACCEPTANCE CRITERIA:
- Every field in §21's table is present in `.env.example`, always — no conditional inclusion of
  any kind, no `.jinja` file anywhere in the repo.
- The four axis values active by default match SPEC.md §21 exactly and are filled with realistic
  placeholder values; every other provider's fields are present but blank.
- No secret VALUES are ever committed — only field names with empty/placeholder defaults.
- `Settings()` constructs successfully from a `.env` copied straight from this file.
- The file is valid dotenv syntax start to finish.
```
