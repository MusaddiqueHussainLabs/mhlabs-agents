import inspect
from typing import Any

from langchain_core.tools import BaseTool, tool
from pydantic import create_model
from RestrictedPython import compile_restricted

from mhlabs_agents.shared.constants import (
    ERR_SKILL_COMPILE,
    ERR_SKILL_SECURITY,
    LABEL_LOAD_SKILL_TOOL,
    LABEL_LOAD_SKILL_DESCRIPTION,
)
from mhlabs_agents.shared.models.skill_document import SkillDocument
from mhlabs_agents.shared.skills.base_skill import BaseSkill


class SkillCompileError(Exception):
    """Raised when skill code fails to compile."""


class SkillSecurityError(Exception):
    """Raised when skill code fails sandbox execution."""


class DynamicSkill(BaseSkill):
    """RestrictedPython-sandboxed skill wrapping a SkillDocument."""

    def __init__(self, doc: SkillDocument) -> None:
        self._doc = doc
        self._compiled_tool: BaseTool | None = None

    @property
    def name(self) -> str:
        return self._doc.name

    @property
    def agent_name(self) -> str:
        return self._doc.agent_name

    @property
    def tool_description(self) -> str:
        return self._doc.tool_description

    @property
    def enabled(self) -> bool:
        return self._doc.enabled

    def get_tool(self) -> BaseTool:
        """
        Caches the compiled tool on first call. If tool_code is None, builds a no-op
        tool directing the model to call load_skill. Otherwise compiles tool_code via
        RestrictedPython with a strict sandbox and wraps the resulting run() function.
        """
        if self._compiled_tool is not None:
            return self._compiled_tool

        if self._doc.tool_code is None:
            @tool
            def no_op_tool() -> str:
                """No tool code defined. Use load_skill to get instructions."""
                return f"Call {LABEL_LOAD_SKILL_TOOL}({self.name}) for full documentation."

            no_op_tool.description = LABEL_LOAD_SKILL_DESCRIPTION
            self._compiled_tool = no_op_tool
            return self._compiled_tool

        try:
            code_obj = compile_restricted(
                self._doc.tool_code,
                filename=f"<skill:{self.name}>",
                mode="exec",
            )
        except SyntaxError as e:
            raise SkillCompileError(
                ERR_SKILL_COMPILE.format(name=self.name, error=str(e))
            ) from e

        try:
            safe_globals: dict[str, Any] = {
                "__builtins__": {
                    "print": print,
                    "len": len,
                    "str": str,
                    "int": int,
                    "float": float,
                    "bool": bool,
                    "list": list,
                    "dict": dict,
                    "tuple": tuple,
                    "set": set,
                    "range": range,
                    "sum": sum,
                    "min": min,
                    "max": max,
                    "abs": abs,
                    "round": round,
                    "sorted": sorted,
                    "reversed": reversed,
                    "enumerate": enumerate,
                    "zip": zip,
                    "map": map,
                    "filter": filter,
                    "any": any,
                    "all": all,
                },
                "_getattr_": getattr,
                "_write_": lambda x: x,
                "_getiter_": iter,
                "_iter_unpack_sequence_": iter,
            }

            namespace: dict[str, Any] = {}
            exec(code_obj, safe_globals, namespace)

            run_func = namespace.get("run")
            if run_func is None:
                raise SkillCompileError(
                    ERR_SKILL_COMPILE.format(
                        name=self.name, error="no run() function defined"
                    )
                )

            sig = inspect.signature(run_func)
            fields = {}
            for param_name, param in sig.parameters.items():
                if param.default is inspect.Parameter.empty:
                    fields[param_name] = (str, ...)
                else:
                    fields[param_name] = (str, param.default)

            args_schema = create_model(f"{self.name}_schema", **fields)

            def skill_func(**kwargs: Any) -> Any:
                """Sandboxed skill tool execution."""
                try:
                    return run_func(**kwargs)
                except Exception as e:
                    raise SkillSecurityError(
                        ERR_SKILL_SECURITY.format(name=self.name, error=str(e))
                    ) from e

            skill_tool = tool(skill_func, args_schema=args_schema)
            skill_tool.description = self.tool_description
            self._compiled_tool = skill_tool
            return self._compiled_tool

        except SkillCompileError:
            raise
        except SkillSecurityError:
            raise
        except Exception as e:
            raise SkillCompileError(
                ERR_SKILL_COMPILE.format(name=self.name, error=str(e))
            ) from e
