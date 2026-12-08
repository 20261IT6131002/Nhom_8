"""Thao tác xác thực dùng chung ở nhiều nơi (menu của APP-01, hộp thoại hồ sơ...) — chủ sở hữu: TV-02."""

from __future__ import annotations

from .context import UIContext
from .events import Events
from .view_manager import ViewManager


def logout(ctx: UIContext, nav: ViewManager) -> None:
    """Đăng xuất: xoá phiên, báo cho các widget, huỷ mọi view (không để lại ghi chú của người trước) rồi về đăng nhập.

    Menu **Tài khoản → Đăng xuất** (APP-01) chỉ cần gọi hàm này.
    """
    ctx.services.auth.logout()
    ctx.bus.publish(Events.USER_LOGGED_OUT)
    nav.reset()
    ctx.filters.reset()  # bộ lọc sổ tay/thẻ của người trước không áp sang người sau
    nav.show("login")
