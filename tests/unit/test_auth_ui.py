"""AUTH-03/AUTH-04: chạy giao diện Tk thật với AuthService + repo giả (không cần MySQL, không cần DB)."""

import gc
import os
import time
import tkinter
from types import SimpleNamespace

import pytest

from fakes import FakeUserRepository
from notes_app.bootstrap import build_container
from notes_app.config import load_config
from notes_app.exceptions import DatabaseError
from notes_app.services import AuthService
from notes_app.ui import auth_actions
from notes_app.ui.async_task import run_in_background
from notes_app.ui.events import Events
from notes_app.ui.views.profile_dialog import ProfileDialog
from notes_app.utils import security

pytestmark = pytest.mark.gui


@pytest.fixture(autouse=True)
def fast_hashing(monkeypatch):
    monkeypatch.setattr(security, "PBKDF2_ITERATIONS", 1_000)


@pytest.fixture(scope="module")
def _tk_app():
    """Một cửa sổ Tk dùng chung cho cả file (tạo/huỷ nhiều `Tk()` liên tiếp đôi lúc làm Tcl lỗi ngẫu nhiên)."""
    from notes_app.ui.app import NotesApp

    if os.name != "nt" and not os.environ.get("DISPLAY"):
        pytest.skip("Không có màn hình để chạy Tk")
    try:
        application = NotesApp(build_container(load_config(env_file=None, environ={})))
    except tkinter.TclError as exc:  # pragma: no cover
        pytest.skip(f"Tk không khả dụng: {exc}")
    application.withdraw()
    yield application
    application.destroy()


@pytest.fixture
def app(_tk_app):
    """Trạng thái sạch cho mỗi test: người dùng/phiên/bộ lọc/màn hình mới, service giả mới."""
    container = _tk_app.ctx.services
    container.session.end()
    container.auth = AuthService(FakeUserRepository(), container.session)  # type: ignore[arg-type]
    container.db = SimpleNamespace(ping=lambda: True)  # type: ignore[assignment]
    _tk_app.ctx.bus._handlers.clear()  # bỏ đăng ký của test trước
    _tk_app.views.reset()
    _tk_app.ctx.filters.reset()
    gc.collect()
    yield _tk_app
    _tk_app.views.reset()
    gc.collect()


