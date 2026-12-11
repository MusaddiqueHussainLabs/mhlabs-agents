# mhlabs-agents

**mhlabs-agents** is a domain-agnostic Python framework for building modular, extensible, production-oriented multi-agent systems.

Built on **LangChain, LangGraph, MongoDB (Beanie ODM), and the Model Context Protocol (MCP)**, it provides reusable components for agents, workflows, tools, skills, persistence, LLM integration, secrets management, object storage, and observability.

The framework supports multiple providers and backends through runtime configuration, allowing applications to select the infrastructure and services they need without coupling their business logic to a particular cloud provider.

It is designed to be installed and consumed as a Python package by applications and services, while also providing runnable examples and integration demonstrations.

## What's included

### Agent and workflow orchestration

- **Agent framework:** Agents built using `langchain.agents.create_agent()`, with a standardized middleware stack supporting skills, PII redaction, human-in-the-loop interactions, model and tool retries, and task tracking.
- **Standardized I/O:** Canonical `AgentInput`, `AgentOutput`, and `AgentStreamChunk` models, with support for structured input and output.
- **Workflow orchestration:** LangGraph `StateGraph` workflows that compose agents and other processing nodes into reusable execution pipelines.
- **Supervisor routing:** A `SupervisorAgent` that exposes registered workflows as tools, supporting both forced and adaptive routing.
- **Extensibility:** New agents, tools, and workflows can be registered without requiring changes to the core orchestration framework.

### LLM integrations

Six supported provider integrations:

- Anthropic
- OpenAI
- Azure OpenAI
- AWS Bedrock
- Google Cloud Vertex AI
- Ollama

Provider selection is configurable at runtime. An optional LiteLLM Proxy integration supports model routing and automatic complexity-based selection.

### Secrets management

Four supported secrets backends:

- Azure Key Vault
- AWS Secrets Manager
- Google Cloud Secret Manager
- HashiCorp Vault

A secrets provider is mandatory, including in local development. Application secrets are resolved at startup through the configured provider rather than stored as plaintext values in `.env`.

### Storage and persistence

Supported object storage integrations:

- Azure Blob Storage
- AWS S3
- Google Cloud Storage
- MinIO

Supported checkpointer backends:

- MongoDB
- Redis
- In-memory

MongoDB with Beanie ODM provides persistent storage for agent configurations, skills, workflows, audit records, and related framework data. `SeederService` initializes the required framework records during startup.

### Tools, skills, and MCP

- MCP client integration for connecting agents to external tools and services.
- Shared tool registry for reusable tool registration and discovery.
- Database-driven, versioned dynamic skills.
- RestrictedPython-based sandboxing for supported dynamic skill execution.
- Runtime configuration to enable or disable optional capabilities.

### Observability

The framework supports configurable LLM and platform observability integrations.

**LLM tracing:**
- Langfuse

**Platform observability:**
- Azure Application Insights
- AWS CloudWatch
- Google Cloud Monitoring
- OpenTelemetry and Prometheus-compatible integrations

Provider selection is handled through configuration and dedicated factory components.

## Architecture and project structure

The repository follows a Python `src` layout. The installable package is separated from the root-level examples and demonstration runner.

