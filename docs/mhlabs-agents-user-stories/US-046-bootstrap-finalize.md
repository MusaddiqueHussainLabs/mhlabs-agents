# US-046 — Repo root docs, final sign-off

```
You are implementing US-046: the final backlog story — closing out the repo bootstrap by
confirming SPEC.md/CLAUDE.md are accurate to what was actually built, and running one last full
verification pass before declaring v1 of this boilerplate done.

STEP 1 — Read SPEC.md completely, start to finish, one more time — §0 through §30. As you read,
  note any place where the ACTUAL implementation (across US-001 through US-045) diverged from
  what SPEC.md describes (e.g. a class name, a method signature, a file path). This is expected
  to be a short list, if any — the whole point of this backlog was implementing exactly to spec.
Read CLAUDE.md completely.

STEP 2 — Read the full repo tree as it stands after US-045, top to bottom — every file under
  src/{{ package_name }}/ (as generated from the template, or the template's own source form),
  main.py, factory.py, copier/, azure-pipelines.yml, pyproject.toml/requirements*.txt, .env.example.

STEP 3 — Branch:
  git checkout develop && git pull origin develop
  git checkout -b feature/phase15-bootstrap-finalize

STEP 4 — Reconcile any divergence found in STEP 1:
  - If the CODE is right and SPEC.md is stale/imprecise: update SPEC.md's changelog with a new
    version entry (e.g. v0.4.1) describing the correction, and fix the relevant section(s) —
    additive/corrective only, do not restructure sections wholesale in this story.
  - If SPEC.md is right and the CODE diverged: fix the code, not the spec — SPEC.md is the
    single source of truth per CLAUDE.md rule 1; do not "fix" the spec to match an accidental
    implementation shortcut.
  - If you're unsure which is authoritative for a specific discrepancy: stop and ask, per
    CLAUDE.md's "if something is not in the spec, ask — do not invent" rule; do not guess.

STEP 5 — Confirm CLAUDE.md's rule 8 (dependency pin policy) accurately reflects what US-044
  actually implemented, and that CLAUDE.md's project structure reminder matches the real
  src/{{ package_name }}/ tree exactly (update either document if they've drifted from each other
  over the course of US-001–045).

STEP 6 — Final full verification pass:
  ruff check .
  mypy src/
  python main.py --demo all
  All three must pass cleanly, with zero warnings suppressed.

  Then confirm the Copier generation path one more time end-to-end:
  copier copy . /tmp/final-check --defaults
  cd /tmp/final-check && pip install -r requirements.txt && python main.py --demo all

STEP 7 — git add -A
          git commit -m "US-046: bootstrap finalize — reconcile SPEC.md/CLAUDE.md with implementation, final --demo all sign-off"
          git push origin feature/phase15-bootstrap-finalize

  This is the last story in the backlog (US-001–046 = SPEC.md §26's full 46-step implementation
  order). Once this PR merges to develop and develop is promoted to main, mhlabs_agents
  v1 is a complete, working, Copier-generatable reference implementation.

ACCEPTANCE CRITERIA:
- ruff check ., mypy src/, and python main.py --demo all all pass with no errors or warnings.
- A project freshly generated via `copier copy . /tmp/final-check --defaults` independently
  passes `python main.py --demo all` too — the template and the source tree are provably in sync.
- SPEC.md and CLAUDE.md accurately describe the implementation as it actually exists — no stale
  section, no undocumented divergence.
- No open TODOs or placeholder code remain in any production code path (stub skills like
  WebSearchSkill/DraftSummarySkill are fine — they are DELIBERATELY marked stubs per §15, not
  accidental placeholders).
```
