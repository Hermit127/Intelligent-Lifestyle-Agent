# 通用工具 -> Tools

## 📦 核心功能
- 自然语言输入

## 🏗️ 分支架构
``` bash
Tools/
├── api/                  # 对外 HTTP API（如语音转文字路由）
│   └── speech_to_text.py
├── speech_to_text/       # 语音转文字底层工具（调用云厂商）
├── README.md
```