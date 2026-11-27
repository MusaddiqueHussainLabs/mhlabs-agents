"""Google Cloud Storage provider implementation."""
from .base_blob_storage_provider import BaseBlobStorageProvider


class GCPCloudStorageProvider(BaseBlobStorageProvider):
    """Uploads and downloads from Google Cloud Storage."""

    def __init__(self, bucket: str, project_id: str):
        """
        Initialize GCP Cloud Storage provider.

        Args:
            bucket: GCS bucket name
            project_id: Google Cloud project ID
        """
        super().__init__()
        self._bucket = bucket
        self._project_id = project_id
        # Import google-cloud-storage here to make it optional
        from google.cloud import storage
        self._client = storage.Client(project=project_id)
        self._bucket_obj = self._client.bucket(bucket)

    async def upload(self, container: str, path: str, content: bytes) -> None:
        """Upload content to GCS."""
        import asyncio
        loop = asyncio.get_event_loop()
        try:
            blob = self._bucket_obj.blob(f"{container}/{path}")
            await loop.run_in_executor(None, blob.upload_from_string, content)
        except Exception as e:
            self._logger.error(f"Failed to upload to GCS: {e}")
            raise

    async def download(self, container: str, path: str) -> bytes:
        """Download content from GCS."""
        import asyncio
        loop = asyncio.get_event_loop()
        try:
            blob = self._bucket_obj.blob(f"{container}/{path}")
            return await loop.run_in_executor(None, blob.download_as_bytes)
        except Exception as e:
            self._logger.error(f"Failed to download from GCS: {e}")
            raise

    def get_url(self, container: str, path: str) -> str:
        """Get the URL for a stored object."""
        return f"gs://{self._bucket}/{container}/{path}"
