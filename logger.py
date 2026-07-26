"""
日志模块。
记录活动日志（sessions）和 AI 干预日志（interventions）。
按天分文件，JSON 格式。
"""

import json
import os
import sys
from datetime import datetime


def _get_app_dir() -> str:
    """获取应用数据目录。打包后为 exe 所在目录，否则为脚本所在目录。"""
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


# 日志目录
LOG_DIR = os.path.join(_get_app_dir(), "logs")


def _ensure_log_dir() -> None:
    """确保日志目录存在。"""
    os.makedirs(LOG_DIR, exist_ok=True)


def _get_log_path(date_str: str = None) -> str:
    """获取指定日期的日志文件路径。"""
    if date_str is None:
        date_str = datetime.now().strftime("%Y-%m-%d")
    return os.path.join(LOG_DIR, f"{date_str}.json")


def _load_log(date_str: str = None) -> dict:
    """加载指定日期的日志，不存在则返回空结构。"""
    _ensure_log_dir()
    path = _get_log_path(date_str)
    if not os.path.exists(path):
        return {
            "date": date_str or datetime.now().strftime("%Y-%m-%d"),
            "sessions": [],
            "interventions": [],
            "daily_summary": None,
        }
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, Exception):
        return {
            "date": date_str or datetime.now().strftime("%Y-%m-%d"),
            "sessions": [],
            "interventions": [],
            "daily_summary": None,
        }


def _save_log(log: dict) -> None:
    """保存日志到文件。"""
    _ensure_log_dir()
    path = _get_log_path(log["date"])
    with open(path, "w", encoding="utf-8") as f:
        json.dump(log, f, ensure_ascii=False, indent=2)


def add_session(start: str, end: str, duration_sec: int, process: str, title: str) -> None:
    """
    添加一条活动记录。

    Args:
        start: 开始时间 "HH:MM:SS"
        end: 结束时间 "HH:MM:SS"
        duration_sec: 持续秒数
        process: 进程名
        title: 窗口标题
    """
    log = _load_log()
    log["sessions"].append({
        "start": start,
        "end": end,
        "duration_sec": duration_sec,
        "process": process,
        "title": title,
    })
    _save_log(log)


def add_intervention(
    trigger: str,
    context_summary: str,
    ai_response: str,
    user_response: str,
    verdict: str,
    tone: str,
) -> None:
    """
    添加一条 AI 干预记录。

    Args:
        trigger: 触发类型 "timer" / "blacklist"
        context_summary: 触发时上下文摘要
        ai_response: AI 的回复
        user_response: 用户回复（无回复则为空字符串）
        verdict: 判定结果 "passed" / "failed" / "no_reply"
        tone: 使用的语气
    """
    log = _load_log()
    log["interventions"].append({
        "time": datetime.now().strftime("%H:%M:%S"),
        "trigger": trigger,
        "context_summary": context_summary,
        "ai_response": ai_response,
        "user_response": user_response,
        "verdict": verdict,
        "tone": tone,
    })
    _save_log(log)


def set_daily_summary(summary_text: str, date_str: str = None) -> None:
    """写入日总结。"""
    log = _load_log(date_str)
    log["daily_summary"] = summary_text
    _save_log(log)


def get_today_stats() -> dict:
    """
    获取今日统计摘要。

    Returns:
        dict: {
            "total_min": 总活跃分钟数,
            "sessions_count": 会话数,
            "intervention_count": 干预次数,
            "top_apps": [("进程名", 分钟数), ...],  # 前5
            "last_hour_min": 最近1小时活跃分钟数,
            "last_intervention": {"time": "...", "user_response": "..."} or None,
        }
    """
    log = _load_log()
    sessions = log.get("sessions", [])
    interventions = log.get("interventions", [])

    # 计算总时长
    total_sec = sum(s.get("duration_sec", 0) for s in sessions)
    total_min = round(total_sec / 60, 1)

    # 按进程聚合时长
    app_time: dict[str, int] = {}
    for s in sessions:
        proc = s.get("process", "unknown")
        app_time[proc] = app_time.get(proc, 0) + s.get("duration_sec", 0)

    top_apps = sorted(app_time.items(), key=lambda x: x[1], reverse=True)[:5]
    top_apps = [(proc, round(sec / 60, 1)) for proc, sec in top_apps]

    # 最近1小时活跃分钟数 + 各应用时长
    now = datetime.now()
    last_hour_sec = 0
    last_hour_app_sec: dict[str, int] = {}
    for s in sessions:
        try:
            end_time = datetime.strptime(s.get("end", ""), "%H:%M:%S")
            end_dt = now.replace(hour=end_time.hour, minute=end_time.minute, second=end_time.second)
            diff_sec = (now - end_dt).total_seconds()
            if 0 <= diff_sec < 3600:
                dur = s.get("duration_sec", 0)
                last_hour_sec += dur
                proc = s.get("process", "unknown")
                last_hour_app_sec[proc] = last_hour_app_sec.get(proc, 0) + dur
        except (ValueError, Exception):
            pass
    last_hour_min = round(last_hour_sec / 60, 1)
    last_hour_apps = sorted(last_hour_app_sec.items(), key=lambda x: x[1], reverse=True)[:5]
    last_hour_apps = [(proc, round(sec / 60, 1)) for proc, sec in last_hour_apps]

    # 上次干预
    last_intervention = None
    if interventions:
        last = interventions[-1]
        last_intervention = {
            "time": last.get("time", ""),
            "user_response": last.get("user_response", ""),
        }

    return {
        "total_min": total_min,
        "sessions_count": len(sessions),
        "intervention_count": len(interventions),
        "top_apps": top_apps,
        "last_hour_min": last_hour_min,
        "last_hour_apps": last_hour_apps,
        "last_intervention": last_intervention,
    }


def get_date_sessions(date_str: str) -> list:
    """获取指定日期的全部 sessions。"""
    log = _load_log(date_str)
    return log.get("sessions", [])


def get_date_interventions(date_str: str) -> list:
    """获取指定日期的全部 interventions。"""
    log = _load_log(date_str)
    return log.get("interventions", [])
