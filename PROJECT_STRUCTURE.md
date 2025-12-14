# 项目结构总览

## 📁 完整目录结构

```
Intelligent-Lifestyle-Agent/
├── 📄 README.md                    # 项目主文档
├── 📄 QUICK_START.md               # 快速启动指南
├── 📄 PROJECT_STRUCTURE.md         # 本文件
├── 📄 .gitignore                   # Git 忽略配置
├── 📄 docker-compose.yml           # Docker 编排配置
│
├── 📂 backend/                      # 后端服务（FastAPI + Python）
│   ├── 📄 requirements.txt         # Python 依赖
│   ├── 📄 Dockerfile               # Docker 镜像配置
│   ├── 📄 pytest.ini               # 测试配置
│   ├── 📄 .flake8                  # 代码检查配置
│   ├── 📄 .env.example             # 环境变量示例
│   │
│   ├── 📂 app/                     # 应用主目录
│   │   ├── 📄 __init__.py
│   │   ├── 📄 main.py              # 应用入口
│   │   │
│   │   ├── 📂 core/                # 核心配置
│   │   │   ├── 📄 __init__.py
│   │   │   ├── 📄 config.py        # 配置管理
│   │   │   └── 📄 security.py      # 安全认证（JWT）
│   │   │
│   │   ├── 📂 db/                  # 数据库
│   │   │   ├── 📄 __init__.py
│   │   │   ├── 📄 base.py          # 数据库基类
│   │   │   └── 📄 session.py       # 会话管理
│   │   │
│   │   ├── 📂 models/              # 数据模型（SQLAlchemy）
│   │   │   ├── 📄 __init__.py
│   │   │   ├── 📄 user.py          # 用户模型 + Token记录
│   │   │   ├── 📄 dining.py        # 餐饮模型
│   │   │   └── 📄 travel.py        # 旅游模型
│   │   │
│   │   ├── 📂 schemas/             # 数据验证（Pydantic）
│   │   │   ├── 📄 __init__.py
│   │   │   ├── 📄 user.py          # 用户 Schema
│   │   │   ├── 📄 dining.py        # 餐饮 Schema
│   │   │   └── 📄 travel.py        # 旅游 Schema
│   │   │
│   │   ├── 📂 api/                 # API 路由
│   │   │   ├── 📄 __init__.py
│   │   │   └── 📂 v1/
│   │   │       ├── 📄 __init__.py
│   │   │       ├── 📄 api.py       # 路由聚合
│   │   │       └── 📂 endpoints/
│   │   │           ├── 📄 __init__.py
│   │   │           ├── 📄 auth.py      # 认证接口
│   │   │           ├── 📄 user.py      # 用户接口
│   │   │           ├── 📄 dining.py    # 餐饮接口
│   │   │           └── 📄 travel.py    # 旅游接口
│   │   │
│   │   └── 📂 services/            # 业务逻辑层
│   │       ├── 📄 __init__.py
│   │       ├── 📄 ai_client.py     # AI 客户端（Qwen/DeepSeek/Tavily）
│   │       ├── 📄 dining_service.py # 餐饮服务
│   │       └── 📄 travel_service.py # 旅游服务
│   │
│   └── 📂 scripts/                 # 脚本
│       └── 📄 init.sql             # 数据库初始化
│
├── 📂 mobile_app/                   # 移动端应用（Flutter + Dart）
│   ├── 📄 pubspec.yaml             # Flutter 依赖配置
│   ├── 📄 README.md                # 移动端文档
│   ├── 📄 .env.example             # 环境变量示例
│   │
│   └── 📂 lib/                     # 应用代码
│       ├── 📄 main.dart            # 应用入口
│       │
│       ├── 📂 core/                # 核心配置
│       │   ├── 📂 constants/
│       │   │   └── 📄 api_constants.dart  # API 常量
│       │   ├── 📂 router/
│       │   │   └── 📄 app_router.dart     # 路由配置
│       │   └── 📂 theme/
│       │       └── 📄 app_theme.dart      # 主题配置
│       │
│       ├── 📂 models/              # 数据模型
│       │   ├── 📄 user_profile.dart    # 用户模型
│       │   └── 📄 token_record.dart    # Token 记录模型
│       │
│       ├── 📂 providers/           # 状态管理（Provider）
│       │   ├── 📄 auth_provider.dart   # 认证状态
│       │   ├── 📄 user_provider.dart   # 用户状态
│       │   └── 📄 token_provider.dart  # Token 状态
│       │
│       ├── 📂 services/            # 服务层
│       │   └── 📄 api_service.dart     # API 调用封装
│       │
│       └── 📂 screens/             # 页面
│           ├── 📄 splash_screen.dart   # 启动页
│           ├── 📂 auth/                # 认证页面
│           │   ├── 📄 login_screen.dart
│           │   └── 📄 register_screen.dart
│           ├── 📂 home/                # 首页
│           │   └── 📄 home_screen.dart
│           ├── 📂 dining/              # 餐饮页面
│           │   └── 📄 dining_screen.dart
│           ├── 📂 travel/              # 旅游页面
│           │   └── 📄 travel_screen.dart
│           └── 📂 user/                # 用户中心
│               ├── 📄 user_center_screen.dart
│               └── 📄 profile_edit_screen.dart
│
└── 📂 docs/                         # 项目文档
    ├── 📄 API_DOCUMENTATION.md     # API 接口文档
    ├── 📄 DEPLOYMENT.md            # 部署指南
    └── 📄 DEVELOPMENT_GUIDE.md     # 开发指南
```

