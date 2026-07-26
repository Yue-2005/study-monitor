"""
DeepSeek API 交互模块。
发送 prompt 到 DeepSeek，解析回复。
"""

import json
import requests

from config import load_config, get_tone_prompt

# DeepSeek API 端点
API_URL = "https://api.deepseek.com/v1/chat/completions"
MODEL_NAME = "deepseek-v4-flash"

# 系统提示词模板
SYSTEM_PROMPT_BASE = """你是用户的学习监督助手。根据提供的用户活动信息，质问用户当前在做什么，提醒他集中注意力学习。

回复规则：
1. 不超过两句话。
2. 根据上下文信息提出具体的问题，让用户必须正面回答。
3. {tone_instruction}
4. 在回复末尾另起一行，添加判定标签： **[已通过]** 或 **[未通过]**。如果用户活动看起来合理（如在学习类网站、代码编辑器等），标 [已通过]；如果明显在娱乐，标 [未通过]。"""


def build_intervention_prompt() -> tuple[str, str]:
    """
    构建干预请求的 system prompt 和 user prompt。

    Returns:
        (system_prompt, user_prompt)
    """
    from logger import get_today_stats
    from monitor import get_active_window

    config = load_config()
    tone = config.get("tone", "strict")
    tone_instruction = get_tone_prompt(tone)

    system_prompt = SYSTEM_PROMPT_BASE.format(tone_instruction=tone_instruction)

    # 获取当前窗口信息
    process, title = get_active_window()
    if not process:
        process = "未知"
        title = "无法获取"

    # 获取今日统计
    stats = get_today_stats()

    # 构建 top_apps 字符串
    top_apps_str = ""
    top_apps = stats.get("top_apps", [])
    if top_apps:
        top_apps_str = ", ".join(f"{app}: {mins}分钟" for app, mins in top_apps)

    # 最近1小时各应用
    last_hour_apps_str = ""
    last_hour_apps = stats.get("last_hour_apps", [])
    if last_hour_apps:
        last_hour_apps_str = ", ".join(f"{app}: {mins}分钟" for app, mins in last_hour_apps)

    # 上次干预信息
    last_info = stats.get("last_intervention")
    last_intervention_str = ""
    if last_info and last_info.get("time"):
        last_intervention_str = f"上次干预: {last_info['time']}, 用户回复: '{last_info.get('user_response', '无')}'"

    from datetime import datetime
    now_str = datetime.now().strftime("%H:%M")

    user_prompt = f"""当前时间: {now_str}
活动窗口: "{title}"
进程名: {process}
今日总活跃: {stats.get('total_min', 0)} 分钟
今日已干预: {stats.get('intervention_count', 0)} 次
各应用时长: {top_apps_str if top_apps_str else '暂无数据'}
最近1小时活跃: {stats.get('last_hour_min', 0)} 分钟
最近1小时应用: {last_hour_apps_str if last_hour_apps_str else '暂无数据'}
{last_intervention_str}"""

    return (system_prompt, user_prompt)


def call_deepseek(system_prompt: str, user_prompt: str) -> str | None:
    """
    调用 DeepSeek API。

    Args:
        system_prompt: 系统提示
        user_prompt: 用户提示

    Returns:
        AI 回复文本，失败返回 None
    """
    config = load_config()
    api_key = config.get("deepseek_api_key", "").strip()

    if not api_key:
        return "⚠️ 请先在设置中填写 DeepSeek API Key。"

    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {api_key}",
    }

    payload = {
        "model": MODEL_NAME,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": 0.8,
        "max_tokens": 200,
    }

    try:
        response = requests.post(API_URL, headers=headers, json=payload, timeout=15)
        if response.status_code == 200:
            data = response.json()
            content = data["choices"][0]["message"]["content"]
            return content.strip()
        elif response.status_code == 401:
            return "⚠️ API Key 无效，请检查设置。"
        elif response.status_code == 429:
            return "⚠️ API 请求过于频繁，请稍后再试。"
        else:
            return f"⚠️ API 错误 ({response.status_code}): {response.text[:100]}"
    except requests.exceptions.Timeout:
        return "⚠️ API 请求超时，请检查网络。"
    except requests.exceptions.ConnectionError:
        return "⚠️ 无法连接到 DeepSeek，请检查网络。"
    except Exception as e:
        return f"⚠️ 请求失败: {str(e)[:100]}"


def parse_verdict(ai_response: str) -> str:
    """
    从 AI 回复中解析判定结果。

    Returns:
        "passed" / "failed" / "unknown"
    """
    if "[已通过]" in ai_response:
        return "passed"
    elif "[未通过]" in ai_response:
        return "failed"
    else:
        return "unknown"
