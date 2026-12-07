"""Unit tests for Phase 1: handbook section parsing and table extraction."""
from assistant.parser import (
    extract_tables,
    normalize_numbers,
    normalize_text,
    parse_abbreviations,
    parse_handbook,
)
from assistant.qa import load_handbook


def test_parse_handbook_extracts_all_numbered_and_appendix_sections():
    sections = parse_handbook(load_handbook())
    ids = [s.section_id for s in sections]

    assert "1.1" in ids
    assert "4.2" in ids
    assert "25.3" in ids
    assert "A.1" in ids
    assert "A.4" in ids
    assert "B.1" in ids
    assert len(sections) >= 100

    by_id = {s.section_id: s for s in sections}
    assert by_id["4.2"].heading == "4.2 Earned leave"
    assert by_id["4.2"].chapter_num == "4"
    assert by_id["4.2"].chapter_title == "Kinds of leave"
    assert not by_id["4.2"].is_superseded


def test_appendix_a_flags_and_superseded_by_links():
    sections = parse_handbook(load_handbook())
    by_id = {s.section_id: s for s in sections}

    for app_id, expected_current in [("A.1", "5.1"), ("A.2", "4.2"), ("A.3", "7.4"), ("A.4", "8.1")]:
        sec = by_id[app_id]
        assert sec.is_superseded is True
        assert sec.superseded_by == expected_current
        assert sec.chapter_num == "A"


def test_markdown_table_extraction():
    sections = parse_handbook(load_handbook())
    by_id = {s.section_id: s for s in sections}

    sec_62 = by_id["6.2"]
    assert len(sec_62.tables) == 1
    assert sec_62.tables[0].headers == ["Grade", "Who", "Daily allowance", "Hotel limit per night"]
    assert len(sec_62.tables[0].rows) == 4
    assert sec_62.tables[0].rows[1][0] == "G2"

    sec_81 = by_id["8.1"]
    assert len(sec_81.tables) == 1
    assert sec_81.tables[0].headers == ["Status", "Notice period"]
    assert len(sec_81.tables[0].rows) == 3

    sec_101 = by_id["10.1"]
    assert len(sec_101.tables) == 1
    assert len(sec_101.tables[0].rows) >= 9


def test_extract_tables_ignores_non_table_pipes():
    tables = extract_tables("Regular line | with pipe\nAnother line.")
    assert tables == []


def test_parse_abbreviations_from_appendix_b():
    sections = parse_handbook(load_handbook())
    abbrs = parse_abbreviations(sections)
    assert abbrs["wfh"] == "work from home"
    assert abbrs["el"] == "earned leave"
    assert abbrs["lwp"] == "leave without pay"
    assert abbrs["ctc"] == "cost to company"


def test_normalization_helpers():
    assert normalize_numbers("₹2,00,000 per year") == " 200000 per year"
    assert normalize_text("  ₹1,50,000  per   YEAR ") == "150000 per year"
