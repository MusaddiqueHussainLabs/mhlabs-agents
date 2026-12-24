# Contributing to mhlabs_agents

Thanks for helping! This guide covers the branching model, how changes are made, and what CI expects.
Maintainers: see also [docs/RELEASING.md](docs/RELEASING.md).

## Development setup

```bash
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt                    # exact tested pins + this package in editable mode
cp .env.example .env
docker compose up -d                                   # MongoDB + floci-az (local Azure Key Vault/Blob)
GROQ_API_KEY=<your key> python scripts/seed_local_secrets.py     # Windows cmd: set GROQ_API_KEY=... first
python main.py --demo all && python example_usage.py   # the local verification gate
```

## Branching model (trunk-based, short-lived branches)

- **`main` is always releasable and protected** (see `.github/rulesets/main-protection.json`): no direct pushes,
  no force-push, no deletion; changes arrive only through a pull request with one approving review, resolved
  conversations, a green `ci-ok` check and an up-to-date branch. Merge with **squash** (linear history).
- Branch from `main`, name the branch by intent, keep it short-lived (days, not weeks):
  `feat/<topic>`, `fix/<topic>`, `docs/<topic>`, `chore/<topic>`, `refactor/<topic>`.
- One logical change per pull request; delete the branch after merge.
- There are no long-lived `develop` or release branches. Releases are **tags on `main`** (`vX.Y.Z`);
  hotfixes branch from the tag. Details in `docs/RELEASING.md`.

## Making a change

1. **Behaviour change?** Update the README / docs in the same pull request and add a `CHANGELOG.md` entry. Open an issue first for larger changes so the design can be discussed.
2. Keep changes additive for the public API (`mhlabs_agents.__all__`) — it follows SemVer (see below).
3. Update `CHANGELOG.md` under **[Unreleased]**.
4. Dependencies: change `requirements.txt` (exact pin) **and** the `pyproject.toml` range in the same PR;
   `python scripts/smoke_check.py` fails if they disagree. Raise a lower bound only after running the full gate.
5. There is no `tests/` directory by design: verification is `python main.py --demo all`, `python example_usage.py`
   and the scripts in `examples/`. Run them when runtime code changes.

## Commit and PR style

[Conventional Commits](https://www.conventionalcommits.org/) in the squash-merge title: `feat: …`, `fix: …`,
`docs: …`, `chore: …`, `refactor: …`; add `!` or a `BREAKING CHANGE:` footer for breaking changes.

## Versioning (SemVer)

`MAJOR.MINOR.PATCH`. While the version is `0.x`, a MINOR bump may contain breaking changes (call them out in the
changelog); `PATCH` is fixes only. From `1.0.0`, breaking changes to the public API require a MAJOR bump.

## What CI checks

`lint` (ruff, bug-catching rules), `build` (sdist + wheel build, `twine check`, nothing but the package is shipped,
wheel imports in a clean venv), `smoke` (offline API/validation/dependency-agreement checks on Python 3.11 and
3.12) — gated by the single required check **`ci-ok`**.