def pump(app, condition, timeout=5.0):
    """Chạy vòng lặp sự kiện Tk cho tới khi `condition()` đúng (luồng nền trả kết quả qua after())."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        app.update()
        if condition():
            return
        time.sleep(0.005)
    raise AssertionError("Hết thời gian chờ giao diện")


def register(app, username="an_nguyen", email="an@example.com", password="matkhau123", name="Nguyễn An"):
    view = app.views.show("register")
    gc.collect()
    for key, value in (("username", username), ("email", email), ("display_name", name), ("password", password)):
        view.fields[key].var.set(value)
    view.fields["confirm"].var.set(password)
    view._submit()
    return view


def login(app, identifier="an_nguyen", password="matkhau123"):
    view = app.views.show("login")
    gc.collect()
    view.identifier.var.set(identifier)
    view.password.var.set(password)
    view._submit()
    return view


def test_register_login_logout_flow(app):
    events = []
    app.ctx.bus.subscribe(Events.USER_LOGGED_IN, lambda user: events.append(("in", user.username)))
    app.ctx.bus.subscribe(Events.USER_LOGGED_OUT, lambda: events.append(("out",)))

    register(app)
    pump(app, lambda: app.views.current == "login")
    login_view = app.views._views["login"]  # không gọi show() lần nữa: sẽ xoá thông báo vừa hiện
    assert login_view.identifier.value == "an_nguyen"  # tên đăng nhập được điền sẵn sau khi đăng ký
    assert "thành công" in login_view.message._text.get()

    login_view = login(app, password="sai-mat-khau1")
    pump(app, lambda: login_view.message._text.get().startswith("Tên đăng nhập hoặc mật khẩu"))
    assert app.views.current == "login" and login_view.password.value == ""

    login(app)
    pump(app, lambda: app.views.current == "main")
    assert app.ctx.services.session.current_user.username == "an_nguyen"
    assert events == [("in", "an_nguyen")]

    app.ctx.filters.update(notebook_id=5)
    auth_actions.logout(app.ctx, app.views)
    assert app.views.current == "login" and not app.ctx.services.session.is_authenticated
    assert events[-1] == ("out",)
    assert app.ctx.filters.query.notebook_id is None  # bộ lọc của người trước bị xoá
    assert app.views.show("login").password.value == ""
    assert "main" not in app.views._views  # màn hình chính (và ghi chú của người trước) đã bị huỷ


def test_login_form_requires_both_fields_without_calling_service(app):
    calls = []
    app.ctx.services.auth.login = lambda *a: calls.append(a)  # type: ignore[method-assign]
    view = app.views.show("login")
    view._submit()
    assert view.identifier.error.get() and not calls
    view.identifier.var.set("an")
    view._submit()
    assert view.password.error.get() and not calls


def test_account_locked_message_is_shown(app):
    register(app)
    pump(app, lambda: app.views.current == "login")
    for _ in range(5):
        view = login(app, password="sai-mat-khau1")
        pump(app, lambda v=view: not v._busy)
    assert "khoá tạm thời" in view.message._text.get()
    view = login(app)  # đúng mật khẩu nhưng vẫn đang khoá
    pump(app, lambda: not view._busy)
    assert app.views.current == "login" and "khoá tạm thời" in view.message._text.get()


def test_register_shows_errors_next_to_each_field_and_does_not_call_service(app):
    calls = []
    app.ctx.services.auth.register = lambda *a: calls.append(a)  # type: ignore[method-assign]
    view = app.views.show("register")
    view.fields["username"].var.set("a")
    view.fields["email"].var.set("khong-hop-le")
    view.fields["password"].var.set("abc")
    view.fields["confirm"].var.set("khac")
    view._submit()
    for name in ("username", "email", "password", "confirm"):
        assert view.fields[name].error.get(), name
    assert not view.fields["display_name"].error.get() and not calls


def test_register_blur_validates_only_non_empty_fields(app):
    view = app.views.show("register")
    assert view._validate_field("username", on_blur=True)  # trống: chưa báo lỗi
    view.fields["username"].var.set("a b")
    assert not view._validate_field("username", on_blur=True)
    assert "chữ không dấu" in view.fields["username"].error.get()
    view.fields["username"].var.set("an_nguyen")
    assert view._validate_field("username", on_blur=True) and not view.fields["username"].error.get()


def test_register_duplicate_email_error_lands_on_email_field(app):
    register(app)
    pump(app, lambda: app.views.current == "login")
    view = register(app, username="binh")
    pump(app, lambda: view.fields["email"].error.get() != "")
    assert "Email" in view.fields["email"].error.get() and app.views.current == "register"


def test_database_error_offers_retry_and_retry_pings(app):
    def broken(*_args):
        raise DatabaseError("Mất kết nối MySQL.")

    app.ctx.services.auth.login = broken  # type: ignore[method-assign]
    view = login(app)
    pump(app, lambda: view.retry_button.winfo_manager() == "pack")
    assert "cơ sở dữ liệu" in view.message._text.get()

    view._retry_connection()
    pump(app, lambda: "Đã kết nối lại" in view.message._text.get())
    assert view.retry_button.winfo_manager() == ""


def test_unexpected_error_is_not_a_traceback(app):
    def boom(*_args):
        raise RuntimeError("chi tiết nội bộ")

    app.ctx.services.auth.login = boom  # type: ignore[method-assign]
    view = login(app)
    pump(app, lambda: view.message._text.get() != "")
    assert "không mong muốn" in view.message._text.get() and "chi tiết nội bộ" not in view.message._text.get()


def test_buttons_disabled_while_busy(app):
    view = app.views.show("login")
    view._set_busy(True)
    assert str(view.login_button.cget("state")) == "disabled"
    view._set_busy(False)
    assert str(view.login_button.cget("state")) == "normal"


def test_background_result_is_dropped_when_widget_destroyed(app):
    frame = tkinter.Frame(app)
    received = []
    run_in_background(frame, lambda: 42, received.append, received.append)
    frame.destroy()
    for _ in range(20):
        app.update()
        time.sleep(0.01)
    assert received == []


# ---------------------------------------------------------------- hồ sơ (AUTH-04)
def open_dialog(app):
    register(app)
    pump(app, lambda: app.views.current == "login")
    login(app)
    pump(app, lambda: app.views.current == "main")
    return ProfileDialog(app, app.ctx)


def test_profile_dialog_saves_and_announces_new_name(app):
    dialog = open_dialog(app)
    seen = []
    app.ctx.bus.subscribe(Events.USER_UPDATED, lambda user: seen.append(user.shown_name))
    dialog.display_name.var.set("Tên Mới")
    dialog.email.var.set("moi@example.com")
    dialog._save_profile()
    pump(app, lambda: seen)
    assert seen == ["Tên Mới"]
    assert app.ctx.services.session.current_user.email == "moi@example.com"
    assert "Đã lưu" in dialog.profile_message._text.get()
    dialog.destroy()


def test_profile_dialog_validates_email_and_reports_duplicates(app):
    app.ctx.services.auth.register("binh", "binh@example.com", "matkhau123")
    dialog = open_dialog(app)
    dialog.email.var.set("khong-hop-le")
    dialog._save_profile()
    assert dialog.email.error.get()
    dialog.email.var.set("binh@example.com")
    dialog._save_profile()
    pump(app, lambda: "Email" in dialog.email.error.get())
    dialog.destroy()


def test_profile_dialog_stats_survive_services_not_ready(app):
    dialog = open_dialog(app)  # note/notebook/tag service còn là NotImplementedError
    pump(app, lambda: True)
    for _ in range(30):
        app.update()
        time.sleep(0.005)
    assert dialog._stat_vars["notes"].get() == "—" and dialog._stat_vars["created"].get() == "—"
    dialog.destroy()


def test_profile_dialog_change_password_flow(app):
    dialog = open_dialog(app)
    dialog.old_password.var.set("matkhau123")
    dialog.new_password.var.set("matkhaumoi456")
    dialog.confirm_password.var.set("khong-khop-123")
    dialog._change_password()
    assert dialog.confirm_password.error.get()

    dialog.confirm_password.var.set("matkhaumoi456")
    dialog._change_password()
    pump(app, lambda: "Đã đổi mật khẩu" in dialog.password_message._text.get())
    dialog.destroy()

    auth_actions.logout(app.ctx, app.views)
    view = login(app, password="matkhau123")
    pump(app, lambda: view.message._text.get() != "")
    assert app.views.current == "login"
    view = login(app, password="matkhaumoi456")
    pump(app, lambda: app.views.current == "main")


def test_profile_dialog_wrong_old_password_marks_that_field(app):
    dialog = open_dialog(app)
    dialog.old_password.var.set("sai-mat-khau1")
    dialog.new_password.var.set("matkhaumoi456")
    dialog.confirm_password.var.set("matkhaumoi456")
    dialog._change_password()
    pump(app, lambda: dialog.old_password.error.get() != "")
    assert "hiện tại" in dialog.old_password.error.get()
    dialog.destroy()


def test_profile_dialog_rejects_same_or_weak_new_password_locally(app):
    dialog = open_dialog(app)
    dialog.old_password.var.set("matkhau123")
    dialog.new_password.var.set("ngan1")
    dialog._change_password()
    assert dialog.new_password.error.get()
    dialog.new_password.var.set("matkhau123")
    dialog._change_password()
    assert "khác" in dialog.new_password.error.get()
    dialog.destroy()
