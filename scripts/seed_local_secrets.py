"""
Seed the LOCAL floci-az Key Vault with the secrets the system resolves at startup.

    GROQ_API_KEY=<your key> python scripts/seed_local_secrets.py     # or omit the env var to be prompted

Idempotent. Local development only: refuses to run unless AZURE_EMULATOR_ENDPOINT is set and
ENVIRONMENT=development. The values written are emulator-only (local MongoDB, the public well-known
dev-storage account) — never real credentials. The one real credential, your Groq API key, comes from the
GROQ_API_KEY environment variable or a hidden prompt and goes only into the emulated vault, never into a file.
"""
import getpass
import os
import sys
import time

from azure.core.exceptions import ResourceNotFoundError

from mhlabs_agents.shared.config.settings import Settings
from mhlabs_agents.shared.constants import (
    ENV_DEVELOPMENT,
    LLM_PROVIDER_GROQ,
    FLOCI_AZ_DEFAULT_ACCOUNT_KEY,
    SECRET_AZURE_BLOB_CONNECTION_STRING,
    SECRET_GROQ_API_KEY,
    SECRET_MONGODB_URI,
)
from mhlabs_agents.shared.secrets.azure_emulator import (
    build_emulator_secret_client,
    emulator_vault_url,
)

LOCAL_MONGODB_URI = "mongodb://localhost:27017"
WAIT_SECONDS = 30


def blob_connection_string(endpoint: str, account: str) -> str:
    base = endpoint.rstrip("/")
    return (
        f"DefaultEndpointsProtocol=http;AccountName={account};AccountKey={FLOCI_AZ_DEFAULT_ACCOUNT_KEY};"
        f"BlobEndpoint={base}/{account};QueueEndpoint={base}/{account}-queue;TableEndpoint={base}/{account}-table;"
    )


def main() -> int:
    settings = Settings()
    if not settings.AZURE_EMULATOR_ENDPOINT or settings.ENVIRONMENT != ENV_DEVELOPMENT:
        print("Refusing to run: needs AZURE_EMULATOR_ENDPOINT set and ENVIRONMENT=development (see .env.example).")
        return 2
    endpoint, account = settings.AZURE_EMULATOR_ENDPOINT, settings.AZURE_EMULATOR_ACCOUNT
    client = build_emulator_secret_client(endpoint, account)
    secrets = {
        SECRET_MONGODB_URI: LOCAL_MONGODB_URI,
        SECRET_AZURE_BLOB_CONNECTION_STRING: blob_connection_string(endpoint, account),
    }
    groq_key = os.environ.get("GROQ_API_KEY", "").strip()
    if not groq_key and settings.DEFAULT_LLM_PROVIDER == LLM_PROVIDER_GROQ and sys.stdin.isatty():
        groq_key = getpass.getpass("Groq API key (https://console.groq.com/keys; Enter to skip): ").strip()
    if groq_key:
        secrets[SECRET_GROQ_API_KEY] = groq_key
    print(f"Seeding {emulator_vault_url(endpoint, account)}")
    deadline = time.time() + WAIT_SECONDS
    for name, value in secrets.items():
        while True:
            try:
                try:
                    if client.get_secret(name).value == value:
                        print(f"  = {name} (already set)")
                        break
                except ResourceNotFoundError:
                    pass
                client.set_secret(name, value)
                print(f"  + {name}")
                break
            except Exception as e:  # emulator still starting
                if time.time() > deadline:
                    print(f"Could not reach floci-az at {endpoint}: {type(e).__name__}: {e}")
                    print("Is it running? `docker compose up -d`")
                    return 1
                time.sleep(1)
    if settings.DEFAULT_LLM_PROVIDER == LLM_PROVIDER_GROQ and SECRET_GROQ_API_KEY not in secrets:
        try:
            client.get_secret(SECRET_GROQ_API_KEY)
        except ResourceNotFoundError:
            print(f"WARNING: {SECRET_GROQ_API_KEY} is not in the vault; startup will fail until you add it")
            print("         (re-run with GROQ_API_KEY=<key> python scripts/seed_local_secrets.py)")
    client.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
