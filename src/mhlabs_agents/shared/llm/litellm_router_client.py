import httpx

from mhlabs_agents.shared.config.settings import Settings
from mhlabs_agents.shared.constants import ERR_LITELLM_ROUTER_UNREACHABLE


async def verify_litellm_proxy_reachable(settings: Settings, timeout_seconds: float = 5.0) -> None:
	"""
	Verify that the LiteLLM proxy is reachable and responding.

	Called by factory.py immediately after building LLMProviderFactory, ONLY if
	llm_routing=litellm_auto_router. Issues a lightweight health/model-list request against
	settings.LITELLM_PROXY_BASE_URL.

	Args:
		settings: Settings instance with LITELLM_PROXY_BASE_URL configured.
		timeout_seconds: Request timeout in seconds (default: 5.0).

	Raises:
		Exception: LiteLLMRouterUnreachableError if proxy is unreachable or non-responsive.
	"""
	if not settings.LITELLM_PROXY_BASE_URL:
		raise ValueError(
			ERR_LITELLM_ROUTER_UNREACHABLE.format(
				url="<not configured>",
				error="LITELLM_PROXY_BASE_URL not set",
			)
		)

	try:
		async with httpx.AsyncClient(timeout=timeout_seconds) as client:
			health_url = settings.LITELLM_PROXY_BASE_URL.rstrip("/") + "/health"
			response = await client.get(health_url)
			response.raise_for_status()
	except Exception as e:
		raise Exception(
			ERR_LITELLM_ROUTER_UNREACHABLE.format(
				url=settings.LITELLM_PROXY_BASE_URL,
				error=str(e),
			)
		) from e
