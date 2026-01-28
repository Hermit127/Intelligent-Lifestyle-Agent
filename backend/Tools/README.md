# 通用工具 -> Tools

## 📦 核心功能
- 自然语言输入

## 🏗️ 分支架构
``` bash
Tools/
├── api/                  # 对外 HTTP API
│   ├── __pycache__/
│   ├── __init__.py
│   ├── speech_to_text.py # HTTP API接口
├── speech_to_text/       # 语音转文字底层工具（调用云厂商）
│   ├── __pycache__/
│   ├── __init__.py
│   ├── base.py           # 抽象基类和数据结构
│   ├── config.py         # 配置管理
│   ├── xf_provider.py    # 具体实现
├── __init__.py
├── .env
├── .gitignore
├── README.md
├── test_STT.py
```