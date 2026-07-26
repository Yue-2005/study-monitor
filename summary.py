"""
总结生成模块。
日总结 / 周总结，调 DeepSeek 生成。
"""

from datetime import datetime, timedelta
import json
import os

from logger import (
    LOG_DIR,
    _load_log,
    get_date_sessions,
    get_date_interventions,
    set_daily_summary,
)


# 总结用的系统提示词
SUMMARY_SYSTEM_PROMPT = """你是学习分析助手。根据用户提供的今日原始活动数据，生成一份客观、简短的总结。

要求：
1. 自行根据进程名和窗口标题判断每个进程的学习/娱乐属性，汇总估算学习时长和娱乐时长。
2. 判断标准：IDE、编辑器、终端、文档、课程类 → 学习；游戏、视频、社交、直播 → 娱乐。浏览器（msedge/chrome）需根据标题内容判断。
3. 包含：总活跃时长、学习时长（标注"AI估算"）、娱乐时长（标注"AI估算"）、干预次数、通过率。
4. 指出今日的亮点和待改进的地方，给一个简短建议。
5. 总共 5-8 句话，不要过长。"""


def _aggregate_sessions(sessions: list) -> str:
    """
    按进程聚合 session 数据，生成 AI 可读的摘要文本。

    Returns:
        按进程分组的文本，每行: "进程: xxx, 时长: N分钟, 窗口标题: [标题1, 标题2, ...]"
    """
    from collections import defaultdict

    proc_data: dict[str, dict] = defaultdict(lambda: {"sec": 0, "titles": []})

    for s in sessions:
        proc = s.get("process", "unknown")
        dur = s.get("duration_sec", 0)
        title = s.get("title", "").strip()
        proc_data[proc]["sec"] += dur
        if title and title not in proc_data[proc]["titles"]:
            proc_data[proc]["titles"].append(title)

    lines = []
    for proc, data in sorted(proc_data.items(), key=lambda x: x[1]["sec"], reverse=True):
        mins = round(data["sec"] / 60, 1)
        # 取前5个标题避免 token 过长
        titles_sample = data["titles"][:5]
        titles_str = " | ".join(titles_sample)
        lines.append(f"进程: {proc}, 时长: {mins}分钟, 窗口标题: [{titles_str}]")

    return "\n".join(lines) if lines else "无记录"


def generate_daily_summary(date_str: str | None = None) -> str | None:
    """
    生成日总结。将原始 session 数据发给 AI，由 AI 自行推断学习/娱乐时长。

    Args:
        date_str: 日期字符串，默认今天

    Returns:
        总结文本，失败返回 None
    """
    from ai import call_deepseek

    if date_str is None:
        date_str = datetime.now().strftime("%Y-%m-%d")

    sessions = get_date_sessions(date_str)
    interventions = get_date_interventions(date_str)

    if not sessions and not interventions:
        return f"{date_str}: 无活动记录。"

    total_sec = sum(s.get("duration_sec", 0) for s in sessions)
    total_hours = round(total_sec / 3600, 1)

    total_interventions = len(interventions)
    passed = sum(1 for i in interventions if i.get("verdict") == "passed")
    pass_rate = f"{round(passed / total_interventions * 100)}%" if total_interventions > 0 else "N/A"

    # 按进程聚合的原始数据，让 AI 自己判断
    session_text = _aggregate_sessions(sessions)

    # 构建干预摘要
    intervention_lines = []
    for i in interventions[-10:]:  # 最多10条
        time = i.get("time", "")
        ai_resp = i.get("ai_response", "")[:60]
        user_resp = i.get("user_response", "")[:40]
        verdict = i.get("verdict", "")
        intervention_lines.append(f"- {time} | AI: {ai_resp}... | 用户: {user_resp} | {verdict}")

    intervention_text = "\n".join(intervention_lines) if intervention_lines else "无干预记录"

    user_prompt = f"""日期: {date_str}
总活跃: {total_hours} 小时
干预次数: {total_interventions}
通过率: {pass_rate}

今日各进程活动详情（请自行判断学习/娱乐）:
{session_text}

干预记录:
{intervention_text}"""

    result = call_deepseek(SUMMARY_SYSTEM_PROMPT, user_prompt)
    if result:
        set_daily_summary(result, date_str)
    return result


def generate_weekly_summary() -> str | None:
    """生成过去7天的周总结。将原始 session 数据发给 AI 自行推断。"""
    from ai import call_deepseek

    all_interventions = []
    daily_data = []

    for i in range(7):
        date = (datetime.now() - timedelta(days=i)).strftime("%Y-%m-%d")
        sessions = get_date_sessions(date)
        interventions = get_date_interventions(date)

        if sessions or interventions:
            total_sec = sum(s.get("duration_sec", 0) for s in sessions)
            passed = sum(1 for i in interventions if i.get("verdict") == "passed")
            session_text = _aggregate_sessions(sessions)
            daily_data.append({
                "date": date,
                "total_hours": round(total_sec / 3600, 1),
                "interventions": len(interventions),
                "passed": passed,
                "sessions_text": session_text,
            })
            all_interventions.extend(interventions)

    if not daily_data:
        return "过去7天无活动记录。"

    total_hours_7d = round(sum(d["total_hours"] for d in daily_data), 1)
    total_int = sum(d["interventions"] for d in daily_data)
    total_passed = sum(d["passed"] for d in daily_data)
    pass_rate = f"{round(total_passed / total_int * 100)}%" if total_int > 0 else "N/A"

    daily_blocks = []
    for d in daily_data:
        daily_blocks.append(
            f"--- {d['date']} ---\n"
            f"总活跃: {d['total_hours']}小时, 干预: {d['interventions']}次\n"
            f"进程详情:\n{d['sessions_text']}"
        )

    user_prompt = f"""过去7天总结:
总活跃: {total_hours_7d} 小时
总干预次数: {total_int}
总通过率: {pass_rate}

每日原始数据（请自行判断每天的学习/娱乐时长）:

{chr(10).join(daily_blocks)}"""

    return call_deepseek(SUMMARY_SYSTEM_PROMPT, user_prompt)
