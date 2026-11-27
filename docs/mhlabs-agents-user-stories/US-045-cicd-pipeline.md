# US-045 — `azure-pipelines.yml`

```
You are implementing US-045: the Azure DevOps CI/CD pipeline — trigger strategy, variables,
stages, prerequisites, and the full YAML, matching SPEC.md §29 exactly, including the PR-gated
`main.py --demo all` step that this repo's own CLAUDE.md calls out as a deliberate improvement
over the source healthcare_agents pipeline (which has no PR gate at all).

STEP 1 — Read SPEC.md completely. Pay close attention to:
  §29 (Azure DevOps CI/CD Pipeline — the ENTIRE section: Trigger Strategy diagram, Pipeline
       Variables table, Pipeline Stages detail, Pre-requisites, and the COMPLETE
       azure-pipelines.yml code block)
  §27 (main.py --demo all — what the Lint & Verify stage actually runs)
  §22 (dependency policy — requirements-dev.txt is what the Lint & Verify stage installs)
Read CLAUDE.md completely, in particular the PR description template's checklist item
"`python main.py --demo all` passes".

STEP 2 — Read these existing files before making any change:
  main.py                (US-041 — confirm the exact --demo all invocation this pipeline calls)
  requirements-dev.txt    (US-044)
  pyproject.toml.jinja / requirements.txt.jinja (US-044)

STEP 3 — Branch:
  git checkout develop && git pull origin develop
  git checkout -b feature/phase14-cicd-pipeline

STEP 4 — Create azure-pipelines.yml at the repo root with EXACTLY the structure from SPEC.md §29:
  - trigger: branches include refs/tags/v*, paths exclude '*' (tags only trigger Build/Publish).
  - pr: branches include [develop, main].
  - variables: pythonVersion, artifactFeedName (use "mhlabs_agents-feed" per this repo's
    renamed package name).
  - stage LintAndVerify: condition on PullRequest reason; UsePythonVersion@0; pip install -r
    requirements-dev.txt; ruff check .; mypy src/; python main.py --demo all (with MONGODB_URI/
    AZURE_KEY_VAULT_URL/ENVIRONMENT=development env vars from pipeline variables).
  - stage Build: condition on tag push; UsePythonVersion@0; pip install build twine; python -m
    build; twine check dist/*; publish dist artifact.
  - stage Publish: depends on Build, same tag condition; download dist artifact;
    TwineAuthenticate@1 against artifactFeedName; twine upload --skip-existing.

STEP 5 — Set up the pipeline pre-requisites documented in §29 (these are Azure DevOps portal
  actions, not code — do them once, note in the PR description that you did):
  - Create the Azure Artifacts feed matching artifactFeedName.
  - Grant the pipeline's identity Contributor access to that feed.
  - Create a pipeline variable group holding MONGODB_URI (ephemeral CI test database) and
    AZURE_KEY_VAULT_URL (CI-scoped Key Vault, never production's) as secret variables.

STEP 6 — Verify (this can only be fully verified by actually running the pipeline in Azure
  DevOps once pushed — locally, confirm the YAML is syntactically valid and mirrors main.py's
  actual CLI surface):
  python -c "import yaml; yaml.safe_load(open('azure-pipelines.yml')); print('azure-pipelines.yml is valid YAML')"
  python main.py --demo all   # exactly what the LintAndVerify stage will run — confirm it still
                                # passes locally before pushing, since CI will run this exact command

STEP 7 — git add -A
          git commit -m "US-045: azure-pipelines.yml per SPEC.md §29"
          git push origin feature/phase14-cicd-pipeline

  Push this branch and open the PR — this is the first PR where you should also confirm the
  pipeline actually runs green in Azure DevOps once the PR is raised (this backlog's stories tell
  you to implement and check in; you always raise the PR and merge, but watch this specific
  pipeline's first real run since it's exercising live CI for the first time).

ACCEPTANCE CRITERIA:
- The PR-triggered stage runs ruff, mypy, then `python main.py --demo all` as the sole
  verification gate — no pytest step anywhere (no tests/ directory exists).
- Tags only trigger Build/Publish, never plain branch pushes.
- Publish uses --skip-existing so a re-run after partial failure is safe.
- Pipeline variables/secrets are never hardcoded into the YAML — all via variable groups.
- YAML is syntactically valid and matches §29's structure exactly.
```
