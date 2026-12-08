"""ORG-04: pure tests for Boolean search escaping and snippets."""

from notes_app.utils.search import build_boolean_query, escape_like, make_snippet


def test_short_terms_use_like_fallback():
    assert build_boolean_query("an to") is None


def test_boolean_operators_are_escaped_and_prefix_matching_is_enabled():
    assert build_boolean_query('Python +-*@ "quote"') == r'Python* \+\-\*\@* \"quote\"*'


def test_like_pattern_escapes_wildcards_escape_characters_and_backslash():
    assert escape_like(r"100%_!\ done") == r"100!%!_!!!\ done"


def test_snippet_centers_a_diacritic_insensitive_match():
    text = "Bắt đầu " + ("nội dung bình thường " * 10) + "ghi chú quan trọng" + (" cuối " * 10)

    snippet = make_snippet(text, "ghi chu", width=60)

    assert "ghi chú quan trọng" in snippet
    assert len(snippet) <= 62
    assert snippet.startswith("…") and snippet.endswith("…")


def test_snippet_handles_missing_keyword_and_invalid_width():
    assert make_snippet("một câu dài", "không có", width=5) == "một …"
    assert make_snippet("nội dung", "từ", width=0) == ""
