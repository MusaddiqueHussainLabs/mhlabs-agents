from abc import ABC, abstractmethod

from langchain_core.tools import BaseTool


class BaseSkill(ABC):
    @property
    @abstractmethod
    def name(self) -> str:
        """Return the skill's name."""

    @property
    @abstractmethod
    def agent_name(self) -> str:
        """Return the agent this skill belongs to."""

    @property
    @abstractmethod
    def tool_description(self) -> str:
        """Return the skill's tool description."""

    @property
    def enabled(self) -> bool:
        """Return whether this skill is enabled. Defaults to True."""
        return True

    @abstractmethod
    def get_tool(self) -> BaseTool:
        """Return the LangChain BaseTool for this skill."""

    def get_content(self, raw_md: str) -> str:
        """Identity by default — post-processes a loaded SKILL.md before returning it to the
        model. Static skills rarely override this; DynamicSkill may, based on
        SkillDocument.output_format."""
        return raw_md
