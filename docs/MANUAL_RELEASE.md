# Manual release: TestPyPI first, then PyPI

Do your first release by hand so you understand every step; afterwards the GitHub Actions pipeline
([RELEASING.md](RELEASING.md)) does exactly the same thing automatically.

> **Rule of thumb:** PyPI never lets you replace or re-upload a version. TestPyPI is the safe place to make mistakes.
> Always finish and verify the TestPyPI upload before touching real PyPI.

Commands are shown for **Windows `cmd`** and **Linux/macOS**; PowerShell notes are in step 6.

---

## Part A — One-time preparation

### A1. Decide and check
| Item | Action |
|---|---|
| Name | `mhlabs-agents` (PyPI treats `mhlabs_agents` and `mhlabs-agents` as the same). Open https://pypi.org/project/mhlabs-agents/ — it must say *404 Not Found* (free). Do the same on https://test.pypi.org/project/mhlabs-agents/. |
| Version | `pyproject.toml` → `version = "0.0.1"`. |
| License | `LICENSE` — check the copyright holder line is what you want. |
| Links | Add `[project.urls]` to `pyproject.toml` once the GitHub repo exists (Homepage / Repository / Issues). The README has relative links (`examples/`, `CONTRIBUTING.md`, …) that **do not work on the PyPI page**; replace them with absolute `https://github.com/<OWNER>/mhlabs_agents/blob/main/...` URLs before building. |
| Changelog | `CHANGELOG.md` has the `0.0.1` entry. |

### A2. Create the accounts (they are separate sites)
1. https://test.pypi.org/account/register/ — register, **verify the e-mail**, enable **2FA** (required to create tokens).
2. https://pypi.org/account/register/ — same.

### A3. Create one API token per site
- TestPyPI: *Account settings → API tokens → Add API token* → Name `manual-release` → Scope **Entire account**
  (a project-scoped token cannot exist before the project does) → **copy the token now** (starts with `pypi-`; it is shown once).
- PyPI: the same on https://pypi.org/manage/account/token/.

Keep tokens in your password manager. **Never** put them in a file inside the repository, in `.env`, or in chat/e-mail.
After the first successful upload you will replace the account-wide tokens with project-scoped ones (step 11).

### A4. Tools (in a clean virtual environment)
```bat
python -m venv .venv-release
.venv-release\Scripts\activate          :: Linux/macOS: source .venv-release/bin/activate
python -m pip install --upgrade pip build twine
```

---

## Part B — Release 0.0.1

### Step 1 — Final local gate
From the repository root, with the local stack running (see README), in your normal development virtualenv:
```bash
python scripts/smoke_check.py
python main.py --demo all
python example_usage.py
```
(Windows: add `set PYTHONUTF8=1` first.) Everything must pass before you build.

### Step 2 — Build
```bat
rmdir /s /q dist build               :: Linux/macOS: rm -rf dist build
python -m build
```
Produces `dist\mhlabs_agents-0.0.1-py3-none-any.whl` and `dist\mhlabs_agents-0.0.1.tar.gz`.

### Step 3 — Check the files
```bat
twine check dist/*
python scripts/check_dist.py
```
Expected: `PASSED` twice, then `OK: ... no development files shipped`. If `twine check` complains about the README, fix it now.

### Step 4 — Test the wheel locally in a clean environment (recommended)
```bat
python -m venv %TEMP%\consumer-test
%TEMP%\consumer-test\Scripts\pip install dist\mhlabs_agents-0.0.1-py3-none-any.whl
%TEMP%\consumer-test\Scripts\python -c "import mhlabs_agents; print(mhlabs_agents.__version__)"
```
Linux/macOS: `python -m venv /tmp/consumer-test && /tmp/consumer-test/bin/pip install dist/*.whl && /tmp/consumer-test/bin/python -c "import mhlabs_agents; print(mhlabs_agents.__version__)"`.
Expected output: `0.0.1`. Then run one example against this install (same `.env` and local stack):
`%TEMP%\consumer-test\Scripts\python examples\02_custom_agent.py` — it must import `mhlabs_agents` from the venv, not from `src/`.

### Step 5 — Upload to **TestPyPI**
Provide the token through environment variables for this terminal session only.

**Windows `cmd`:**
```bat
set TWINE_USERNAME=__token__
set TWINE_PASSWORD=pypi-<your TestPyPI token>
twine upload --repository-url https://test.pypi.org/legacy/ dist/*
```
**PowerShell:** `$env:TWINE_USERNAME="__token__"; $env:TWINE_PASSWORD="pypi-<token>"` then the same `twine upload ...` line.
**Linux/macOS:** `export TWINE_USERNAME=__token__ TWINE_PASSWORD=pypi-<token>`.

