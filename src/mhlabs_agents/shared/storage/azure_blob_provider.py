from azure.core.exceptions import ResourceExistsError
from azure.identity.aio import DefaultAzureCredential
from azure.storage.blob.aio import BlobServiceClient

from mhlabs_agents.shared.constants import (
    ERR_BLOB_STORAGE_NOT_CONFIGURED,
    ERR_BLOB_STORAGE_OPERATION,
    OBJECT_STORAGE_AZURE_BLOB,
)
from mhlabs_agents.shared.storage.base_blob_storage_provider import BaseBlobStorageProvider


class BlobStorageError(Exception):
    """Raised when a blob storage operation fails."""


class AzureBlobProvider(BaseBlobStorageProvider):
    """Azure Blob provider — real Azure or Azurite-compatible emulator (floci-az),."""

    def __init__(self, account_url: str, connection_string: str = "", use_managed_identity: bool = False) -> None:
        self.account_url = account_url
        self.connection_string = connection_string
        self.use_managed_identity = use_managed_identity
        self._client: BlobServiceClient | None = None
        self._credential: DefaultAzureCredential | None = None

    async def _ensure_client(self) -> BlobServiceClient:
        if self._client is None:
            if self.use_managed_identity and self.account_url:
                self._credential = DefaultAzureCredential()
                self._client = BlobServiceClient(account_url=self.account_url, credential=self._credential)
            elif self.connection_string:
                self._client = BlobServiceClient.from_connection_string(self.connection_string)
            else:
                raise BlobStorageError(ERR_BLOB_STORAGE_NOT_CONFIGURED)
        return self._client

    def _error(self, operation: str, container: str, path: str, e: Exception) -> BlobStorageError:
        if isinstance(e, BlobStorageError):
            return e
        return BlobStorageError(
            ERR_BLOB_STORAGE_OPERATION.format(
                operation=operation, container=container, path=path,
                provider=OBJECT_STORAGE_AZURE_BLOB, error=f"{type(e).__name__}: {e}",
            )
        )

    async def upload(self, container: str, path: str, content: bytes) -> None:
        try:
            client = await self._ensure_client()
            try:
                await client.create_container(container)
            except ResourceExistsError:
                pass
            await client.get_blob_client(container=container, blob=path).upload_blob(content, overwrite=True)
        except Exception as e:
            raise self._error("upload", container, path, e) from e

    async def download(self, container: str, path: str) -> bytes:
        try:
            client = await self._ensure_client()
            stream = await client.get_blob_client(container=container, blob=path).download_blob()
            return await stream.readall()
        except Exception as e:
            raise self._error("download", container, path, e) from e

    def get_url(self, container: str, path: str) -> str:
        if self.account_url:
            return f"{self.account_url.rstrip('/')}/{container}/{path}"
        if self._client is not None:
            return f"{self._client.url.rstrip('/')}/{container}/{path}"
        return f"{container}/{path}"

    async def close(self) -> None:
        if self._client is not None:
            await self._client.close()
            self._client = None
        if self._credential is not None:
            await self._credential.close()
            self._credential = None
