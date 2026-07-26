# Study Monitor

Windows 托盘应用。监测活动窗口，游戏进程或定时触发时调 DeepSeek 弹窗质问你在干嘛。记录全天活动日志，AI 生成日/周总结。

## 功能

- **窗口监测**：每 2 秒采样活动窗口，记录进程名 + 窗口标题 + 使用时长
- **游戏黑名单**：检测到游戏进程立刻弹窗（默认含 30+ 主流游戏）
- **定时提醒**：每 N 分钟弹窗一次，防止长时间娱乐
- **AI 干预**：弹窗 + DeepSeek 生成质问消息，锁定键盘直到回复
- **学习模式开关**：关闭时只记录日志不弹窗，开启时完整干预
- **日/周总结**：AI 根据原始进程数据自行推断学习/娱乐分布
- **系统托盘**：后台运行，右键菜单操作

## 快速开始

### 方式一：直接运行

```bash
pip install -r requirements.txt
python main.py
```

### 方式二：打包为 exe

```bash
pip install pyinstaller
build.bat
# exe 在 dist/Study Monitor.exe
```

### 首次使用

1. 注册 [DeepSeek](https://platform.deepseek.com) 获取 API Key
2. 右键托盘 → 打开设置 → 填入 API Key
3. 勾选"学习模式"启用弹窗干预

## 配置说明

| 配置项 | 说明 | 默认值 |
|--------|------|--------|
| `deepseek_api_key` | DeepSeek API Key | 空 |
| `blacklist` | 进程黑名单，`keywords` 为空则仅匹配进程名 | 30+ 游戏进程 |
| `timer_interval_min` | 定时器间隔（分钟） | 15 |
| `interaction_mode` | `popup` 强制回复 / `toast` 被动通知 | popup |
| `tone` | AI 语气：`strict` / `gentle` / `humorous` | strict |
| `study_mode` | 学习模式开关 | true |
| `auto_start` | 开机自启 | false |
| `schedule_enabled` | 时段限制开关 | false |

## 黑名单规则

```json
{
  "process": "steam.exe",
  "keywords": []            // 空 = 仅凭进程名触发
},
{
  "process": "msedge.exe",
  "keywords": ["哔哩哔哩"]  // 进程名 + 标题关键词同时匹配
}
```

## 项目结构

```
Study monitor/
├── main.py          # 入口，应用主控制器
├── monitor.py       # 窗口监测（win32gui + psutil）
├── trigger.py       # 触发引擎（黑名单 + 定时器 + 时段）
├── ai.py            # DeepSeek API 交互
├── ui.py            # 打断弹窗 + 设置页面
├── logger.py        # JSON 日志读写
├── config.py        # 配置管理
├── summary.py       # AI 日/周总结
├── tray.py          # 系统托盘
├── config.example.json  # 配置模板（不含 API Key）
├── requirements.txt
├── build.bat        # PyInstaller 打包脚本
└── logs/            # 日志目录（按天分文件）
```

## Token 消耗

| 场景 | 每次 tokens | 频率 |
|------|------------|------|
| 干预弹窗 | ~380 | 定时 + 黑名单触发 |
| 日总结 | ~2400 | 每天 1 次 |
| 周总结 | ~8500 | 每周 1 次 |

模型 `deepseek-chat`，日均 ~1.5万 tokens，约 ¥0.02/天。
