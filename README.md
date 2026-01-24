# 智能生活服务助手 (Intelligent Lifestyle Agent)

> 基于多模态AI的智能餐饮与旅游规划助手

## 📋 项目概述

本项目是一款基于多模态大模型的移动端应用，通过前沿的视觉识别和语音交互技术，为用户提供：
- **智能餐饮助手**：菜单识别、营养分析、过敏原检测、个性化推荐
- **智能出行助手**：语音规划、行程生成、多源信息整合

## 🏗️ 项目架构

```
intelligent-lifestyle-agent/
├── backend/              # 后端服务（FastAPI）
├── mobile_app/           # 移动端应用（Flutter）
├── docs/                 # 项目文档
├── scripts/              # 部署脚本
└── docker-compose.yml    # 容器编排
```

## 🛠️ 技术栈

### 后端
- **框架**: FastAPI (Python 3.10+)
- **数据库**: PostgreSQL
- **缓存**: Redis
- **认证**: OAuth2 + JWT
- **AI服务**: 
  - Qwen-VL-Max（视觉识别）
  - DeepSeek-V3（逻辑推理）
  - Tavily AI（搜索工具）

### 前端
- **框架**: Flutter (Dart)
- **本地存储**: Hive
- **网络请求**: Dio
- **状态管理**: Provider

## 🧪 测试

### 快速健康检查

检查后端服务是否正常运行：

```bash
python quick_health_check.py
```

### 完整API测试

运行全面的后端功能测试：

```bash
# 确保后端服务已启动
cd backend
uvicorn app.main:app --reload

# 在另一个终端运行测试
python test_backend_api.py
```

测试覆盖：
- ✅ 认证功能（注册、登录）
- ✅ 用户中心（档案、Token、签到、统计）
- ✅ 智能餐饮（菜单识别、学习模式）
- ✅ 智能出行（行程规划、学习模式、天气功能）
- ✅ 模板管理（保存、应用、列表）

详细说明请查看 [TEST_GUIDE.md](./TEST_GUIDE.md)

## 🚀 快速开始

### 后端启动

```bash
cd backend
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

### 前端启动

```bash
cd mobile_app
flutter pub get
flutter run
```

### Docker 启动（推荐）

```bash
docker-compose up -d
```

## 📦 核心功能

### 1. 智能餐饮助手
- ✅ 菜单OCR识别（扣10 Tokens）
- ✅ 过敏原自动检测与警报
- ✅ 个性化菜品推荐
- ✅ 热量估算

### 2. 智能出行助手
- ✅ 自然语音输入解析
- ✅ 多源信息整合（天气、路线、票务）
- ✅ 可视化行程表生成（扣50 Tokens）

### 3. 用户系统
- ✅ 注册/登录（JWT认证）
- ✅ 个人档案管理（健康偏好、过敏源）
- ✅ Token计费系统
- ✅ 每日签到回血机制

## 🔐 环境变量配置

复制 `backend/.env.example` 到 `backend/.env` 并配置：

```env
# Database
DATABASE_URL=postgresql://user:password@localhost:5432/lifestyle_agent

# JWT
SECRET_KEY=your-secret-key-here
ALGORITHM=HS256

# AI Services
QWEN_API_KEY=your-qwen-api-key
DEEPSEEK_API_KEY=your-deepseek-api-key
TAVILY_API_KEY=your-tavily-api-key

# Redis
REDIS_URL=redis://localhost:6379
```

## 📚 API 文档

启动后端服务后访问：
- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

## 🧪 测试

```bash
# 后端测试
cd backend
pytest

# 前端测试
cd mobile_app
flutter test
```

## 📝 开发进度

- [x] 项目框架搭建
- [ ] 用户认证模块
- [ ] 智能餐饮模块
- [ ] 智能出行模块
- [ ] Token计费系统
- [ ] 移动端UI实现

## 👥 贡献指南

欢迎提交Issue和Pull Request！

## 📄 许可证

MIT License

---

**版本**: v1.0  
**最后更新**: 2025-12-14