## 📊 技术栈详情

### 后端技术栈

| 技术 | 版本 | 用途 |
|------|------|------|
| Python | 3.10+ | 编程语言 |
| FastAPI | 0.109.0 | Web 框架 |
| SQLAlchemy | 2.0.25 | ORM |
| PostgreSQL | 15+ | 数据库 |
| Redis | 7+ | 缓存 |
| Pydantic | 2.5.3 | 数据验证 |
| JWT | - | 身份认证 |
| Uvicorn | 0.27.0 | ASGI 服务器 |
| Docker | - | 容器化 |

### 前端技术栈

| 技术 | 版本 | 用途 |
|------|------|------|
| Flutter | 3.0+ | 跨平台框架 |
| Dart | 3.0+ | 编程语言 |
| Provider | 6.1.1 | 状态管理 |
| Dio | 5.4.0 | HTTP 客户端 |
| Hive | 2.2.3 | 本地数据库 |
| Go Router | 13.0.0 | 路由管理 |
| Image Picker | 1.0.7 | 图片选择 |

### AI 服务

| 服务 | 用途 |
|------|------|
| Qwen-VL-Max | 菜单图片识别（OCR） |
| DeepSeek-V3 | 智能推理、营养分析、行程规划 |
| Tavily AI | 景点信息搜索 |

## 🗄️ 数据库设计

### 核心表结构

**users** - 用户表
- `id` - 主键
- `username` - 用户名（唯一）
- `hashed_password` - 密码哈希
- `token_balance` - Token 余额
- `allergies` - 过敏源（JSON）
- `dietary_preferences` - 饮食偏好（JSON）
- `signin_streak` - 连续签到天数

**token_records** - Token 记录表
- `id` - 主键
- `user_id` - 用户 ID
- `amount` - 变动金额
- `balance_after` - 变动后余额
- `transaction_type` - 交易类型

**menu_analyses** - 菜单分析记录表
- `id` - 主键
- `user_id` - 用户 ID
- `dishes` - 菜品列表（JSON）
- `recommendations` - 推荐菜品（JSON）
- `allergy_warnings` - 过敏警告（JSON）

**travel_plans** - 旅游规划表
- `id` - 主键
- `user_id` - 用户 ID
- `title` - 行程标题
- `destination` - 目的地
- `itinerary` - 详细行程（JSON）

