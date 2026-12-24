"""
05 — Streaming: consume an agent's output as it is produced.

Shows: agent.astream() yields chunks with an event_type; the last one is always "done".

    python examples/05_streaming.py
"""
import asyncio

from mhlabs_agents import AgentInput, AgentSpec, Settings, create_runtime

storyteller = AgentSpec(
    name="storyteller",
    description="Tells very short stories.",
    system_prompt="Tell a two-sentence story about the topic you are given.",
    update_existing=True,
)


async def main() -> None:
    async with await create_runtime(Settings(), agents=[storyteller], include_examples=False) as rt:
        agent = rt.agents["storyteller"]
        request = AgentInput(messages=[{"role": "user", "content": "a lighthouse keeper"}])
        seen: list[str] = []
        async for chunk in agent.astream(request):
            seen.append(chunk.event_type)
            print(f"  event: {chunk.event_type}")
        print("terminal event:", seen[-1])


if __name__ == "__main__":
    asyncio.run(main())
