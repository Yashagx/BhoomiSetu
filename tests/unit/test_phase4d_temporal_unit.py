"""Phase 4D unit tests: multilingual dates, intervals, roles, As-of Date, and Phase 4C regex fix."""

from __future__ import annotations

from agents.document.roles import extract_contextual_parties
from agents.temporal.agent import TemporalReasoningAgent, query_as_of_date
from agents.temporal.date_normalizer import classify_date_role, normalize_multilingual_date
from core.contracts.temporal import TemporalRunInput


def test_exact_date_and_leap_year():
    res = normalize_multilingual_date("29/02/2024")
    assert res.precision == "EXACT_DAY"
    assert res.normalized_date == "2024-02-29"

    bad = normalize_multilingual_date("29/02/2023")
    assert bad.precision == "INVALID"
    assert bad.normalized_date is None


def test_invalid_and_ocr_corrupted_dates():
    assert normalize_multilingual_date("32/01/2025").precision == "INVALID"
    corrupt = normalize_multilingual_date("1203-2024")
    assert corrupt.precision in {"INVALID", "UNKNOWN"}
    assert corrupt.normalized_date is None


def test_ambiguous_dd_mm_vs_mm_dd():
    amb = normalize_multilingual_date("05/06/2024")
    assert amb.precision == "AMBIGUOUS"
    assert len(amb.alternatives) >= 2


def test_indic_digits_date_normalization():
    # Devanagari digits: १५/०६/२०२४ (unambiguous day=15)
    dev = normalize_multilingual_date("१५/०६/२०२४")
    assert dev.normalized_date == "2024-06-15"
    assert dev.precision == "EXACT_DAY"


def test_month_and_year_interval_bounds():
    m = normalize_multilingual_date("March 2022")
    assert m.precision == "MONTH"
    assert m.earliest_date == "2022-03-01"
    assert m.latest_date == "2022-03-31"

    y = normalize_multilingual_date("2021")
    assert y.precision == "YEAR"
    assert y.earliest_date == "2021-01-01"
    assert y.latest_date == "2021-12-31"

    fy = normalize_multilingual_date("FY 2023-24")
    assert fy.precision == "FINANCIAL_YEAR"
    assert fy.earliest_date == "2023-04-01"
    assert fy.latest_date == "2024-03-31"


def test_overlapping_and_same_day_interval_relationships():
    agent = TemporalReasoningAgent()
    docs = [
        {
            "document_id": "d1",
            "document_name": "doc_month",
            "fields": [
                {"field_name": "document_date", "raw_value": "March 2022", "semantic_role": "issue_date", "supporting_text": "Issued March 2022"},
                {"field_name": "survey_number", "raw_value": "125/3", "normalized_value": "125/3"},
            ],
        },
        {
            "document_id": "d2",
            "document_name": "doc_day",
            "fields": [
                {"field_name": "document_date", "raw_value": "15/03/2022", "semantic_role": "issue_date", "supporting_text": "Issued 15/03/2022"},
                {"field_name": "survey_number", "raw_value": "125/3", "normalized_value": "125/3"},
            ],
        },
    ]
    res = agent.run(TemporalRunInput(), docs_payload=docs)
    assert any(r.relationship_type == "OVERLAPS" and not r.is_definite for r in res.relationships)


def test_date_semantic_role_classification():
    assert classify_date_role(None, "Executed on 12 June 2024") == "execution_date"
    assert classify_date_role(None, "Registered on 15 June 2024") == "registration_date"
    assert classify_date_role(None, "Mutation order dated 01/07/2024") == "mutation_order_date"


def test_as_of_date_separates_retrospective_and_uncertain():
    events = [
        {
            "event_id": "e1",
            "earliest_date": "2023-05-10",
            "latest_date": "2023-05-10",
            "document_issue_date": "2025-01-15",
        },
        {
            "event_id": "e2",
            "earliest_date": "2024-01-01",
            "latest_date": "2024-12-31",
            "document_issue_date": "2024-06-01",
        },
        {
            "event_id": "e3",
            "earliest_date": None,
            "latest_date": None,
            "document_issue_date": None,
        },
    ]
    out = query_as_of_date(events, "2024-06-30")
    assert [e["event_id"] for e in out["events_occurred_by_date"]] == ["e1"]
    assert [e["event_id"] for e in out["retrospective_later_records"]] == ["e1"]
    assert {e["event_id"] for e in out["uncertain_inclusion"]} == {"e2", "e3"}


def test_phase4c_ownership_regex_does_not_match_prose():
    text = "Ownership patta chitta record for survey 125/3. Owner: Rajesh Kumar."
    parties = extract_contextual_parties([{"page_number": 1, "raw_text": text}])
    raw_names = [p["name_raw"].lower() for p in parties]
    assert not any("ship patta" in n for n in raw_names)
    assert any("rajesh kumar" in n for n in raw_names)
