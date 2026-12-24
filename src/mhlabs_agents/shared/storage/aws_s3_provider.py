"""AWS S3 storage provider implementation."""
from .base_blob_storage_provider import BaseBlobStorageProvider


class AWSS3Provider(BaseBlobStorageProvider):
    """Uploads and downloads from AWS S3."""

    def __init__(self, bucket: str, region: str = "us-east-1"):
        """
        Initialize AWS S3 provider.

        Args:
            bucket: S3 bucket name
            region: AWS region
        """
        super().__init__()
        self._bucket = bucket
        self._region = region
        # Import boto3 here to make it optional
        import boto3
        self._s3_client = boto3.client("s3", region_name=region)

    async def upload(self, container: str, path: str, content: bytes) -> None:
        """Upload content to S3."""
        import asyncio
        loop = asyncio.get_event_loop()
        try:
            await loop.run_in_executor(
                None,
                self._s3_client.put_object,
                {"Bucket": self._bucket, "Key": f"{container}/{path}", "Body": content},
            )
        except Exception as e:
            self._logger.error(f"Failed to upload to S3: {e}")
            raise

    async def download(self, container: str, path: str) -> bytes:
        """Download content from S3."""
        import asyncio
        loop = asyncio.get_event_loop()
        try:
            response = await loop.run_in_executor(
                None,
                self._s3_client.get_object,
                {"Bucket": self._bucket, "Key": f"{container}/{path}"},
            )
            return response["Body"].read()
        except Exception as e:
            self._logger.error(f"Failed to download from S3: {e}")
            raise

    def get_url(self, container: str, path: str) -> str:
        """Get the URL for a stored object."""
        return f"s3://{self._bucket}/{container}/{path}"
