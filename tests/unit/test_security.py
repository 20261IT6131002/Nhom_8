import pytest

from notes_app.utils import security


@pytest.fixture(autouse=True)
def fast_hashing(monkeypatch):
    monkeypatch.setattr(security, "PBKDF2_ITERATIONS", 1_000)


def test_hash_has_documented_format():
    algorithm, iterations, salt, digest = security.hash_password("matkhau123").split("$")
    assert algorithm == "pbkdf2_sha256" and iterations == "1000" and salt and digest


def test_same_password_gives_different_hashes():
    assert security.hash_password("matkhau123") != security.hash_password("matkhau123")


def test_verify_accepts_right_and_rejects_wrong_password():
    stored = security.hash_password("matkhau123")
    assert security.verify_password("matkhau123", stored)
    assert not security.verify_password("matkhau124", stored)
    assert not security.verify_password("", stored)


def test_verify_supports_unicode_password():
    stored = security.hash_password("mật khẩu 123 ✓")
    assert security.verify_password("mật khẩu 123 ✓", stored)


@pytest.mark.parametrize(
    "broken",
    [
        "",
        "plaintext",
        "pbkdf2_sha256$1000$onlythree",
        "md5$1000$c2FsdA==$aGFzaA==",
        "pbkdf2_sha256$abc$c2FsdA==$aGFzaA==",
        "pbkdf2_sha256$0$c2FsdA==$aGFzaA==",
        "pbkdf2_sha256$-5$c2FsdA==$aGFzaA==",
        "pbkdf2_sha256$99999999999$c2FsdA==$aGFzaA==",
        "pbkdf2_sha256$1000$!!!$aGFzaA==",
        "a$b$c$d$e",
    ],
)
def test_verify_returns_false_for_corrupt_data(broken):
    assert security.verify_password("matkhau123", broken) is False


def test_verify_returns_false_for_non_string_hash():
    assert security.verify_password("x", None) is False  # type: ignore[arg-type]


def test_needs_rehash(monkeypatch):
    stored = security.hash_password("matkhau123")
    assert not security.needs_rehash(stored)
    monkeypatch.setattr(security, "PBKDF2_ITERATIONS", 2_000)
    assert security.needs_rehash(stored)
    assert security.needs_rehash("khong-phai-hash")


def test_explicit_iterations_override():
    assert security.hash_password("x", iterations=5).split("$")[1] == "5"


def test_default_iteration_count_is_at_least_owasp_minimum():
    import importlib

    fresh = importlib.reload(security)
    assert fresh.PBKDF2_ITERATIONS >= 310_000
