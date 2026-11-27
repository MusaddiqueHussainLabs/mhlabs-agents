# Dependency Refresh Process

This document describes how to keep dependencies current while maintaining reproducibility. See `SPEC.md` §22 for the design rationale.

## Overview

This project uses exact-pin version constraints in `requirements.txt` (what actually gets installed and tested) paired with floor constraints in `pyproject.toml` (what library consumers can resolve against). We do **not** use floating versions — instead, we refresh all pins periodically through a deliberate, documented process.

## When to Refresh

- **Trigger:** On a fixed cadence (e.g., monthly), when a security advisory affects a pinned package, or as part of a release cycle before cutting a new version.
- **Responsible party:** A designated maintainer or a rotating team member.
- **Frequency:** Monthly is the recommended default; adjust based on your team's risk tolerance and release velocity.

## The Refresh Process

### 1. Create a Feature Branch

```bash
git checkout develop
git pull origin develop
git checkout -b feature/phaseN-dependency-refresh
```

Use the next available phase number in your `SPEC.md` implementation order.

### 2. Update All Pins

Every package in `requirements.txt` is always present — there is no templating and no conditional
set. Run a script or command to look up the latest stable version on PyPI for each package. Most
teams use one of these approaches:

**Option A: `pip-tools` + `pip-compile`**

```bash
pip install pip-tools
pip-compile --upgrade requirements.txt -o requirements.txt
```

(Adjust the tool name and flags to match your preference — `uv pip compile` is a faster alternative.)

**Option B: Manual inspection via `pip index`**

For a smaller number of packages, manually check PyPI and update each version:

```bash
pip index versions langchain  # Shows latest + recent versions
```

Then edit `requirements.txt` with the new exact pins.

**Option C: Integration with CI/automation**

Some teams automate this via a CI job that runs monthly, opens a PR with all updated pins, and gates approval on passing `python main.py --demo all`.

### 3. Update Floor Constraints in `pyproject.toml`

For **every package that received a breaking-change bump** (major version increment, e.g., `1.x` → `2.x`), also update the corresponding floor constraint in `pyproject.toml`.

Example:
- `requirements.txt`: `langchain==1.4.0` (was `1.3.15`)
- `pyproject.toml`: `langchain>=1.4` (was `>=1.3`)

Packages with minor/patch updates only (e.g., `1.3.15` → `1.3.16`) do **not** need a floor change in `pyproject.toml`.

### 4. Test the Changes

Since every provider's SDK is always installed (§4/§22 — no conditional dependency list), a real
resolver conflict here is a real blocker, not something a generation-time prune would have hidden.
Verify the full set resolves together before committing:

```bash
pip install -r requirements.txt   # must resolve with zero conflicts, installing every provider's SDK
python main.py --demo secrets
python main.py --demo all
```

If a conflict surfaces, loosen the offending pin only as far as needed to satisfy the dependency
that constrains it (e.g. a provider SDK's own floor/ceiling on a shared transitive dependency),
and note the constraint in the PR description.

### 5. Document Breaking Changes in the PR Description

If this refresh contains **any** breaking-change bumps (major version changes), explicitly list them in the PR description under a "Breaking Changes" section. Example:

```
## Breaking Changes

- `langchain` bumped from 0.3.x to 0.4.x — review langchain changelog for API incompatibilities
  (link: https://github.com/langchain-ai/langchain/releases/tag/v0.4.0)
```

Non-breaking bumps (minor/patch) do not require this callout.

### 6. Commit and Push

```bash
git add -A
git commit -m "US-NNN: Dependency refresh — all pins updated to latest stable as of YYYY-MM-DD"
git push origin feature/phaseN-dependency-refresh
```

Open a PR against `develop` with the template below.

## PR Template for Refresh

```markdown
## Story
US-NNN — Periodic Dependency Refresh

## What Changed
- `requirements.txt` — all packages pinned to latest stable versions as of YYYY-MM-DD
- `pyproject.toml` — floor constraints bumped for breaking-change packages (see list below)

## Test Plan
- [ ] `pip install -r requirements.txt` resolves with zero conflicts
- [ ] `python main.py --demo all` passes

## Breaking Changes
(List any major version bumps here; leave empty if none)

- Packages upgraded from X.y to A.b will need review — check changelog at [link].

## Checklist
- [ ] All exact pins updated in requirements.txt
- [ ] Floor constraints (>=) in pyproject.toml bumped only for breaking changes
- [ ] `python main.py --demo all` passes
- [ ] requirements.txt and pyproject.toml remain mutually consistent (exact pin / floor, §22)
```

## Version Selection Strategy

- **Use latest stable:** By default, pick the latest released version on PyPI for each package.
- **Respect pre-releases cautiously:** Avoid alpha/beta/RC versions unless there's a specific reason (e.g., fixing a critical bug).
- **Check compatibility:** Ensure the selected versions work together. Dependency solver tools like `pip-tools` or `uv` help here.
- **Review major bumps:** Before committing a major version bump (e.g., `1.x` → `2.x`), skim the package's changelog for breaking changes. If major changes are present, call them out in your PR.

## Frequency & Schedule

- **Recommended:** Monthly refresh (e.g., first Monday of each month).
- **Flexibility:** More frequent refreshes (e.g., weekly) are fine if automation supports them. Less frequent (quarterly) is acceptable if your team has lower update velocity.
- **Reactive:** Out-of-cycle refreshes for critical security fixes are always permitted and encouraged.

## Rollback

If a refresh introduces an incompatibility discovered during testing:

1. Revert the commit: `git revert <commit-hash>`
2. Or, if not yet merged, amend the branch to fix only the problematic package(s) and force-push: `git push -f`
3. Open a new issue to investigate the incompatibility separately.

## Automation Ideas

For teams with CI/CD infrastructure, consider automating parts of this process:

- **Monthly CI job:** Runs `pip-compile --upgrade` or `uv pip compile --upgrade`, opens a PR with the results.
- **PR gate:** `python main.py --demo all` must pass before the refresh PR can be merged.
- **Scheduled tag:** Once merged, automatically tag and release a new patch/minor version.

This keeps dependencies current without manual overhead while maintaining the exact-pin guarantee for reproducibility.