## 🔄 数据流向

### 用户认证流程

```
用户登录
  ↓
Flutter App → POST /api/v1/auth/login → FastAPI
  ↓
验证用户名密码
  ↓
生成 JWT Token
  ↓
返回 Token → 保存到本地 → 后续请求携带 Token
```

### 菜单识别流程

```
用户拍照
  ↓
转换为 Base64
  ↓
Flutter App → POST /api/v1/dining/recognize → FastAPI
  ↓
扣除 10 Tokens
  ↓
调用 Qwen-VL → 识别菜品名称
  ↓
调用 DeepSeek → 分析营养成分
  ↓
检查过敏原 → 生成警告
  ↓
返回结果 → 显示在 App 中
```

### 旅游规划流程

```
用户输入需求
  ↓
Flutter App → POST /api/v1/travel/plan → FastAPI
  ↓
扣除 50 Tokens
  ↓
提取关键信息（目的地、时间、偏好）
  ↓
调用 Tavily → 搜索景点信息
  ↓
调用 DeepSeek → 生成详细行程
  ↓
返回行程表 → 显示在 App 中
```

## 📝 文件说明

### 配置文件

- **docker-compose.yml** - Docker 编排配置，一键启动所有服务
- **requirements.txt** - Python 依赖列表
- **pubspec.yaml** - Flutter 依赖配置
- **.env** - 环境变量（需要自行创建）

### 核心代码文件

**后端核心文件**：
- `app/main.py` - FastAPI 应用入口，路由注册
- `app/core/security.py` - JWT 认证实现
- `app/services/ai_client.py` - AI 服务封装
- `app/api/v1/endpoints/*.py` - API 端点实现

**前端核心文件**：
- `lib/main.dart` - Flutter 应用入口
- `lib/providers/*.dart` - 状态管理
- `lib/services/api_service.dart` - API 调用封装
- `lib/screens/*.dart` - UI 页面

## 🚀 快速定位

想要修改某个功能？快速定位到对应文件：

| 功能 | 后端文件 | 前端文件 |
|------|---------|---------|
| 用户注册 | `backend/app/api/v1/endpoints/auth.py` | `mobile_app/lib/screens/auth/register_screen.dart` |
| 用户登录 | `backend/app/api/v1/endpoints/auth.py` | `mobile_app/lib/screens/auth/login_screen.dart` |
| 菜单识别 | `backend/app/api/v1/endpoints/dining.py` | `mobile_app/lib/screens/dining/dining_screen.dart` |
| 旅游规划 | `backend/app/api/v1/endpoints/travel.py` | `mobile_app/lib/screens/travel/travel_screen.dart` |
| 每日签到 | `backend/app/api/v1/endpoints/user.py` | `mobile_app/lib/screens/user/user_center_screen.dart` |
| AI 调用 | `backend/app/services/ai_client.py` | - |
| 数据模型 | `backend/app/models/*.py` | `mobile_app/lib/models/*.dart` |

## 📈 代码统计

- **后端代码文件**: 25+ 个 Python 文件
- **前端代码文件**: 20+ 个 Dart 文件
- **API 端点**: 11 个核心接口
- **数据模型**: 5 个主要模型
- **页面组件**: 8 个主要页面

## 🎯 下一步

现在您已经了解了整个项目的结构，可以：

1. 📖 阅读 [QUICK_START.md](./QUICK_START.md) 快速启动项目
2. 🔧 查看 [DEVELOPMENT_GUIDE.md](./docs/DEVELOPMENT_GUIDE.md) 学习如何开发
3. 🚀 参考 [DEPLOYMENT.md](./docs/DEPLOYMENT.md) 部署到生产环境
4. 📚 浏览 [API_DOCUMENTATION.md](./docs/API_DOCUMENTATION.md) 了解接口

祝您开发愉快！🎉
