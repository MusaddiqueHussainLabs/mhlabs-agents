# US-048 — RETIRED (superseded by the v0.6.0 scaffolding removal)

```
This story is retired, not implemented. It was written to fix a regression where a fix for
US-047's post-gen-hook bug introduced a NEW defect: generated `match`/`case` dispatch blocks with
invalid syntax whenever every `include_llm_*` flag rendered false at generation time. SPEC.md
§0's v0.6.0 entry removed the entire mechanism this bug depended on — there is no more
generation-time flag rendering, no more conditionally-empty dispatch blocks, and no more
`match`/`case` at all in this codebase's provider-dispatch factory functions (US-042 standardizes
every one of them on a plain `if`/`elif`/`else: raise` chain instead, specifically to make this
whole defect class structurally impossible rather than merely fixed once).

Do not implement this story. If you're looking for the current provider-dispatch pattern, see
SPEC.md §4/§23 and US-042 — every factory function there always has a valid final `else: raise`
branch, regardless of any runtime `.env` value, so there is no equivalent "empty dispatch block"
failure mode to guard against anymore.

The other half of this story — closing out the dependency-pin audit — remains a live concern and
is covered directly by US-044 against this repo's plain, flat, always-installed dependency list.
```
