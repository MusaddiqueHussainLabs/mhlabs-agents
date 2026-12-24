from typing import Any

import httpx
import structlog
from langchain.chat_models import init_chat_model
from langchain_core.language_models import BaseChatModel

from mhlabs_agents.shared.config.settings import Settings
from mhlabs_agents.shared.models.agent_config_document import AgentConfigDocument, LLMConfig
from mhlabs_agents.shared.constants import (
    LLM_PROVIDER_ANTHROPIC,
    LLM_PROVIDER_OPENAI,
    LLM_PROVIDER_AZURE_OPENAI,
    LLM_PROVIDER_AWS_BEDROCK,
    LLM_PROVIDER_GCP_VERTEX_AI,
    LLM_PROVIDER_OLLAMA,
    LLM_PROVIDER_LITELLM_ROUTER,
    ERR_LLM_PROVIDER_UNKNOWN,
    ERR_LLM_CREDENTIAL_MISSING,
    ERR_OLLAMA_UNREACHABLE,
    ERR_OLLAMA_MODEL_NOT_FOUND,
    LOG_OLLAMA_VERIFIED,
    LLM_ROUTING_DIRECT,
    OLLAMA_TAGS_PATH,
    SECRET_ANTHROPIC_API_KEY,
    SECRET_GROQ_API_KEY,
    LLM_PROVIDER_GROQ,
    SECRET_OPENAI_API_KEY,
    SECRET_AZURE_OPENAI_API_KEY,
    SECRET_AZURE_OPENAI_ENDPOINT,
    SECRET_LITELLM_PROXY_API_KEY,
    SECRET_LITELLM_PROXY_BASE_URL,
    VALID_LLM_PROVIDERS,
)


logger = structlog.get_logger(__name__)


class LLMProviderError(Exception):
    """Raised when an unknown or unsupported LLM provider is requested."""
    pass


