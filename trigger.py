"""
触发判定模块。
黑名单匹配 + 定时器 + 时段过滤。
"""

import time
import threading
from datetime import datetime, time as dt_time

from config import load_config
from logger import get_today_stats


class TriggerEngine:
    """触发引擎。管理定时器和黑名单匹配。"""

    def __init__(self):
        self._running = False
        self._thread: threading.Thread | None = None

        # 上次定时触发时间
        self._last_timer_trigger: float | None = None

        # 触发冷却（秒），防止同一窗口连续触发
        self._cooldown_until: float = 0
        self._cooldown_sec = 30  # 30 秒冷却

        # 回调
        self._on_trigger_callbacks: list = []

    def on_trigger(self, callback):
        """
        注册触发回调。
        回调签名: callback(trigger_type: str, reason: str)
        trigger_type: "blacklist" / "timer"
        reason: 触发原因描述
        """
        self._on_trigger_callbacks.append(callback)

    def start(self) -> None:
        """启动触发引擎。"""
        if self._running:
            return
        self._running = True
        self._last_timer_trigger = time.time()
        self._thread = threading.Thread(target=self._run, daemon=True, name="trigger")
        self._thread.start()

    def stop(self) -> None:
        """停止触发引擎。"""
        self._running = False
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=5)

    def check_blacklist(self, process: str, title: str) -> tuple[bool, str]:
        """
        检查窗口是否命中黑名单。

        Returns:
            (是否命中, 匹配到的关键词)
        """
        config = load_config()
        blacklist = config.get("blacklist", [])

        for rule in blacklist:
            rule_process = rule.get("process", "")
            keywords = rule.get("keywords", [])

            # 进程名匹配（不区分大小写）
            if rule_process.lower() != process.lower():
                continue

            # 无关键词 → 仅凭进程名立即命中
            if not keywords:
                return (True, process)

            # 关键词匹配
            for kw in keywords:
                if kw.lower() in title.lower():
                    return (True, kw)

        return (False, "")

    def _is_in_schedule(self) -> bool:
        """检查当前是否在生效时段内。"""
        config = load_config()
        if not config.get("schedule_enabled", False):
            return True  # 不启用时段 = 全天生效

        now = datetime.now().time()
        try:
            start = dt_time.fromisoformat(config["schedule_start"])
            end = dt_time.fromisoformat(config["schedule_end"])
        except (ValueError, KeyError):
            return True

        if start <= end:
            return start <= now <= end
        else:
            # 跨日（如 22:00 ~ 02:00）
            return now >= start or now <= end

    def _is_in_cooldown(self) -> bool:
        """检查是否在冷却期内。"""
        return time.time() < self._cooldown_until

    def _set_cooldown(self) -> None:
        """设置冷却期。"""
        self._cooldown_until = time.time() + self._cooldown_sec

    def _fire(self, trigger_type: str, reason: str) -> None:
        """执行触发。"""
        self._set_cooldown()
        for cb in self._on_trigger_callbacks:
            try:
                cb(trigger_type, reason)
            except Exception:
                pass

    def _run(self) -> None:
        """触发主循环，负责定时器逻辑。"""
        while self._running:
            try:
                self._check_timer()
            except Exception:
                pass
            time.sleep(1)  # 每秒检查一次

    def _check_timer(self) -> None:
        """检查定时器是否到期。"""
        config = load_config()
        if not config.get("study_mode", True):
            return

        if not self._is_in_schedule():
            return

        if self._is_in_cooldown():
            return

        config = load_config()
        interval_min = config.get("timer_interval_min", 15)
        interval_sec = interval_min * 60

        now = time.time()
        if self._last_timer_trigger is None:
            self._last_timer_trigger = now
            return

        if now - self._last_timer_trigger >= interval_sec:
            self._last_timer_trigger = now

            # 获取当前状态作为触发原因
            stats = get_today_stats()
            last_hour = stats.get("last_hour_min", 0)
            top_apps = stats.get("top_apps", [])
            top_app_str = ", ".join(f"{app}: {mins}分钟" for app, mins in top_apps[:3]) if top_apps else "无记录"

            reason = f"定时触发 - 最近1小时活跃 {last_hour} 分钟 - 常用应用: {top_app_str}"
            self._fire("timer", reason)

    def on_window_changed(self, process: str, title: str) -> None:
        """
        窗口变化时调用此方法，检查黑名单。

        Args:
            process: 进程名
            title: 窗口标题
        """
        config = load_config()
        if not config.get("study_mode", True):
            return

        if not self._is_in_schedule():
            return

        if self._is_in_cooldown():
            return

        hit, keyword = self.check_blacklist(process, title)
        if hit:
            reason = f"检测到黑名单应用 - 进程: {process}, 标题关键词: {keyword}"
            self._fire("blacklist", reason)
