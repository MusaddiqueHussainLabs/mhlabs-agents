"""
Verify the built distributions: run after `python -m build`.

    python scripts/check_dist.py [dist_dir]

- the sdist may contain ONLY the package source and its packaging metadata (an allowlist: anything else fails)
- the wheel must contain only the mhlabs_agents package and its dist-info
- the wheel must contain every module under src/mhlabs_agents (nothing silently left out)
"""
import sys
import tarfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
dist = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "dist"
SDIST_ALLOWED_TOP = {"README.md", "LICENSE", "CHANGELOG.md", "pyproject.toml", "MANIFEST.in", "PKG-INFO", "setup.cfg", "src"}
problems: list[str] = []

wheels, sdists = sorted(dist.glob("*.whl")), sorted(dist.glob("*.tar.gz"))
if len(wheels) != 1 or len(sdists) != 1:
    sys.exit(f"expected exactly one wheel and one sdist in {dist}, found {len(wheels)} / {len(sdists)}")

with tarfile.open(sdists[0]) as tf:
    sdist_names = ["/" + n for n in tf.getnames()]
with zipfile.ZipFile(wheels[0]) as zf:
    wheel_names = ["/" + n for n in zf.namelist()]

for n in sdist_names:
    parts = n.split("/")  # "/<name>-<version>/<top>/..."
    if len(parts) > 2 and parts[2] and parts[2] not in SDIST_ALLOWED_TOP:
        problems.append(f"sdist contains a file outside the allowlist: {n}")

for n in wheel_names:
    top = n.split("/")[1]
    if not (top == "mhlabs_agents" or top.endswith(".dist-info")):
        problems.append(f"wheel contains unexpected top-level entry: {n}")

src_modules = {"mhlabs_agents/" + str(p.relative_to(ROOT / "src" / "mhlabs_agents")).replace("\\", "/")
               for p in (ROOT / "src" / "mhlabs_agents").rglob("*.py")}
wheel_modules = {n[1:] for n in wheel_names if n.endswith(".py")}
missing = sorted(src_modules - wheel_modules)
if missing:
    problems.append(f"wheel is missing {len(missing)} module(s), e.g. {missing[:3]}")
if "/mhlabs_agents/py.typed" not in wheel_names:
    problems.append("wheel is missing py.typed")

if problems:
    print("\n".join(problems))
    sys.exit(1)
print(f"OK: {wheels[0].name} ({len(wheel_names)} files), {sdists[0].name} ({len(sdist_names)} files) — no development files shipped")
