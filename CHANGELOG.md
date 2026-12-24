# Changelog

All notable changes to this project are documented here. Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/);
versioning: [SemVer](https://semver.org/).

## [Unreleased]

## [0.0.1] - first public release
### Added
- Multi-agent framework on LangChain / LangGraph with MongoDB (Beanie) persistence, MCP tools, DB-driven skills,
  a supervisor with adaptive or forced workflow routing, and LangGraph checkpointing.
- LLM providers: Groq (default, `openai/gpt-oss-120b`), Anthropic, OpenAI, Azure OpenAI, AWS Bedrock,
  GCP Vertex AI, Ollama, LiteLLM router.
- Secrets providers: Azure Key Vault (default), AWS Secrets Manager, GCP Secret Manager, HashiCorp Vault;
  a local Azure emulator mode (floci-az) for development.
- Object storage (Azure Blob, S3, GCS, MinIO) and observability (Langfuse, OpenTelemetry, Azure Monitor, CloudWatch, ...).
- Public API: `create_runtime`, `AgentSpec`, `WorkflowSpec`, `Settings`, `LLMConfig` — register your own agents and
  sequential workflows without subclassing; `SystemRuntime.run_agent / run_workflow / ask`.
- `examples/` covering each capability.