```text
mhlabs-agents/
|-- src/
|   `-- mhlabs_agents/
|       |-- __init__.py
|       |-- factory.py
|       |-- py.typed
|       |-- agents/
|       |-- shared/
|       `-- workflows/
|-- main.py
|-- example_usage.py
|-- pyproject.toml
|-- requirements.txt
|-- requirements-dev.txt
|-- .env.example
|-- .gitignore
|-- LICENSE
`-- README.md
```

| Component | Responsibility |
|---|---|
| `src/mhlabs_agents/` | Installable framework package |
| `agents/` | Agent implementations and orchestration components |
| `shared/` | Configuration, database, secrets, storage, LLM, MCP, skills, tools, prompts, and observability |
| `workflows/` | Workflow implementations and reusable workflow components |
| `factory.py` | Central asynchronous system initialization and dependency wiring |
| `main.py` | Integration demonstration runner |
| `example_usage.py` | Developer-facing usage walkthrough |
| `pyproject.toml` | Package metadata, build configuration, and runtime dependencies |
| `requirements.txt` | Fully pinned runtime environment |
| `requirements-dev.txt` | Runtime dependencies and development tooling |
| `.env.example` | Configuration template |

## Getting started

### Prerequisites

- Python 3.11 or later, within the supported Python version range declared in `pyproject.toml`.
- A reachable MongoDB instance. MongoDB is a core framework dependency; compatible MongoDB API services may also be used where supported.
- Access to a configured secrets provider.
- Credentials and connectivity for whichever LLM, storage, checkpointer, and observability providers you intend to use.

Depending on your secrets provider, authentication may require one of the following:

- Azure CLI: `az login`
- AWS CLI: `aws configure`
- Google Cloud CLI: `gcloud auth application-default login`
- HashiCorp Vault CLI: `vault login`

### Clone the repository

```bash
git clone https://github.com/MusaddiqueHussainLabs/mhlabs-agents.git
cd mhlabs-agents
```

### Install the package

Install the framework and its declared runtime dependencies:

```bash
python -m pip install .
```

For local development, install the package in editable mode:

```bash
python -m pip install -e .
```

To install the complete pinned development environment, including the development and packaging tools:

```bash
python -m pip install -r requirements-dev.txt
```

### Configure the environment

Copy the example environment file:

```bash
cp .env.example .env
```

On Windows PowerShell:

```powershell
Copy-Item .env.example .env
```

Configure the provider settings required by your application, including:

- `SECRETS_PROVIDER`
- `OBJECT_STORAGE_PROVIDER`
- `CHECKPOINTER`
- `LLM_ROUTING`
- `LLM_OBSERVABILITY`
- `PLATFORM_OBSERVABILITY`

Configure the connection details and authentication for the selected backends.

**Never commit real credentials or secret values in `.env`.**

The `.env` file should contain configuration and the connection details required to access the selected secrets provider. Application secrets, such as LLM API keys and database credentials, should be retrieved through the configured secrets integration using `resolve_secrets()`.

Keep `.env` out of source control.

## Running the demonstrations

The repository includes a root-level demonstration runner.

Run all available demonstration scenarios:

```bash
python main.py --demo all
```

The runner exercises the framework's configured capabilities, which may include:

- Application startup and secrets resolution
- Storage and checkpointer integrations
- Tool registration
- Skills and skill middleware
- Observability integrations
- LLM provider invocation and routing
- Agent execution
- Workflow execution
- Supervisor routing
- Structured output
- Streaming
- Middleware behavior

Some scenarios require live infrastructure, cloud credentials, external services, or paid LLM API access. Configure the required services before running them.

To execute an individual scenario:

```bash
python main.py --demo supervisor
```

Refer to the `DEMO_SCENARIOS` definition in `main.py` for the currently supported scenario names.

The demonstration runner is an integration and verification aid. It is not a substitute for a dedicated automated unit-test suite.

## Example usage

For a shorter walkthrough of the framework's public usage patterns, see:

```bash
python example_usage.py
```

The example demonstrates the main application interaction patterns:

1. Initialize the framework.
2. Invoke an agent directly.
3. Execute a workflow.
4. Invoke the supervisor with forced routing.
5. Invoke the supervisor with adaptive routing.

Use this example as a starting point when integrating the framework into your own application.

## Using the framework in your application

Install `mhlabs-agents` in your application environment and import the required framework components.

The framework is intended to provide reusable infrastructure and orchestration capabilities. Application-specific business logic should remain in the consuming application.

Typical integration responsibilities include:

- Defining application-specific agents.
- Implementing application-specific workflows.
- Registering tools and skills.
- Configuring provider integrations.
- Initializing the framework through its factory.
- Invoking agents and workflows from application services or APIs.

Keep application-specific configuration and business logic separate from the reusable framework package.

## Extending the framework

The framework is designed for extension rather than application-specific customization of its internal implementation.

Common extension points include:

- Adding new agent implementations.
- Creating new LangGraph workflows.
- Registering additional tools.
- Adding skills and skill integrations.
- Configuring supported LLM providers.
- Selecting supported secrets and storage backends.
- Integrating observability providers.

Follow the existing package structure and established implementation patterns when extending the framework.

Provider integrations should remain isolated behind their corresponding abstractions and factories. Avoid introducing provider-specific dependencies into unrelated framework components.

## Build and package validation

Build the source distribution and wheel:

```bash
python -m build
```

Validate the generated distribution metadata:

```bash
python -m twine check dist/*
```

Install the generated wheel into a clean virtual environment and verify that the package imports successfully before publishing a release.

## Dependency management

The project maintains exact dependency pins for reproducible builds.

- `requirements.txt` contains exact runtime dependency versions using `package==X.Y.Z`.
- `pyproject.toml` mirrors the runtime dependency pins exactly.
- `requirements-dev.txt` includes the runtime requirements and additional development tools.

Every runtime dependency update must be reviewed and applied consistently to both `requirements.txt` and `pyproject.toml`.

After updating dependencies, validate the environment:

```bash
python -m pip install -r requirements.txt
python -m pip check
python -m build
python -m twine check dist/*
```

Run the relevant integration demonstrations after dependency changes.

Do not introduce unpinned runtime dependencies or allow the two dependency definitions to drift.

## Contributing

Contributions are welcome.

Before submitting a change:

- Understand the existing package structure and implementation patterns.
- Keep changes focused and avoid unrelated refactoring.
- Preserve the framework's provider abstraction and runtime configuration model.
- Keep secrets out of source control.
- Update relevant examples when public APIs or usage patterns change.
- Validate dependency consistency when adding or updating runtime packages.
- Run the relevant demonstrations and package validation commands.

Submit changes through a pull request with a clear description of the implementation, its impact, and the validation performed.

## License

This project is licensed under the MIT License. See [LICENSE](LICENSE) for details.

---

**MHLabs — Modular, extensible building blocks for agentic AI systems.**