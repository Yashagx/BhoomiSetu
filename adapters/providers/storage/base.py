"""Storage provider base interface."""

from __future__ import annotations

from abc import ABC, abstractmethod

from core.contracts.providers import StoredObjectMetadata


class StorageSecurityError(ValueError):
    """Raised when an object key violates storage sandbox boundaries."""


class StorageProvider(ABC):
    provider_id: str

    @abstractmethod
    def put_bytes(self, object_key: str, data: bytes, content_type: str | None = None) -> StoredObjectMetadata:
        """Persist raw bytes safely under the given logical key."""

    @abstractmethod
    def get_bytes(self, object_key: str) -> bytes:
        """Retrieve raw bytes for an existing logical key."""

    @abstractmethod
    def exists(self, object_key: str) -> bool:
        """Check whether an object exists."""

    @abstractmethod
    def get_metadata(self, object_key: str) -> StoredObjectMetadata:
        """Return safe object metadata including SHA-256 checksum."""

    @abstractmethod
    def delete(self, object_key: str) -> bool:
        """Delete an object if present and return True if removed."""
