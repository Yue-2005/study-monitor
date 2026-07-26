"""
窗口监测模块。
定时采样活动窗口标题和进程名，窗口变化时记录时长。
"""

import time
import threading
from datetime import datetime

import win32gui
import win32process
import psutil

from logger import add_session


class WindowMonitor:
    """活动窗口监测器。在后台线程中运行。"""

    def __init__(self, sample_interval: float = 2.0):
        """
        Args:
            sample_interval: 采样间隔（秒），默认 2 秒
        """
        self._sample_interval = sample_interval
        self._running = False
        self._thread: threading.Thread | None = None

        # 当前窗口状态
        self._current_process = ""
        self._current_title = ""
        self._current_start: datetime | None = None

        # 回调
        self._on_change_callbacks: list = []

    def on_window_change(self, callback):
        """
        注册窗口变化回调。
        回调签名: callback(process: str, title: str, duration_sec: int)
        duration_sec 是上一个窗口的持续秒数（首次为 0）。
        """
        self._on_change_callbacks.append(callback)

    def start(self) -> None:
        """启动监测线程。"""
        if self._running:
            return
        self._running = True
        self._thread = threading.Thread(target=self._run, daemon=True, name="monitor")
        self._thread.start()

    def stop(self) -> None:
        """停止监测线程。"""
        self._running = False
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=5)

    def get_current(self) -> tuple[str, str]:
        """返回当前 (进程名, 窗口标题)。"""
        return (self._current_process, self._current_title)

    def _run(self) -> None:
        """监测主循环。"""
        while self._running:
            try:
                self._tick()
            except Exception:
                # 静默吞掉异常，保持线程存活
                pass
            time.sleep(self._sample_interval)

    def _tick(self) -> None:
        """单次采样。"""
        hwnd = win32gui.GetForegroundWindow()
        if hwnd == 0:
            return

        title = win32gui.GetWindowText(hwnd)

        # 忽略空标题（部分系统后台窗口）
        if not title.strip():
            return

        # 获取进程名
        _, pid = win32process.GetWindowThreadProcessId(hwnd)
        try:
            process = psutil.Process(pid)
            process_name = process.name()
        except (psutil.NoSuchProcess, psutil.AccessDenied, Exception):
            process_name = f"unknown({pid})"

        # 判断是否变化
        changed = (
            process_name != self._current_process
            or title != self._current_title
        )

        if changed:
            now = datetime.now()
            now_str = now.strftime("%H:%M:%S")

            # 结算上一段
            if self._current_start is not None:
                duration = int((now - self._current_start).total_seconds())
                if duration > 0:
                    add_session(
                        start=self._current_start.strftime("%H:%M:%S"),
                        end=now_str,
                        duration_sec=duration,
                        process=self._current_process,
                        title=self._current_title,
                    )

            # 切到新窗口
            old_process = self._current_process
            old_title = self._current_title
            old_duration = (
                int((now - self._current_start).total_seconds())
                if self._current_start
                else 0
            )

            self._current_process = process_name
            self._current_title = title
            self._current_start = now

            # 通知回调
            for cb in self._on_change_callbacks:
                try:
                    cb(old_process, old_title, old_duration)
                except Exception:
                    pass


# 便捷函数：获取当前活动窗口
def get_active_window() -> tuple[str, str]:
    """
    Returns:
        (进程名, 窗口标题)
    """
    try:
        hwnd = win32gui.GetForegroundWindow()
        if hwnd == 0:
            return ("", "")
        title = win32gui.GetWindowText(hwnd)
        _, pid = win32process.GetWindowThreadProcessId(hwnd)
        process_name = psutil.Process(pid).name()
        return (process_name, title)
    except Exception:
        return ("", "")
