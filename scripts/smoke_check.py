"""
Offline smoke check: needs no MongoDB, vault or LLM key, so CI can run it on every PR.

    python scripts/smoke_check.py

Checks: the lazy public API, AgentSpec/WorkflowSpec validation, default-provider secret requirements,
the sequential workflow wiring, and that pyproject.toml dependency ranges agree with requirements.txt pins.
"""
import re
import sys
import tomllib
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
failures: list[str] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    print(f"{'✓' if ok else '✗'} {name}{(' — ' + detail) if detail and not ok else ''}")
    if not ok:
        failures.append(name)


# 1) `import mhlabs_agents` must stay light — run before anything heavy is imported.
import mhlabs_agents  # noqa: E402

check("import mhlabs_agents is lightweight", "langchain" not in sys.modules and "beanie" not in sys.modules)
check("__version__ is set", bool(mhlabs_agents.__version__))

# 2) every public name resolves
for name in mhlabs_agents.__all__:
    try:
        getattr(mhlabs_agents, name)
        check(f"public export {name}", True)
    except Exception as e:  # noqa: BLE001
        check(f"public export {name}", False, repr(e))

from pydantic import BaseModel  # noqa: E402

from mhlabs_agents import AgentSpec, RegistrationError, Settings, WorkflowSpec  # noqa: E402
from mhlabs_agents.registration import validate_specs  # noqa: E402

# 3) spec validation
good_a = AgentSpec(name="a_one", description="d", system_prompt="p")
good_b = AgentSpec(name="b_two", description="d", system_prompt="p")
try:
    validate_specs([good_a, good_b], [WorkflowSpec(name="flow", description="d", agents=["a_one", "b_two"])], include_examples=False)
    check("valid specs accepted", True)
except RegistrationError as e:
    check("valid specs accepted", False, str(e))


def expect_error(label: str, needle: str, agents, workflows, include_examples=True) -> None:
    try:
        validate_specs(agents, workflows, include_examples)
        check(label, False, "no RegistrationError raised")
    except RegistrationError as e:
        check(label, needle in str(e), f"message was: {e}")


expect_error("duplicate agent names rejected", "duplicate agent name", [good_a, good_a], [])
expect_error("reserved built-in name rejected", "reserved", [AgentSpec(name="supervisor", description="d", system_prompt="p")], [])
expect_error("example name rejected when examples included", "reserved", [AgentSpec(name="example_writer", description="d", system_prompt="p")], [])
expect_error("bad name rejected", "must match", [AgentSpec(name="Bad Name", description="d", system_prompt="p")], [])
expect_error("unknown workflow agent rejected", "unknown agent", [good_a], [WorkflowSpec(name="flow", description="d", agents=["nope"])], False)
expect_error("empty workflow rejected", "agents is empty", [good_a], [WorkflowSpec(name="flow", description="d", agents=[])], False)
expect_error("non-model result_model rejected", "result_model", [AgentSpec(name="r", description="d", system_prompt="p", result_model=dict)], [])  # type: ignore[arg-type]

# 4) defaults and secret requirements follow the default provider
s = Settings()
check("default provider is groq", s.DEFAULT_LLM_PROVIDER == "groq")
check("groq key required by default", "GROQ-API-KEY" in s.secret_requirements()[0])
check("provider can be changed in code", "ANTHROPIC-API-KEY" in Settings(DEFAULT_LLM_PROVIDER="anthropic").secret_requirements()[0])

# 5) model strings per provider
from mhlabs_agents.shared.models.agent_config_document import LLMConfig  # noqa: E402

for provider, prefix in (("groq", "groq:"), ("anthropic", "anthropic:"), ("openai", "openai:"), ("ollama_self_hosted", "ollama:")):
    check(f"model string for {provider}", LLMConfig(provider=provider, model="m").as_model_string().startswith(prefix))

# 6) sequential workflow wiring compiles offline
from mhlabs_agents.shared.models.workflow_document import WorkflowNodeConfig  # noqa: E402
from mhlabs_agents.shared.workflows.sequential_workflow import SequentialWorkflow  # noqa: E402

definition = SimpleNamespace(
    workflow_name="flow",
    description="d",
    nodes=[
        WorkflowNodeConfig(node_name="a_one_node", agent_name="a_one"),
        WorkflowNodeConfig(node_name="b_two_node", agent_name="b_two"),
        WorkflowNodeConfig(node_name="aggregator_node", agent_name=""),
    ],
)
wf = SequentialWorkflow(definition=definition, agents={"a_one": object(), "b_two": object()}, tracer=None, checkpointer=None, prompt_store=None, audit_repository=None)
try:
    compiled = wf._build_graph().compile()
    check("sequential workflow graph compiles", {"a_one_node", "b_two_node", "aggregator_node"} <= set(compiled.get_graph().nodes))
except Exception as e:  # noqa: BLE001
    check("sequential workflow graph compiles", False, repr(e))

# 7) pyproject ranges agree with requirements.txt pins
pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
ranges: dict[str, str] = {}
for dep in pyproject["project"]["dependencies"]:
    m = re.match(r"^([A-Za-z0-9_.\-\[\]]+)\s*(.*)$", dep)
    ranges[m.group(1).lower()] = m.group(2)
pins = {}
for line in (ROOT / "requirements.txt").read_text(encoding="utf-8").splitlines():
    m = re.match(r"^([A-Za-z0-9_.\-\[\]]+)==([^\s#]+)", line.strip())
    if m:
        pins[m.group(1).lower()] = m.group(2)
check("no exact '==' pins in pyproject", not any("==" in r for r in ranges.values()))
check("every pin has a pyproject range and vice versa", set(pins) == set(ranges), f"only in requirements: {sorted(set(pins)-set(ranges))}; only in pyproject: {sorted(set(ranges)-set(pins))}")
bad = [n for n, v in pins.items() if n in ranges and not ranges[n].startswith(f">={v},<")]
check("each pyproject lower bound equals its requirements pin", not bad, f"mismatch: {bad}")
check("version is set in pyproject", bool(pyproject["project"]["version"]))

print()
if failures:
    print(f"{len(failures)} check(s) FAILED: {failures}")
    sys.exit(1)
print("all smoke checks passed")
