"""
系统托盘模块。
托盘图标、右键菜单。
"""

import os
import threading
from PIL import Image, ImageDraw

import pystray


def _create_icon_image(size: int = 64) -> Image.Image:
    """生成一个简单的书本图标。"""
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    margin = size // 8
    spine_w = size // 10
    page_w = (size - 2 * margin - spine_w) // 2

    # 左边页面
    draw.rounded_rectangle(
        [margin, margin, margin + page_w, size - margin],
        radius=size // 12,
        fill=(70, 130, 180),  # steel blue
    )
    # 右边页面
    draw.rounded_rectangle(
        [margin + page_w + spine_w, margin, size - margin, size - margin],
        radius=size // 12,
        fill=(100, 160, 210),
    )

    # 书脊阴影
    draw.rectangle(
        [margin + page_w, margin, margin + page_w + spine_w, size - margin],
        fill=(50, 100, 150),
    )

    # 文字 "S"
    text_x = margin + page_w // 2 - size // 12
    text_y = size // 2 - size // 6
    draw.text((text_x, text_y), "S", fill="white")

    return img


class TrayApp:
    """托盘应用管理器。"""

    def __init__(self, app_name: str = "Study Monitor"):
        self._app_name = app_name
        self._tray: pystray.Icon | None = None
        self._running = False

        # 菜单回调
        self._menu_callbacks = {}

    def set_callback(self, name: str, callback):
        """设置菜单项回调。"""
        self._menu_callbacks[name] = callback

    def _build_menu(self):
        """构建右键菜单。"""

        def make_callback(name):
            def _inner(icon, item):
                cb = self._menu_callbacks.get(name)
                if cb:
                    cb()
            return _inner

        from config import load_config
        config = load_config()
        study_mode = config.get("study_mode", True)
        mode_label = "☑ 学习模式 (开启)" if study_mode else "☐ 学习模式 (关闭)"

        menu_items = [
            pystray.MenuItem("打开设置", make_callback("settings"), default=True),
            pystray.MenuItem(mode_label, make_callback("toggle_study_mode")),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("今日总结", make_callback("daily_summary")),
            pystray.MenuItem("本周总结", make_callback("weekly_summary")),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("退出", make_callback("quit")),
        ]

        return pystray.Menu(*menu_items)

    def start(self) -> None:
        """启动托盘。阻塞当前线程。"""
        icon = _create_icon_image()

        self._tray = pystray.Icon(
            name=self._app_name,
            icon=icon,
            title=self._app_name,
            menu=self._build_menu(),
        )

        self._running = True
        self._tray.run()

    def stop(self) -> None:
        """停止托盘。"""
        self._running = False
        if self._tray:
            self._tray.stop()

    def update_menu(self) -> None:
        """刷新托盘菜单（学习模式切换后调用）。"""
        if self._tray:
            self._tray.menu = self._build_menu()

    def notify(self, title: str, message: str) -> None:
        """发送托盘气泡通知。"""
        if self._tray:
            try:
                self._tray.notify(title=title, message=message)
            except Exception:
                pass