class LLMProviderFactory:
    """
    Factory for building LangChain chat model clients from LLMConfig.

    Dispatches on config.provider to construct the appropriate client based on
    the provider specified in the LLMConfig. All six providers (anthropic, openai,
    azure_openai, aws_bedrock, gcp_vertex_ai, ollama_self_hosted, litellm_router)
    are always present as real code (v0.6.0).
    """

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def build(self, config: LLMConfig) -> BaseChatModel:
        """
        Build a BaseChatModel instance from an LLMConfig.

        A thin wrapper around LangChain's own init_chat_model("<provider>:<model>",
        **provider_kwargs) — the one LangChain entry point that accepts both the
        same "provider:model" string create_agent(model=...) itself accepts AND
        arbitrary provider-specific constructor kwargs (e.g. azure_deployment=) that a
        bare model string can't express. Dispatches on config.provider using
        LLM_PROVIDER_* constants via if/elif/else chain (never match/case,
        v0.5.1) purely to select each provider's extra kwargs — every branch below
        still funnels into the same init_chat_model() call.

        NOTE: config.as_model_string(), not config.provider, supplies the
        "provider:model" prefix string passed to init_chat_model() — for aws_bedrock/
        gcp_vertex_ai that string uses init_chat_model's own prefixes
        ("bedrock_converse"/"google_vertexai"), verified against the installed
        langchain==1.3.15 at implementation time (US-052), which differ from this
        repo's internal LLM_PROVIDER_* constant spelling used for dispatch below.

        Also verified at implementation time against the installed langchain-ollama/
        langchain-google-vertexai versions: ChatOllama has no max_tokens/timeout/
        max_retries fields (it silently ignores unknown kwargs via
        model_config={"extra": "ignore"}), so those three shared kwargs are
        deliberately omitted for ollama_self_hosted, matching the prior direct-
        constructor implementation. ChatVertexAI has no max_tokens field either — it
        uses max_output_tokens, which this branch passes explicitly instead of the
        shared max_tokens kwarg.

        Args:
            config: LLMConfig with provider, model, temperature, max_tokens, etc.

        Returns:
            BaseChatModel instance configured for the specified provider.

        Raises:
            LLMProviderError: If provider is unknown.
        """
        self._check_credentials(config)
        model_string = config.as_model_string()

        if config.provider == LLM_PROVIDER_GROQ:
            groq_kwargs: dict[str, Any] = {"api_key": self._settings.GROQ_API_KEY}
            if self._settings.GROQ_BASE_URL:
                groq_kwargs["base_url"] = self._settings.GROQ_BASE_URL
            return init_chat_model(
                model_string,
                temperature=config.temperature,
                max_tokens=config.max_tokens,
                timeout=config.timeout_seconds,
                max_retries=config.max_retries,
                **groq_kwargs,
            )
        elif config.provider == LLM_PROVIDER_ANTHROPIC:
            return init_chat_model(
                model_string,
                temperature=config.temperature,
                max_tokens=config.max_tokens,
                timeout=config.timeout_seconds,
                max_retries=config.max_retries,
            )
        elif config.provider == LLM_PROVIDER_OPENAI:
            return init_chat_model(
                model_string,
                temperature=config.temperature,
                max_tokens=config.max_tokens,
                timeout=config.timeout_seconds,
                max_retries=config.max_retries,
            )
        elif config.provider == LLM_PROVIDER_AZURE_OPENAI:
            return init_chat_model(
                model_string,
                azure_deployment=config.azure_deployment,
                azure_endpoint=config.azure_endpoint,
                api_version=config.azure_api_version,
                temperature=config.temperature,
                max_tokens=config.max_tokens,
                timeout=config.timeout_seconds,
                max_retries=config.max_retries,
            )
        elif config.provider == LLM_PROVIDER_AWS_BEDROCK:
            return init_chat_model(
                model_string,
                region_name=self._settings.AWS_REGION,
                temperature=config.temperature,
                max_tokens=config.max_tokens,
                timeout=config.timeout_seconds,
                max_retries=config.max_retries,
            )
        elif config.provider == LLM_PROVIDER_GCP_VERTEX_AI:
            return init_chat_model(
                model_string,
                project=self._settings.GCP_PROJECT_ID,
                location=self._settings.GCP_VERTEX_LOCATION,
                temperature=config.temperature,
                max_output_tokens=config.max_tokens,
            )
        elif config.provider == LLM_PROVIDER_OLLAMA:
            return init_chat_model(
                model_string,
                base_url=self._settings.OLLAMA_BASE_URL,
                temperature=config.temperature,
                num_predict=config.max_tokens,
                num_ctx=self._settings.OLLAMA_NUM_CTX,
            )
        elif config.provider == LLM_PROVIDER_LITELLM_ROUTER:
            return self._build_litellm_router(config)
        else:
            valid_providers = sorted(VALID_LLM_PROVIDERS)
            raise LLMProviderError(
                ERR_LLM_PROVIDER_UNKNOWN.format(
                    provider=config.provider,
                    valid=valid_providers,
                )
            )

    def _check_credentials(self, config: LLMConfig) -> None:
        """Fail with a message naming the missing secret instead of an opaque SDK error."""
        s = self._settings
        needs: list[tuple[str, str]] = []
        if config.provider == LLM_PROVIDER_GROQ and not s.GROQ_API_KEY:
            needs.append((SECRET_GROQ_API_KEY, ""))
        elif config.provider == LLM_PROVIDER_ANTHROPIC and not s.ANTHROPIC_API_KEY:
            needs.append((SECRET_ANTHROPIC_API_KEY, ""))
        elif config.provider == LLM_PROVIDER_OPENAI and not s.OPENAI_API_KEY:
            needs.append((SECRET_OPENAI_API_KEY, ""))
        elif config.provider == LLM_PROVIDER_AZURE_OPENAI:
            if not s.AZURE_OPENAI_API_KEY:
                needs.append((SECRET_AZURE_OPENAI_API_KEY, ""))
            if not (config.azure_endpoint or s.AZURE_OPENAI_ENDPOINT):
                needs.append((SECRET_AZURE_OPENAI_ENDPOINT, ""))
        elif config.provider == LLM_PROVIDER_LITELLM_ROUTER:
            if not s.LITELLM_PROXY_BASE_URL:
                needs.append((SECRET_LITELLM_PROXY_BASE_URL, ""))
            if not s.LITELLM_PROXY_API_KEY:
                needs.append((SECRET_LITELLM_PROXY_API_KEY, ""))
        if needs:
            raise LLMProviderError(
                ERR_LLM_CREDENTIAL_MISSING.format(provider=config.provider, secret=", ".join(n for n, _ in needs))
            )

    async def verify_default_provider(self) -> None:
        """Startup check: default Ollama endpoint reachable and model pulled."""
        from mhlabs_agents.shared.config.startup import StartupError

        s = self._settings
        if s.LLM_ROUTING != LLM_ROUTING_DIRECT or s.DEFAULT_LLM_PROVIDER != LLM_PROVIDER_OLLAMA:
            return
        url = s.OLLAMA_BASE_URL.rstrip("/")
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                response = await client.get(url + OLLAMA_TAGS_PATH)
                response.raise_for_status()
                available = [m.get("name", "") for m in response.json().get("models", [])]
        except Exception as e:
            raise StartupError(ERR_OLLAMA_UNREACHABLE.format(url=url, error=e or type(e).__name__, model=s.DEFAULT_LLM_MODEL)) from e
        wanted = s.DEFAULT_LLM_MODEL
        if wanted not in available and (":" in wanted or f"{wanted}:latest" not in available):
            raise StartupError(
                ERR_OLLAMA_MODEL_NOT_FOUND.format(url=url, model=wanted, available=", ".join(available) or "none")
            )
        logger.info(LOG_OLLAMA_VERIFIED, url=url, model=wanted)

    def _build_litellm_router(self, config: LLMConfig) -> BaseChatModel:
        """
        Build a ChatOpenAI client pointed at the LiteLLM proxy.

        Args:
            config: LLMConfig with litellm_router provider.

        Returns:
            BaseChatModel instance (ChatOpenAI) configured for the LiteLLM proxy.
        """
        from langchain_openai import ChatOpenAI
        return ChatOpenAI(
            model="smart-router",
            base_url=self._settings.LITELLM_PROXY_BASE_URL,
            api_key=self._settings.LITELLM_PROXY_API_KEY,
            temperature=config.temperature,
            max_tokens=config.max_tokens,
            timeout=config.timeout_seconds,
            max_retries=config.max_retries,
        )

    def build_for_agent(self, config: AgentConfigDocument) -> BaseChatModel:
        """
        Build a BaseChatModel from an AgentConfigDocument.

        Convenience wrapper that extracts the LLMConfig and calls build().

        Args:
            config: AgentConfigDocument with llm subfield.

        Returns:
            BaseChatModel instance.
        """
        return self.build(config.llm)
