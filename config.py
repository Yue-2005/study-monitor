"""
配置管理模块。
管理 config.json 的读写、默认值、验证。
支持 PyInstaller 打包：exe 同目录读写 config.json。
"""

import json
import os
import sys


def _get_app_dir() -> str:
    """获取应用数据目录。打包后为 exe 所在目录，否则为脚本所在目录。"""
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


CONFIG_DIR = _get_app_dir()
CONFIG_PATH = os.path.join(CONFIG_DIR, "config.json")

DEFAULT_CONFIG = {
    "blacklist": [
        {"process": "steam.exe", "keywords": []},
        {"process": "epicgameslauncher.exe", "keywords": []},
        {"process": "leagueclient.exe", "keywords": []},
        {"process": "league of legends.exe", "keywords": []},
        {"process": "valorant.exe", "keywords": []},
        {"process": "VALORANT-Win64-Shipping.exe", "keywords": []},
        {"process": "VALORANT.exe", "keywords": []},
        {"process": "cs2.exe", "keywords": []},
        {"process": "gta5.exe", "keywords": []},
        {"process": "minecraft.exe", "keywords": []},
        {"process": "yuanshen.exe", "keywords": []},
        {"process": "starrail.exe", "keywords": []},
        {"process": "genshinimpact.exe", "keywords": []},
        {"process": "honkai.exe", "keywords": []},
        {"process": "overwatch.exe", "keywords": []},
        {"process": "pubg.exe", "keywords": []},
        {"process": "tslgame.exe", "keywords": []},
        {"process": "dota2.exe", "keywords": []},
        {"process": "wow.exe", "keywords": []},
        {"process": "eldenring.exe", "keywords": []},
        {"process": "sekiro.exe", "keywords": []},
        {"process": "cyberpunk2077.exe", "keywords": []},
        {"process": "civilizationvi.exe", "keywords": []},
        {"process": "wuthering waves.exe", "keywords": []},
        {"process": "r5apex.exe", "keywords": []},
        {"process": "rocketleague.exe", "keywords": []},
        {"process": "stardew valley.exe", "keywords": []},
        {"process": "terraria.exe", "keywords": []},
        {"process": "lolclient.exe", "keywords": []},
        {"process": "rainbowsix.exe", "keywords": []},
    ],
    "schedule_enabled": False,
    "schedule_start": "08:00",
    "schedule_end": "22:00",
    "timer_interval_min": 15,
    "interaction_mode": "popup",
    "tone": "strict",
    "deepseek_api_key": "",
    "auto_start": False,
    "study_mode": True,
}

# 语气对应的系统提示词后缀
TONE_PROMPTS = {
    "strict": "态度严肃直接。使用质问语气，不客套，直击要害。",
    "gentle": "友善提醒，以关心和鼓励为主。用'你'而不是'您'，语气温暖但不啰嗦。",
    "humorous": "用调侃和幽默的方式戳穿摸鱼行为。可以开玩笑，但不要刻薄。",
}


def load_config() -> dict:
    """加载配置文件，不存在则创建默认。"""
    if not os.path.exists(CONFIG_PATH):
        save_config(DEFAULT_CONFIG)
        return DEFAULT_CONFIG.copy()

    try:
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            config = json.load(f)
    except (json.JSONDecodeError, Exception):
        config = DEFAULT_CONFIG.copy()

    # 补全缺失的键
    for key, value in DEFAULT_CONFIG.items():
        if key not in config:
            config[key] = value

    return config


def save_config(config: dict) -> None:
    """保存配置到文件。"""
    with open(CONFIG_PATH, "w", encoding="utf-8") as f:
        json.dump(config, f, ensure_ascii=False, indent=2)


def get_tone_prompt(tone: str) -> str:
    """获取对应语气的提示词片段。"""
    return TONE_PROMPTS.get(tone, TONE_PROMPTS["strict"])
