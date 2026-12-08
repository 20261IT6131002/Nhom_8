import pytest

from notes_app.exceptions import ValidationError
from notes_app.utils import validators as v


def _field(exc_info):
    return exc_info.value.field


@pytest.mark.parametrize("value", ["abc", "an.nguyen", "User_01", "a" * 50, "  an_01  "])
def test_username_ok(value):
    assert v.validate_username(value) == value.strip()


@pytest.mark.parametrize("value", ["", "ab", "a" * 51, "có dấu", "a b", "a@b", "a-b", None])
def test_username_bad(value):
    with pytest.raises(ValidationError) as exc:
        v.validate_username(value)
    assert _field(exc) == "username"


def test_email_normalised_to_lowercase():
    assert v.validate_email("  An@Example.COM ") == "an@example.com"


@pytest.mark.parametrize(
    "value",
    ["", "an", "an@", "@x.vn", "an@x", "a n@x.vn", "an@x.", "a@b@c.vn", "a" * 251 + "@x.vn"],
)
def test_email_bad(value):
    with pytest.raises(ValidationError) as exc:
        v.validate_email(value)
    assert _field(exc) == "email"


def test_password_ok_keeps_spaces():
    assert v.validate_password("  abcd1234") == "  abcd1234"


@pytest.mark.parametrize(
    "value,fragment",
    [
        ("abc123", "ít nhất 8"),
        ("abcdefgh", "chữ và số"),
        ("12345678", "chữ và số"),
        ("a1" * 70, "tối đa"),
        ("", "ít nhất 8"),
    ],
)
def test_password_bad(value, fragment):
    with pytest.raises(ValidationError, match=fragment) as exc:
        v.validate_password(value)
    assert _field(exc) == "password"


def test_display_name():
    assert v.validate_display_name("  Nguyễn An ") == "Nguyễn An"
    assert v.validate_display_name("   ") is None
    assert v.validate_display_name(None) is None
    with pytest.raises(ValidationError) as exc:
        v.validate_display_name("x" * 101)
    assert _field(exc) == "display_name"


def test_hex_color():
    assert v.validate_hex_color(None) is None
    assert v.validate_hex_color("  ") is None
    assert v.validate_hex_color("#a1b2c3") == "#A1B2C3"
    for bad in ("a1b2c3", "#abc", "#gggggg", "#a1b2c3d"):
        with pytest.raises(ValidationError) as exc:
            v.validate_hex_color(bad)
        assert _field(exc) == "color"
