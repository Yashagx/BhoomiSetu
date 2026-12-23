"""Source-only contract. Does not schedule work or include classification or review labels."""

from uuid import UUID

from pydantic import BaseModel, ConfigDict


class OCRInput(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    investigation_id: UUID
    document_id: UUID
    version_id: UUID
    source_reference: str
    page: int
    mime_type: str
    width: int | None
    height: int | None
    checksum: str
    integrity_status: str
    eligible: bool
    reason: str
    language_hint: str | None
