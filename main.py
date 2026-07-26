"""
Study Monitor — 入口文件。
启动窗口监测、触发引擎、系统托盘。
"""

import os
import sys
import threading
import time
import tkinter as tk
from tkinter import messagebox

from monitor import WindowMonitor
from trigger import TriggerEngine
from ai import build_intervention_prompt, call_deepseek, parse_verdict
from ui import show_toast, InterruptDialog, SettingsWindow
from logger import add_intervention
from summary import generate_daily_summary, generate_weekly_summary
from config import load_config
from tray import TrayApp


class StudyMonitorApp:
    """应用主控制器。"""

    def __init__(self):
        self._monitor = WindowMonitor(sample_interval=2.0)
        self._trigger = TriggerEngine()
        self._tray = TrayApp("Study Monitor")

        # 防重入标记：同一时刻只允许一个干预流程在进行
        self._intervention_lock = threading.Lock()

        self._setup_hooks()

    def _setup_hooks(self) -> None:
        """连接各模块之间的回调。"""

        # 窗口变化 → 触发引擎黑名单检查
        self._monitor.on_window_change(
            lambda process, title, duration: self._trigger.on_window_changed(process, title)
        )

        # 触发引擎 → 执行干预
        self._trigger.on_trigger(
            lambda trigger_type, reason: self._handle_trigger(trigger_type, reason)
        )

        # 托盘菜单
        self._tray.set_callback("settings", self._open_settings)
        self._tray.set_callback("toggle_study_mode", self._toggle_study_mode)
        self._tray.set_callback("daily_summary", self._show_daily_summary)
        self._tray.set_callback("weekly_summary", self._show_weekly_summary)
        self._tray.set_callback("quit", self._quit)

    def start(self) -> None:
        """启动应用。"""
        print("[Study Monitor] 启动中...")

        # 检查 API Key
        config = load_config()
        if not config.get("deepseek_api_key", "").strip():
            tk_root = tk.Tk()
            tk_root.withdraw()
            messagebox.showinfo(
                "首次使用",
                "欢迎使用 Study Monitor！\n\n"
                "请先在设置中填写 DeepSeek API Key，然后应用才能正常工作。\n\n"
                "右键点击托盘图标 → 打开设置。"
            )
            tk_root.destroy()

        # 启动监测
        self._monitor.start()
        print("[Study Monitor] 窗口监测已启动")

        # 启动触发引擎
        self._trigger.start()
        print("[Study Monitor] 触发引擎已启动")

        # 处理开机自启
        self._setup_autostart()

        # 启动托盘（阻塞）
        print("[Study Monitor] 托盘已启动，右键图标访问菜单")
        self._tray.start()

    def _handle_trigger(self, trigger_type: str, reason: str) -> None:
        """处理触发事件。"""
        if not self._intervention_lock.acquire(blocking=False):
            # 已有干预在进行中，跳过
            return

        try:
            self._do_intervention(trigger_type, reason)
        except Exception as e:
            print(f"[Study Monitor] 干预出错: {e}")
        finally:
            self._intervention_lock.release()

    def _do_intervention(self, trigger_type: str, reason: str) -> None:
        """执行干预流程。"""
        config = load_config()
        tone = config.get("tone", "strict")
        mode = config.get("interaction_mode", "popup")

        # 1. 构建 prompt 并调 AI
        print(f"[Study Monitor] 触发: {trigger_type} - {reason}")
        system_prompt, user_prompt = build_intervention_prompt()
        ai_response = call_deepseek(system_prompt, user_prompt)

        if ai_response is None:
            print("[Study Monitor] AI 调用失败")
            return

        # 如果 AI 返回的是错误信息（⚠️开头），显示通知
        if ai_response.startswith("⚠️"):
            show_toast("Study Monitor", ai_response)
            add_intervention(
                trigger=trigger_type,
                context_summary=reason,
                ai_response=ai_response,
                user_response="",
                verdict="no_reply",
                tone=tone,
            )
            return

        print(f"[Study Monitor] AI: {ai_response}")

        # 2. 根据模式展示
        user_response = ""
        verdict = "no_reply"

        if mode == "toast":
            # 被动通知
            clean_msg = ai_response.split("\n**[")[0] if "\n**[" in ai_response else ai_response
            show_toast(f"Study Monitor — {trigger_type}触发", clean_msg, duration=10)
            verdict = parse_verdict(ai_response)
            user_response = ""  # 通知模式无回复

        else:
            # 主动打断
            def show_dialog():
                dialog = InterruptDialog(ai_response)
                result, status = dialog.show()
                return result, status

            # tkinter 必须在主线程
            user_response, status = show_dialog()
            verdict = "replied" if status == "replied" else "no_reply"

        # 3. 写日志
        add_intervention(
            trigger=trigger_type,
            context_summary=reason,
            ai_response=ai_response,
            user_response=user_response,
            verdict=verdict,
            tone=tone,
        )

    def _open_settings(self) -> None:
        """打开设置窗口。"""
        def run_settings():
            SettingsWindow().show()
        # 在主线程运行
        threading.Thread(target=run_settings, daemon=True).start()

    def _show_daily_summary(self) -> None:
        """显示今日总结。"""
        def run():
            tk_root = tk.Tk()
            tk_root.withdraw()

            # 先检查是否有日志
            from datetime import datetime
            date_str = datetime.now().strftime("%Y-%m-%d")
            from logger import _get_log_path
            log_path = _get_log_path(date_str)

            if not os.path.exists(log_path):
                messagebox.showinfo("今日总结", "今日暂无活动记录。")
                tk_root.destroy()
                return

            # 生成总结
            summary = generate_daily_summary()
            if summary:
                messagebox.showinfo("今日总结", summary)
            else:
                messagebox.showinfo("今日总结", "生成总结失败，请检查 API Key 和网络。")
            tk_root.destroy()

        threading.Thread(target=run, daemon=True).start()

    def _show_weekly_summary(self) -> None:
        """显示本周总结。"""
        def run():
            tk_root = tk.Tk()
            tk_root.withdraw()

            summary = generate_weekly_summary()
            if summary:
                messagebox.showinfo("本周总结", summary)
            else:
                messagebox.showinfo("本周总结", "生成总结失败，请检查 API Key 和网络。")
            tk_root.destroy()

        threading.Thread(target=run, daemon=True).start()

    def _setup_autostart(self) -> None:
        """处理开机自启设置。在启动文件夹创建/删除快捷方式。"""
        import pythoncom
        from win32com.client import Dispatch

        config = load_config()
        auto_start = config.get("auto_start", False)

        startup_dir = os.path.join(
            os.environ.get("APPDATA", ""),
            r"Microsoft\Windows\Start Menu\Programs\Startup"
        )
        lnk_path = os.path.join(startup_dir, "Study Monitor.lnk")

        # 先清理旧的 bat（兼容之前版本）
        old_bat = os.path.join(startup_dir, "Study Monitor.bat")
        if os.path.exists(old_bat):
            try:
                os.remove(old_bat)
            except Exception:
                pass

        if auto_start:
            try:
                if not os.path.exists(startup_dir):
                    os.makedirs(startup_dir, exist_ok=True)

                # 目标：exe 或 python 脚本
                if getattr(sys, "frozen", False):
                    target = sys.executable
                    args = ""
                else:
                    target = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
                    args = os.path.abspath(__file__)

                pythoncom.CoInitialize()
                shell = Dispatch("WScript.Shell")
                shortcut = shell.CreateShortcut(lnk_path)
                shortcut.TargetPath = target
                shortcut.Arguments = args
                shortcut.WorkingDirectory = os.path.dirname(target)
                shortcut.Description = "Study Monitor"
                shortcut.Save()
                pythoncom.CoUninitialize()
            except Exception:
                pass
        else:
            if os.path.exists(lnk_path):
                try:
                    os.remove(lnk_path)
                except Exception:
                    pass

    def _toggle_study_mode(self) -> None:
        """切换学习模式开关。"""
        from config import load_config, save_config
        config = load_config()
        current = config.get("study_mode", True)
        config["study_mode"] = not current
        save_config(config)

        new_state = "开启" if config["study_mode"] else "关闭"
        print(f"[Study Monitor] 学习模式已{new_state}")
        self._tray.notify("Study Monitor", f"学习模式已{new_state}")
        self._tray.update_menu()

    def _quit(self) -> None:
        """退出应用。"""
        print("[Study Monitor] 正在退出...")
        self._monitor.stop()
        self._trigger.stop()
        self._tray.stop()
        print("[Study Monitor] 已退出")
        os._exit(0)


def main():
    """程序入口。"""
    # 防止重复运行
    app = StudyMonitorApp()
    app.start()


if __name__ == "__main__":
    main()
