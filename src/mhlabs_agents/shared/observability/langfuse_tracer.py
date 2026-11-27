from mhlabs_agents.shared.observability.base_tracer import BaseTracer, TraceEvent


class LangfuseTracer(BaseTracer):
    """
    Langfuse observability backend. Emits TraceEvents as Langfuse Traces, Generations, and Spans.
    """

    def __init__(
        self,
        public_key: str,
        secret_key: str,
        host: str,
        trace_level: str = "full",
    ) -> None:
        """
        Initialize LangfuseTracer.

        Args:
            public_key: Langfuse public API key
            secret_key: Langfuse secret API key
            host: Langfuse host URL (e.g. https://cloud.langfuse.com)
            trace_level: Trace detail level ("full", "summary", etc.)
        """
        self.public_key = public_key
        self.secret_key = secret_key
        self.host = host
        self.trace_level = trace_level

        try:
            from langfuse import Langfuse

            self._langfuse = Langfuse(
                public_key=public_key,
                secret_key=secret_key,
                host=host,
            )
        except ImportError:
            raise ImportError(
                "langfuse package is required for LangfuseTracer. "
                "Install with: pip install langfuse"
            )

    async def emit_async(self, event: TraceEvent) -> None:
        """
        Emit a trace event to Langfuse.

        Creates:
        - One Trace per invocation (keyed by trace_id)
        - One Generation per LLMCallRecord
        - One Span per SkillCallRecord

        Built on the langfuse>=4 client, which replaced the v2 trace()/generation()/span()
        methods with an OpenTelemetry-backed start_observation()/start_as_current_observation()
        model — a root span is created explicitly (rather than via the ambient otel context,
        since this runs outside any `with` block) and children are created on that span object
        so they nest under it regardless of asyncio task scheduling.

        Must not block or violate the zero-latency contract (§20).
        Any Langfuse SDK blocking calls are acceptable here since this
        method runs inside CompositeTracer._emit_all()'s asyncio.gather(),
        which is off the synchronous emit() hot path.
        """
        try:
            # Create the main Langfuse trace (as a root span), keyed by trace_id
            trace_context = {"trace_id": self._langfuse.create_trace_id(seed=event.trace_id)}
            root_span = self._langfuse.start_observation(
                trace_context=trace_context,
                name=f"{event.agent_name}_invoke",
                as_type="span",
                input={"agent_name": event.agent_name},
                output={"status": event.status},
                metadata={
                    "trace_id": event.trace_id,
                    "thread_id": event.thread_id,
                    "agent_name": event.agent_name,
                    "event_type": event.event_type,
                    "status": event.status,
                    "total_tokens": event.total_tokens,
                    "duration_ms": event.duration_ms,
                    "graph_steps": event.graph_steps,
                },
            )

            # Emit one generation per LLM call
            for llm_call in event.llm_call_records:
                generation = root_span.start_observation(
                    name=f"llm_call_{llm_call.model}",
                    as_type="generation",
                    model=llm_call.model,
                    input={},
                    output={},
                    usage_details={
                        "input": llm_call.prompt_tokens,
                        "output": llm_call.completion_tokens,
                        "total": llm_call.total_tokens,
                    },
                    completion_start_time=event.started_at,
                    metadata={
                        "prompt_tokens": llm_call.prompt_tokens,
                        "completion_tokens": llm_call.completion_tokens,
                        "duration_ms": llm_call.duration_ms,
                        "finish_reason": llm_call.finish_reason,
                    },
                )
                generation.end()

            # Emit one span per skill call
            for skill_call in event.skill_call_records:
                skill_span = root_span.start_observation(
                    name=f"skill_{skill_call.skill_name}",
                    as_type="span",
                    input={"skill_name": skill_call.skill_name},
                    output={"status": skill_call.status},
                    metadata={
                        "skill_name": skill_call.skill_name,
                        "tool_name": skill_call.tool_name,
                        "input_tokens": skill_call.input_tokens,
                        "output_tokens": skill_call.output_tokens,
                        "duration_ms": skill_call.duration_ms,
                        "status": skill_call.status,
                        "error": skill_call.error,
                        "doc_version": skill_call.doc_version,
                    },
                )
                skill_span.end()

            root_span.end()

            # Flush this trace to ensure it's sent
            self._langfuse.flush()

        except Exception:
            # Exceptions are caught by CompositeTracer._emit_all()'s return_exceptions=True
            raise

    async def flush(self) -> None:
        """
        Flush any pending traces to Langfuse.
        Called during graceful shutdown (§20).
        """
        try:
            self._langfuse.flush()
        except Exception:
            # Log via structlog if needed, but don't raise
            pass
