"""
04 — Choosing the LLM provider and model (three levels, most specific wins).

  1. environment / .env:     DEFAULT_LLM_PROVIDER=groq  DEFAULT_LLM_MODEL=openai/gpt-oss-120b
  2. in code:                Settings(DEFAULT_LLM_MODEL="openai/gpt-oss-20b")
  3. per agent:              AgentSpec(llm=LLMConfig(provider=..., model=...))

This script builds two agents — one inheriting the default, one overriding it — and prints the
provider/model each one stored. The matching credential for any provider you pick must exist in your
vault (Groq: GROQ-API-KEY, Anthropic: ANTHROPIC-API-KEY, OpenAI: OPENAI-API-KEY, ...).

    python examples/04_llm_provider_selection.py
"""
import asyncio

from mhlabs_agents import AgentSpec, LLMConfig, Settings, create_runtime
from mhlabs_agents.shared.db.repositories.config_repository import ConfigRepository

# Level 2: override the default model in code (kwargs beat the environment).
settings = Settings(DEFAULT_LLM_MODEL="openai/gpt-oss-20b")

uses_default = AgentSpec(
    name="inherits_default",
    description="Uses whatever DEFAULT_LLM_PROVIDER / DEFAULT_LLM_MODEL say.",
    system_prompt="Answer in one short sentence.",
    update_existing=True,
)
# Level 3: this agent pins its own provider/model, whatever the default is.
pinned = AgentSpec(
    name="pinned_model",
    description="Always uses the larger gpt-oss model.",
    system_prompt="Answer in one short sentence.",
    llm=LLMConfig(provider="groq", model="openai/gpt-oss-120b", temperature=0.0),
    update_existing=True,
)


async def main() -> None:
    async with await create_runtime(settings, agents=[uses_default, pinned], include_examples=False) as rt:
        repo = ConfigRepository()
        for name in ("inherits_default", "pinned_model"):
            cfg = await repo.get(name)
            print(f"{name:18} -> provider={cfg.llm.provider} model={cfg.llm.model}")
        out = await rt.run_agent("pinned_model", "Name one benefit of unit tests.")
        print("answer:", out.result)


if __name__ == "__main__":
    asyncio.run(main())