Expected: two `Uploading ...` lines and `View at: https://test.pypi.org/project/mhlabs-agents/0.0.1/`.
Close the terminal (or `set TWINE_PASSWORD=`) afterwards so the token does not linger.

### Step 6 — Verify the TestPyPI release
1. Open the project page: check the description renders, the version is `0.0.1`, license and links look right.
2. Install it from TestPyPI in a **fresh** virtualenv. TestPyPI does not host most dependencies, so add real PyPI as an extra index:
   ```bat
   python -m venv %TEMP%\from-testpypi
   %TEMP%\from-testpypi\Scripts\pip install --index-url https://test.pypi.org/simple/ --extra-index-url https://pypi.org/simple/ mhlabs_agents==0.0.1
   %TEMP%\from-testpypi\Scripts\python -c "import mhlabs_agents; print(mhlabs_agents.__version__)"
   ```
3. Run an example (`examples\02_custom_agent.py`) with that interpreter.

If anything is wrong: fix it, **bump the version** (`0.0.2.dev1`, `0.0.2`, …; TestPyPI also refuses re-uploads), rebuild, upload again.
Only continue when TestPyPI is perfect.

### Step 7 — Upload to **PyPI** (irreversible)
Use the **same, already-tested files** in `dist/` — do not rebuild.
```bat
set TWINE_USERNAME=__token__
set TWINE_PASSWORD=pypi-<your PyPI token>
twine upload dist/*
```
Expected: `View at: https://pypi.org/project/mhlabs-agents/0.0.1/`.

### Step 8 — Verify the PyPI release
```bat
python -m venv %TEMP%\from-pypi
%TEMP%\from-pypi\Scripts\pip install mhlabs_agents==0.0.1
%TEMP%\from-pypi\Scripts\python -c "import mhlabs_agents; print(mhlabs_agents.__version__)"
```
(A new project can take a minute or two to appear in the index.) Check the project page once more.

### Step 9 — Lock down the tokens
On PyPI (and TestPyPI): create a new token with scope **Project: mhlabs-agents**, store it, then **delete the account-wide token** from step A3.
If you will use the automated pipeline you will not need tokens at all (Trusted Publishing) — see Part C.

### Step 10 — Record the release in git
```bash
git switch main && git pull
# make sure CHANGELOG.md has today's date on the 0.0.1 entry; commit that through a normal pull request
```
**Do not push a `v0.0.1` tag yet.** The release workflow starts on any `v*` tag and would try to publish a version that
already exists. The first *automated* release is the next version (`0.0.2`).

---

## Part C — Switch to automation (after Part B succeeded)

1. Follow *One-time setup* in [RELEASING.md](RELEASING.md): repository rules, the `testpypi` / `pypi` GitHub environments
   (with required reviewers on `pypi`), and the **trusted publisher** registrations on PyPI and TestPyPI.
   Since the project now exists, add the publisher under *Project → Settings → Publishing*.
2. Revoke the manual tokens (step 9) — they are no longer needed.
3. Release `0.0.2` through the pipeline: bump `version` + `CHANGELOG.md` in a pull request, merge, then
   `git tag -a v0.0.2 -m "v0.0.2" && git push origin v0.0.2` and approve the `pypi` environment when asked.
   Optional dry run first: Actions → *Release* → *Run workflow* (publishes to TestPyPI only).

---

## Troubleshooting
| Message | Cause / fix |
|---|---|
| `403 Invalid or non-existent authentication information` | Wrong token, wrong site (TestPyPI token on PyPI or vice versa), or `TWINE_USERNAME` is not exactly `__token__`. |
| `403 ... isn't allowed to upload to project` | Token is project-scoped to a different project, or the name belongs to someone else. |
| `400 File already exists` | That version is already on the site. Bump the version and rebuild. |
| `400 ... name is too similar to an existing project` | Choose a different distribution name (it must be changed in `pyproject.toml` and the folder `src/<name>`). |
| `twine check` fails on the long description | Fix the README Markdown, rebuild. |
| `No matching distribution` for a dependency when installing from TestPyPI | You forgot `--extra-index-url https://pypi.org/simple/`. |
| `ModuleNotFoundError: mhlabs_agents` when running an example | Wrong interpreter: run it with the venv's `python` you installed the package into. |
| `'TWINE_USERNAME' is not recognized` / `set` has no effect in PowerShell | PowerShell uses `$env:NAME="value"`; `cmd` uses `set NAME=value`. |
| Pushed a wrong release | Never delete; on PyPI use *Manage → Options → Yank*, then publish the next version. |
