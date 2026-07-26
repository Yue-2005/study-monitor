"""
交互界面模块。
被动通知（Windows Toast）和主动打断（弹窗对话框）。
"""

import threading
import tkinter as tk
from tkinter import ttk

from config import load_config


def show_toast(title: str, message: str, duration: int = 8) -> None:
    """
    显示 Windows Toast 通知（被动模式）。

    Args:
        title: 通知标题
        message: 通知内容
        duration: 显示时长（秒）
    """
    try:
        from plyer import notification
        notification.notify(
            title=title,
            message=message,
            timeout=duration,
            app_name="Study Monitor",
        )
    except Exception:
        # plyer 通知失败时，用 tkinter 弹一个小窗作为降级
        _fallback_notify(title, message)


def _fallback_notify(title: str, message: str) -> None:
    """降级通知（tkinter 小窗）。"""
    import tkinter.messagebox as mb
    # 必须在主线程，这里简化处理
    try:
        root = tk.Tk()
        root.withdraw()
        mb.showinfo(title, message)
        root.destroy()
    except Exception:
        pass


class InterruptDialog:
    """
    主动打断弹窗。强制用户回复，不回复不消失。
    返回用户输入的内容和判定结果。
    """

    def __init__(self, ai_message: str):
        self.ai_message = ai_message
        self.user_input: str | None = None
        self._closed = False

    def show(self) -> tuple[str, str]:
        """
        显示弹窗并等待用户回复。

        Returns:
            (user_response: str, verdict: str)
            verdict: "replied" / "closed"（关闭窗口视为跳过）
        """
        self._run_dialog()
        if self.user_input is not None and self.user_input.strip():
            return (self.user_input.strip(), "replied")
        else:
            return ("", "closed")

    def _run_dialog(self) -> None:
        """在主线程运行对话框（阻塞）。"""
        root = tk.Tk()
        root.title("Study Monitor — 监督提醒")
        root.resizable(False, False)

        # 窗口居中
        window_width = 520
        window_height = 320
        screen_width = root.winfo_screenwidth()
        screen_height = root.winfo_screenheight()
        x = (screen_width // 2) - (window_width // 2)
        y = (screen_height // 2) - (window_height // 2)
        root.geometry(f"{window_width}x{window_height}+{x}+{y}")

        # 置顶
        root.attributes("-topmost", True)
        root.lift()
        root.focus_force()

        # 样式
        style = ttk.Style(root)
        style.theme_use("clam")

        main_frame = ttk.Frame(root, padding=20)
        main_frame.pack(fill="both", expand=True)

        # AI 消息
        msg_label = ttk.Label(
            main_frame,
            text=self.ai_message,
            wraplength=460,
            font=("Microsoft YaHei UI", 11),
            justify="left",
        )
        msg_label.pack(fill="x", pady=(0, 15))

        # 输入框
        input_frame = ttk.Frame(main_frame)
        input_frame.pack(fill="x")

        ttk.Label(input_frame, text="你的回复:", font=("Microsoft YaHei UI", 9)).pack(anchor="w")
        text_var = tk.StringVar()
        entry = ttk.Entry(input_frame, textvariable=text_var, font=("Microsoft YaHei UI", 10), width=50)
        entry.pack(fill="x", pady=(5, 15))

        # 按钮
        btn_frame = ttk.Frame(main_frame)
        btn_frame.pack(fill="x")

        def on_submit():
            self.user_input = text_var.get()
            root.destroy()

        def on_skip():
            self.user_input = ""
            root.destroy()

        submit_btn = ttk.Button(btn_frame, text="回复", command=on_submit, default="active")
        submit_btn.pack(side="left", padx=(0, 10))

        skip_btn = ttk.Button(btn_frame, text="跳过", command=on_skip)
        skip_btn.pack(side="left")

        # 绑定回车键
        root.bind("<Return>", lambda e: on_submit())
        root.bind("<Escape>", lambda e: on_skip())

        # 设置焦点
        entry.focus_set()

        # 防止直接关闭窗口
        root.protocol("WM_DELETE_WINDOW", on_skip)

        root.mainloop()


class SettingsWindow:
    """设置页面。"""

    def __init__(self, on_save_callback=None):
        """
        Args:
            on_save_callback: 保存后回调
        """
        self._on_save = on_save_callback
        self._config = load_config()

    def show(self) -> None:
        """显示设置窗口（非阻塞）。"""
        root = tk.Tk()
        root.title("Study Monitor — 设置")
        root.resizable(False, False)

        window_width = 550
        window_height = 600
        screen_width = root.winfo_screenwidth()
        screen_height = root.winfo_screenheight()
        x = (screen_width // 2) - (window_width // 2)
        y = (screen_height // 2) - (window_height // 2)
        root.geometry(f"{window_width}x{window_height}+{x}+{y}")
        root.lift()
        root.focus_force()

        style = ttk.Style(root)
        style.theme_use("clam")

        # 滚动区域
        canvas = tk.Canvas(root, width=window_width - 10, height=window_height - 10)
        scrollbar = ttk.Scrollbar(root, orient="vertical", command=canvas.yview)
        scroll_frame = ttk.Frame(canvas)

        scroll_frame.bind(
            "<Configure>",
            lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
        )
        canvas.create_window((0, 0), window=scroll_frame, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)

        # 鼠标滚轮绑定
        def _on_mousewheel(event):
            canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
        canvas.bind_all("<MouseWheel>", _on_mousewheel)
        root.bind("<Destroy>", lambda e: canvas.unbind_all("<MouseWheel>"))

        # ---- API Key ----
        ttk.Label(scroll_frame, text="DeepSeek API Key", font=("Microsoft YaHei UI", 10, "bold")).pack(anchor="w", pady=(15, 5))
        api_frame = ttk.Frame(scroll_frame)
        api_frame.pack(fill="x")
        api_var = tk.StringVar(value=self._config.get("deepseek_api_key", ""))
        api_entry = ttk.Entry(api_frame, textvariable=api_var, font=("Microsoft YaHei UI", 9), show="*", width=55)
        api_entry.pack(side="left", fill="x", expand=True)
        show_key_var = tk.BooleanVar(value=False)

        def toggle_key_visibility():
            api_entry.config(show="" if show_key_var.get() else "*")

        ttk.Checkbutton(api_frame, text="显示", variable=show_key_var, command=toggle_key_visibility).pack(side="left", padx=(5, 0))

        # ---- 黑名单 ----
        ttk.Label(scroll_frame, text="黑名单规则", font=("Microsoft YaHei UI", 10, "bold")).pack(anchor="w", pady=(20, 5))

        blacklist_frame = ttk.Frame(scroll_frame)
        blacklist_frame.pack(fill="x")

        # 黑名单列表
        listbox_frame = ttk.Frame(blacklist_frame)
        listbox_frame.pack(fill="x")
        listbox = tk.Listbox(listbox_frame, height=5, font=("Microsoft YaHei UI", 9))
        listbox.pack(side="left", fill="x", expand=True)
        list_scrollbar = ttk.Scrollbar(listbox_frame, orient="vertical", command=listbox.yview)
        listbox.configure(yscrollcommand=list_scrollbar.set)
        list_scrollbar.pack(side="right", fill="y")

        # 添加新规则
        add_frame = ttk.Frame(scroll_frame)
        add_frame.pack(fill="x", pady=(5, 0))

        ttk.Label(add_frame, text="进程:").pack(side="left")
        proc_var = tk.StringVar(value="msedge.exe")
        proc_combo = ttk.Combobox(
            add_frame, textvariable=proc_var, width=15,
            values=["msedge.exe", "chrome.exe", "firefox.exe", "brave.exe"]
        )
        proc_combo.pack(side="left", padx=(3, 10))

        ttk.Label(add_frame, text="关键词:").pack(side="left")
        kw_var = tk.StringVar()
        kw_entry = ttk.Entry(add_frame, textvariable=kw_var, width=20, font=("Microsoft YaHei UI", 9))
        kw_entry.pack(side="left", padx=(3, 5))

        def add_rule():
            proc = proc_var.get().strip()
            kw = kw_var.get().strip()
            if not proc or not kw:
                return

            rule_text = f"{proc}: {kw}"
            # 检查是否已存在
            existing = listbox.get(0, tk.END)
            if rule_text in existing:
                return

            listbox.insert(tk.END, rule_text)
            kw_var.set("")

        ttk.Button(add_frame, text="添加", command=add_rule).pack(side="left", padx=(5, 0))

        def delete_rule():
            sel = listbox.curselection()
            if sel:
                listbox.delete(sel[0])

        ttk.Button(add_frame, text="删除选中", command=delete_rule).pack(side="left", padx=(5, 0))

        # 从配置加载已有规则
        for rule in self._config.get("blacklist", []):
            proc = rule.get("process", "")
            for kw in rule.get("keywords", []):
                listbox.insert(tk.END, f"{proc}: {kw}")

        # ---- 定时间隔 ----
        ttk.Label(scroll_frame, text="定时器", font=("Microsoft YaHei UI", 10, "bold")).pack(anchor="w", pady=(20, 5))
        timer_frame = ttk.Frame(scroll_frame)
        timer_frame.pack(fill="x")
        ttk.Label(timer_frame, text="定时间隔（分钟）:").pack(side="left")
        timer_var = tk.StringVar(value=str(self._config.get("timer_interval_min", 15)))
        ttk.Spinbox(timer_frame, textvariable=timer_var, from_=1, to=120, width=5).pack(side="left", padx=(5, 0))

        # ---- 时段 ----
        ttk.Label(scroll_frame, text="时段限制", font=("Microsoft YaHei UI", 10, "bold")).pack(anchor="w", pady=(20, 5))
        schedule_frame = ttk.Frame(scroll_frame)
        schedule_frame.pack(fill="x")
        schedule_var = tk.BooleanVar(value=self._config.get("schedule_enabled", False))
        ttk.Checkbutton(schedule_frame, text="启用", variable=schedule_var).pack(side="left")

        ttk.Label(schedule_frame, text="从").pack(side="left", padx=(10, 5))
        start_var = tk.StringVar(value=self._config.get("schedule_start", "08:00"))
        ttk.Entry(schedule_frame, textvariable=start_var, width=7).pack(side="left")

        ttk.Label(schedule_frame, text="到").pack(side="left", padx=(5, 5))
        end_var = tk.StringVar(value=self._config.get("schedule_end", "22:00"))
        ttk.Entry(schedule_frame, textvariable=end_var, width=7).pack(side="left")

        # ---- 交互模式 ----
        ttk.Label(scroll_frame, text="交互模式", font=("Microsoft YaHei UI", 10, "bold")).pack(anchor="w", pady=(20, 5))
        mode_frame = ttk.Frame(scroll_frame)
        mode_frame.pack(fill="x")
        mode_var = tk.StringVar(value=self._config.get("interaction_mode", "popup"))
        ttk.Radiobutton(mode_frame, text="主动打断（弹窗要求回复）", variable=mode_var, value="popup").pack(anchor="w")
        ttk.Radiobutton(mode_frame, text="被动通知（仅桌面提醒）", variable=mode_var, value="toast").pack(anchor="w")

        # ---- 语气 ----
        ttk.Label(scroll_frame, text="语气风格", font=("Microsoft YaHei UI", 10, "bold")).pack(anchor="w", pady=(20, 5))
        tone_frame = ttk.Frame(scroll_frame)
        tone_frame.pack(fill="x")
        tone_var = tk.StringVar(value=self._config.get("tone", "strict"))
        ttk.Radiobutton(tone_frame, text="严厉", variable=tone_var, value="strict").pack(anchor="w")
        ttk.Radiobutton(tone_frame, text="温和", variable=tone_var, value="gentle").pack(anchor="w")
        ttk.Radiobutton(tone_frame, text="幽默", variable=tone_var, value="humorous").pack(anchor="w")

        # ---- 开机自启 & 学习模式 ----
        ttk.Label(scroll_frame, text="其他", font=("Microsoft YaHei UI", 10, "bold")).pack(anchor="w", pady=(20, 5))
        autostart_var = tk.BooleanVar(value=self._config.get("auto_start", False))
        ttk.Checkbutton(scroll_frame, text="开机自启", variable=autostart_var).pack(anchor="w")
        study_mode_var = tk.BooleanVar(value=self._config.get("study_mode", True))
        ttk.Checkbutton(scroll_frame, text="学习模式（开启时触发弹窗干预）", variable=study_mode_var).pack(anchor="w")

        # ---- 按钮 ----
        btn_frame = ttk.Frame(scroll_frame)
        btn_frame.pack(fill="x", pady=(25, 15))

        def save_settings():
            # 收集黑名单
            raw_rules = list(listbox.get(0, tk.END))
            blacklist_dict: dict[str, list] = {}
            for rule_text in raw_rules:
                if ": " not in rule_text:
                    continue
                proc, kw = rule_text.split(": ", 1)
                if proc not in blacklist_dict:
                    blacklist_dict[proc] = []
                if kw not in blacklist_dict[proc]:
                    blacklist_dict[proc].append(kw)

            blacklist = [{"process": p, "keywords": kws} for p, kws in blacklist_dict.items()]

            new_config = {
                "deepseek_api_key": api_var.get().strip(),
                "blacklist": blacklist,
                "timer_interval_min": int(timer_var.get()),
                "schedule_enabled": schedule_var.get(),
                "schedule_start": start_var.get().strip(),
                "schedule_end": end_var.get().strip(),
                "interaction_mode": mode_var.get(),
                "tone": tone_var.get(),
                "auto_start": autostart_var.get(),
                "study_mode": study_mode_var.get(),
            }

            from config import save_config
            save_config(new_config)

            if self._on_save:
                self._on_save()

            root.destroy()

        def cancel():
            root.destroy()

        ttk.Button(btn_frame, text="保存", command=save_settings).pack(side="left", padx=(0, 10))
        ttk.Button(btn_frame, text="取消", command=cancel).pack(side="left")

        # 打包
        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        root.mainloop()
