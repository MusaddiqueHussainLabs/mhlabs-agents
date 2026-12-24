import structlog

from mhlabs_agents.shared.config.settings import Settings
from mhlabs_agents.shared.constants import LOG_LANGFUSE_DISABLED
from mhlabs_agents.shared.observability.base_tracer import BaseTracer
from mhlabs_agents.shared.observability.tracer_composite import CompositeTracer

logger = structlog.get_logger(__name__)


def build_composite_tracer(settings: Settings) -> CompositeTracer:
    """
    Assembles the list of BaseTracer instances per LLM_OBSERVABILITY and PLATFORM_OBSERVABILITY
    settings. Multiple tracers can be active simultaneously; CompositeTracer fans out
    to all of them asynchronously via fire-and-forget tasks (never blocking the invocation).

    Returns CompositeTracer(tracers=[...]) — which may legitimately be
    CompositeTracer(tracers=[]) if both axes set to 'none'; that configuration
    must work (zero-latency contract — no observability overhead).
    """
    tracers: list[BaseTracer] = []

    # LLM observability — Langfuse (if LLM_OBSERVABILITY != "none")
    if settings.LLM_OBSERVABILITY == "langfuse":
        reason = ""
        if not settings.LANGFUSE_ENABLED:
            reason = "LANGFUSE_ENABLED=false"
        elif not (settings.LANGFUSE_PUBLIC_KEY and settings.LANGFUSE_SECRET_KEY):
            reason = "LANGFUSE-PUBLIC-KEY / LANGFUSE-SECRET-KEY not resolved"
        if reason:
            logger.warning(LOG_LANGFUSE_DISABLED, reason=reason)
        else:
            try:
                from mhlabs_agents.shared.observability.langfuse_tracer import LangfuseTracer

                tracers.append(
                    LangfuseTracer(
                        public_key=settings.LANGFUSE_PUBLIC_KEY,
                        secret_key=settings.LANGFUSE_SECRET_KEY,
                        host=settings.LANGFUSE_HOST,
                        trace_level=settings.LANGFUSE_TRACE_LEVEL,
                    )
                )
            except Exception as e:
                logger.warning(LOG_LANGFUSE_DISABLED, reason=f"tracer init failed: {e}")

    # Platform observability — dispatch on PLATFORM_OBSERVABILITY setting
    if settings.PLATFORM_OBSERVABILITY == "appinsights":
        from mhlabs_agents.shared.observability.appinsights_tracer import AppInsightsTracer

        appinsights_tracer = AppInsightsTracer(
            connection_string=settings.APPINSIGHTS_CONNECTION_STRING,
        )
        tracers.append(appinsights_tracer)
    elif settings.PLATFORM_OBSERVABILITY == "aws_cloudwatch":
        from mhlabs_agents.shared.observability.aws_cloudwatch_tracer import AwsCloudwatchTracer

        cloudwatch_tracer = AwsCloudwatchTracer(
            log_group=settings.AWS_CLOUDWATCH_LOG_GROUP,
            region=settings.AWS_REGION,
        )
        tracers.append(cloudwatch_tracer)
    elif settings.PLATFORM_OBSERVABILITY == "gcp_cloud_monitoring":
        from mhlabs_agents.shared.observability.gcp_cloud_monitoring_tracer import GcpCloudMonitoringTracer

        gcp_tracer = GcpCloudMonitoringTracer(
            project_id=settings.GCP_PROJECT_ID,
        )
        tracers.append(gcp_tracer)
    elif settings.PLATFORM_OBSERVABILITY == "otel_prometheus":
        from mhlabs_agents.shared.observability.otel_prometheus_tracer import OtelPrometheusTracer

        otel_tracer = OtelPrometheusTracer(
            otlp_endpoint=settings.OTEL_EXPORTER_OTLP_ENDPOINT,
        )
        tracers.append(otel_tracer)
    # elif PLATFORM_OBSERVABILITY == "none": no tracer added

    return CompositeTracer(tracers=tracers)
