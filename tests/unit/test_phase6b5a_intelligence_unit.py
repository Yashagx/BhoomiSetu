"""Phase 6B.5A unit tests for adaptive preprocessing, layout blocks, tables, regional dicts, and insights."""

from __future__ import annotations

from pipelines.document_intelligence import (
    REGIONAL_LAND_DICTIONARY,
    analyze_layout_blocks,
    choose_ocr_languages,
    detect_regional_terms,
    extract_kv_and_tables,
    generate_investigator_insights,
    select_preprocessing_profile,
)


def test_adaptive_preprocessing_profiles() -> None:
    orig = select_preprocessing_profile(width=1200, height=1600, mean_brightness=200, contrast_std=55)
    assert orig.profile == "ORIGINAL"
    assert orig.coordinate_transform["reversible"] is True

    skew = select_preprocessing_profile(width=1200, height=1600, mean_brightness=200, contrast_std=55, deskew_angle_deg=3.2)
    assert skew.profile == "SCAN_ENHANCED"

    tbl = select_preprocessing_profile(width=1200, height=1600, mean_brightness=200, contrast_std=55, has_table_lines=True)
    assert tbl.profile == "TABLE_FOCUSED"

    low = select_preprocessing_profile(width=800, height=800, mean_brightness=90, contrast_std=18)
    assert low.profile == "LOW_CONTRAST"


def test_script_aware_ocr_routing() -> None:
    assert choose_ocr_languages("Tamil Nadu") == ["eng", "tam"]
    assert choose_ocr_languages("Karnataka") == ["eng", "kan"]
    assert choose_ocr_languages("Maharashtra") == ["eng", "mar"]
    assert choose_ocr_languages("Telangana") == ["eng", "tel"]
    assert choose_ocr_languages("West Bengal") == ["eng", "ben"]
    assert choose_ocr_languages("Unknown") == ["eng"]


def test_layout_tables_regional_and_insights() -> None:
    sample = (
        "GOVERNMENT OF TAMIL NADU\n"
        "Survey No: 125/3A\n"
        "Owner: Ramesh Kumar\n"
        "Patta Chitta Taluk Kattankulathur\n"
        "Survey | Extent | Unit\n"
        "125/3A | 2.50 | acre\n"
        "Official Seal\n"
        "Page 1"
    )
    blocks = analyze_layout_blocks(sample)
    assert blocks[0].block_type == "HEADER"
    assert blocks[-1].block_type == "FOOTER"
    stamp = next(b for b in blocks if b.block_type == "STAMP_REGION")
    assert stamp.uncertainty is not None

    kv, tables = extract_kv_and_tables(sample)
    assert any(p["key"] == "Survey No" and p["value"] == "125/3A" for p in kv)
    assert len(tables) == 1 and tables[0].headers == ["Survey", "Extent", "Unit"]
    assert tables[0].row_count == 1

    assert set(REGIONAL_LAND_DICTIONARY.keys()) == {"Tamil Nadu", "Karnataka", "Maharashtra", "Telangana", "West Bengal"}
    terms = detect_regional_terms(sample, state="Tamil Nadu")
    assert "patta" in terms["Tamil Nadu"] and "chitta" in terms["Tamil Nadu"]

    insights = generate_investigator_insights(
        document_id="DOC-1",
        discrepancies=[{"rule_id": "D04", "title": "Extent difference", "description": "2.5 vs 2.0", "source_document_ids": ["DOC-1", "DOC-2"], "severity": "high"}],
        missing_fields=["mutation_ref"],
        regional_terms=terms,
    )
    assert len(insights) == 3
    for ins in insights:
        assert "never determines ownership" in ins.limitations.lower() or ins.limitations
