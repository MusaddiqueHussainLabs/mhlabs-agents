"""MinIO S3-compatible storage provider implementation."""
from .aws_s3_provider import AWSS3Provider


class MinIOProvider(AWSS3Provider):
    """Uploads and downloads from MinIO using S3-compatible API."""

    def __init__(self, endpoint_url: str, access_key: str, secret_key: str, bucket: str):
        """
        Initialize MinIO provider.

        Args:
            endpoint_url: MinIO server endpoint URL
            access_key: Access key
            secret_key: Secret key
            bucket: Bucket name
        """
        # MinIO is S3-compatible, so we reuse the AWS S3 provider's logic
        # but with a custom endpoint
        import boto3
        self._bucket = bucket
        self._s3_client = boto3.client(
            "s3",
            endpoint_url=endpoint_url,
            aws_access_key_id=access_key,
            aws_secret_access_key=secret_key,
        )
