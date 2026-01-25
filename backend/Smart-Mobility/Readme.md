# 智能出行 -> Smart Mobility

## 📦 核心功能
- ✅ 多源信息整合（天气、路线、票务）
- ✅ 可视化行程表生成（扣50 Tokens）

## 🏗️ 分支架构
``` bash
Smart-Mobility/
├── api/                # api
│   ├── __init__.py
│   ├── itinerary.py
│   ├── search.py
├── services/               # 操作服务
│   ├── __init__.py
│   ├── ali_ai_service.py
│   ├── itinerary.py
│   ├── search.py
├── __init__.py
├── .env                    # 环境变量
├── .gitignore              # git忽视
├── db.py                   # 数据库配置
├── main.py                 # 主程序
├── models.py               # 数据模型
├── Readme.md
```

## 🚀 快速开始
### 后端（Flask）
```bash
cd back-end
python -m venv venv
venv\Scripts\activate   # Windows
pip install -r requirements.txt
python main.py
```

## 📖 设计理念