# Releasing mhlabs_agents to PyPI

Releases are published by GitHub Actions (`.github/workflows/release.yml`) using **PyPI Trusted Publishing**
(OpenID Connect): PyPI trusts a specific repository + workflow + environment, so **no API token is stored anywhere**.

> First time? Do the very first release by hand with [MANUAL_RELEASE.md](MANUAL_RELEASE.md), then come back here to automate.

Flow for a tag `vX.Y.Z`: `build` → `publish-testpypi` → **manual approval** → `publish-pypi` → `github-release`.

---

## One-time setup

### 1. Create the repository and push
```bash
git init -b main
git add .
git commit -m "chore: initial import"
git remote add origin https://github.com/<OWNER>/mhlabs_agents.git
git push -u origin main
```
Then fill in the placeholders: `[project.urls]` in `pyproject.toml` (Homepage / Repository / Issues) and the owner
in `.github/CODEOWNERS`. (`mhlabs-agents` was unclaimed on PyPI when this was prepared — check again before you start.)

### 2. Repository rules (Settings → Rules → Rulesets → New ruleset → *Import a ruleset*)
Import both files from `.github/rulesets/`:
- `main-protection.json` — PR required, 1 approval, stale approvals dismissed, conversations resolved, required check
  `ci-ok`, up-to-date branch, linear history, no force-push, no deletion.
- `protect-release-tags.json` — tags `v*` cannot be deleted or moved.

The required check `ci-ok` only appears in the picker **after CI has run once** — push a branch / open a PR first.
If you are the only maintainer and cannot approve your own PRs, set *required approving reviews* to `0` (keep
everything else) or add a second reviewer.

### 3. GitHub environments (Settings → Environments)
- `testpypi` — no restrictions needed.
- `pypi` — add **Required reviewers** (yourself and/or a teammate). This is the manual approval gate before anything
  reaches real PyPI. Optionally restrict *Deployment branches and tags* to `v*`.

### 4. PyPI: register the trusted publisher (no project needs to exist yet)
At https://pypi.org/manage/account/publishing/ → *Add a new pending publisher*:

| Field | Value |
|---|---|
| PyPI project name | `mhlabs-agents` |
| Owner | your GitHub user/org |
| Repository name | `mhlabs_agents` |
| Workflow name | `release.yml` |
| Environment name | `pypi` |

Do the same at https://test.pypi.org/manage/account/publishing/ with environment name `testpypi`
(TestPyPI is a separate site with a separate account). The first successful publish creates the project.
Enable 2FA on both accounts.

---

## Releasing

1. **Prepare** on a branch `chore/release-X.Y.Z`: set `version` in `pyproject.toml`, move the `[Unreleased]` notes in
   `CHANGELOG.md` under a new `## [X.Y.Z] - YYYY-MM-DD` heading. Open a PR; merge when `ci-ok` is green.
2. **Local pre-release gate** on updated `main` (needs the local stack from README; this is not run in CI):
   ```bash
   python main.py --demo all
   python example_usage.py
   for f in examples/0*.py; do python "$f" || break; done
   python -m build && twine check dist/* && python scripts/check_dist.py
   ```
   Then test the wheel **the way a consumer gets it** — a clean virtualenv resolving the published version ranges:
   ```bash
   python -m venv /tmp/consumer && /tmp/consumer/bin/pip install dist/*.whl
   /tmp/consumer/bin/python examples/02_custom_agent.py     # run with the same .env / local stack
   ```
3. **Optional dry run** (no PyPI): Actions → *Release* → *Run workflow* on `main` → publishes to TestPyPI only. Verify:
   ```bash
   pip install -i https://test.pypi.org/simple/ --extra-index-url https://pypi.org/simple/ mhlabs_agents==X.Y.Z
   ```
   (TestPyPI refuses a version that already exists; the workflow uses `skip-existing`, bump the version if you need
   to re-test different contents.)
4. **Tag and push:**
   ```bash
   git switch main && git pull
   git tag -a vX.Y.Z -m "vX.Y.Z" && git push origin vX.Y.Z
   ```
   The workflow builds, publishes to TestPyPI, then **waits for your approval** on the `pypi` environment. Approve it
   in the Actions run → PyPI publish → GitHub Release is created with generated notes.
5. **Verify:** `pip install mhlabs_agents==X.Y.Z` in a fresh virtualenv, `python -c "import mhlabs_agents; print(mhlabs_agents.__version__)"`.

PyPI never allows replacing a published version. If something is wrong: **yank** the release on PyPI (Manage →
Options → Yank) and publish `X.Y.(Z+1)` — never delete and re-upload.

## Hotfix
```bash
git switch -c fix/<topic> vX.Y.Z      # branch from the released tag
# fix, PR into main (the fix must land on main first), then release vX.Y.(Z+1) as above
```
Only introduce a long-lived `release/X.Y` branch when you actually need to maintain an older line.

## Troubleshooting
| Symptom | Cause / fix |
|---|---|
| `invalid-publisher` / "no trusted publisher" on upload | The PyPI publisher fields don't match exactly (project, owner, repo, `release.yml`, environment `pypi`/`testpypi`). |
| Tag build fails at "Tag must equal the pyproject version" | Tag `v0.0.2` but `pyproject.toml` still says `0.0.1`; fix the version, delete the unpublished tag, re-tag. |
| `ci-ok` is not selectable in the ruleset | CI has not run yet on this repository; open a PR first. |
| `400 File already exists` | That version is on PyPI/TestPyPI already; bump the version. |
| Dependabot PR fails `smoke` | It raised the pin in `requirements.txt` only; raise the matching `pyproject.toml` lower bound in the same PR (after running the local gate). |
