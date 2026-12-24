from abc import ABC, abstractmethod


class BaseBlobStorageProvider(ABC):
    @abstractmethod
    async def upload(self, container: str, path: str, content: bytes) -> None:
        """Upload content to object storage."""
        pass

    @abstractmethod
    async def download(self, container: str, path: str) -> bytes:
        """Download content from object storage."""
        pass

    @abstractmethod
    def get_url(self, container: str, path: str) -> str:
        """Get a publicly accessible URL for a blob (no network call)."""
        pass
