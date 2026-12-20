"""The results dataset card that every results upload writes to the hub.

A results upload stages README.md afresh, so whatever card the code produces replaces
the one on the hub. These tests pin the content a reader needs to use and cite it.
"""

from __future__ import annotations

from neurotic_docx_bench import hub


def _card() -> str:
    return hub._dataset_card("results")


def test_results_card_front_matter_declares_licence_and_source() -> None:
    card = _card()
    assert card.startswith("---\n")
    front = card.split("---\n")[1]
    assert f"license: {hub.LICENSE_ID}" in front
    assert "superdoc-dev/docx-corpus" in front


def test_results_card_says_what_is_measured_and_how_failures_count() -> None:
    card = _card()
    assert "DOCX → PDF" in card
    assert "Redlines" in card
    assert "counts as 0" in card


def test_results_card_discloses_the_authors_own_tools() -> None:
    card = _card()
    assert "jubarte and jubarte-js" in card
    assert "win no awards" in card


def test_results_card_names_both_word_references() -> None:
    card = _card()
    assert "Word for Mac" in card
    assert "Word for Windows" in card
    assert "results/edition_2612_winword/REPORT.md" in card


def test_results_card_is_citable() -> None:
    card = _card()
    assert "```bibtex" in card
    assert "@misc{souzarodrigues2026neuroticdocxbench," in card
    assert "author       = {Souza Rodrigues, Arthur}" in card


def test_results_card_keeps_the_folder_layout() -> None:
    card = _card()
    assert "`v<version>/`" in card
    assert hub.MANIFEST_NAME in card


def test_fixtures_card_is_unchanged_in_kind() -> None:
    card = hub._dataset_card("fixtures")
    assert "# neurotic-docx-bench fixtures" in card
    assert f"license: {hub.LICENSE_ID}" in card
