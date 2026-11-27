# US-047 — RETIRED (superseded by the v0.6.0 scaffolding removal)

```
This story is retired, not implemented. It was written to fix three defects in the
Cookiecutter+cruft scaffolding mechanism (naive post-gen-hook line-filtering corrupting
llm_provider_factory.py, invalid version pins, API signature drift between generated code and
pinned packages). SPEC.md §0's v0.6.0 entry removed that scaffolding mechanism entirely — there is
no more generation-time code pruning, no more `hooks/post_gen_project.py`, and no more
generation-time dependency conditionals for any of this story's three findings to apply to.

Do not implement this story. Its root cause (mutating/pruning generated Python source at
generation time) no longer exists as a mechanism in this codebase. The equivalent, still-live
concerns are covered by:
- US-042 (runtime provider selection — every provider ships as real, always-present code; no
  post-hoc pruning surgery of any kind, so the line-filtering-corruption defect class is
  structurally impossible now).
- US-044 (dependency pin audit — still a real, ongoing concern; addressed there directly against
  a plain, flat, always-installed dependency list rather than a per-axis conditional one).
- API signature drift against pinned packages is an ordinary bug class now, not a
  scaffolding-specific one — track and fix it the same way you would any other dependency-version
  bug, via the periodic refresh process (SPEC.md §22) and normal code review, not a dedicated story.
```
