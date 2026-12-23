"""Local research profile. Edit category expectations here, independently of ingestion."""

INVESTIGATION_TYPES: tuple[str, ...] = (
    "land_acquisition",
    "land_record_verification",
    "property_due_diligence",
    "ownership_claim_review",
    "survey_boundary_review",
    "infrastructure_project_investigation",
    "other",
)

# Project-defined illustrative evidence expectations per investigation type (NOT universal state law).
EXPECTED_CATEGORIES_BY_TYPE: dict[str, tuple[str, ...]] = {
    "land_acquisition": ("ownership_record", "sale_deed", "survey_record"),
    "land_record_verification": ("ownership_record", "mutation_record", "tax_receipt"),
    "property_due_diligence": ("sale_deed", "encumbrance_certificate", "ownership_record"),
    "ownership_claim_review": ("ownership_record", "sale_deed", "mutation_record"),
    "survey_boundary_review": ("survey_record", "ownership_record"),
    "infrastructure_project_investigation": ("ownership_record", "survey_record", "encumbrance_certificate"),
    "other": ("ownership_record",),
}


ALLOWED_DOCUMENT_TYPES: tuple[str, ...] = (
    "ownership_record",
    "sale_deed",
    "mutation_record",
    "survey_record",
    "encumbrance_certificate",
    "tax_receipt",
    "property_card",
    "patta",
    "khatian",
    "pahani",
    "pattadar_passbook",
    "court_or_dispute_record",
    "government_notice",
    "supporting_document",
    "unknown",
    "other",
)
