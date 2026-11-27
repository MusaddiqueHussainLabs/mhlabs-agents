from azure.storage.blob.aio import BlobServiceClient
from azure.identity.aio import DefaultAzureCredential

from mhlabs_agents.shared.constants import ERR_SECRETS_LOAD
from mhlabs_agents.shared.storage.base_blob_storage_provider import BaseBlobStorageProvider


class AzureBlobProvider(BaseBlobStorageProvider):
    def __init__(self, account_url: str, connection_string: str = "", use_managed_identity: bool = False) -> None:
        self.account_url = account_url
        self.connection_string = connection_string
        self.use_managed_identity = use_managed_identity
        self._client: BlobServiceClient | None = None

    async def _ensure_client(self) -> BlobServiceClient:
        if self._client is None:
            if self.use_managed_identity:
                credential = DefaultAzureCredential()
                self._client = BlobServiceClient(account_url=self.account_url, credential=credential)
            elif self.connection_string:
                self._client = BlobServiceClient.from_connection_string(self.connection_string)
            else:
                raise ValueError("Either connection_string or use_managed_identity must be configured.")
        return self._client

    async def upload(self, container: str, path: str, content: bytes) -> None:
        try:
            client = await self._ensure_client()
            blob_client = client.get_blob_client(container=container, blob=path)
            await blob_client.upload_blob(content, overwrite=True)
        except Exception as e:
            raise Exception(
                ERR_SECRETS_LOAD.format(secret=f"{container}/{path}", provider="azure_blob", error=str(e))
            ) from e

    async def download(self, container: str, path: str) -> bytes:
        try:
            client = await self._ensure_client()
            blob_client = client.get_blob_client(container=container, blob=path)
            download_stream = await blob_client.download_blob()
            return await download_stream.readall()
        except Exception as e:
            raise Exception(
                ERR_SECRETS_LOAD.format(secret=f"{container}/{path}", provider="azure_blob", error=str(e))
            ) from e

    def get_url(self, container: str, path: str) -> str:
        return f"{self.account_url.rstrip('/')}/{container}/{path}"

    async def close(self) -> None:
        if self._client is not None:
            await self._client.close()
            self._client = None
