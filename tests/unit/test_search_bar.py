"""ORG-04: SearchBar date filter parsing and inclusive end-of-day handling."""

from datetime import datetime, time

import pytest

from notes_app.ui.widgets.search_bar import SearchBar


def test_parse_day_returns_start_or_end_of_day():
    start = SearchBar._parse_day("2026-12-08", "Từ ngày", end=False)
    end = SearchBar._parse_day("2026-12-08", "Đến ngày", end=True)

    assert start == datetime(2026, 12, 8, 0, 0)
    assert end == datetime.combine(datetime(2026, 12, 8).date(), time.max)


@pytest.mark.parametrize("value", ["20261208", "08/12/2026", "2026-02-30"])
def test_parse_day_rejects_non_iso_or_invalid_dates(value):
    with pytest.raises(ValueError):
        SearchBar._parse_day(value, "Ngày", end=False)


def test_parse_day_accepts_blank_as_no_filter():
    assert SearchBar._parse_day("  ", "Ngày", end=False) is None
