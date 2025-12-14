# 智能生活服务助手 - 移动端

基于 Flutter 开发的智能生活服务助手移动应用。

## 功能特性

- ✅ 用户注册/登录
- ✅ 智能餐饮助手（菜单识别、营养分析）
- ✅ 智能出行助手（语音规划、行程生成）
- ✅ Token 计费系统
- ✅ 每日签到
- ✅ 个人档案管理

## 快速开始

### 环境要求

- Flutter SDK >= 3.0.0
- Dart >= 3.0.0

### 安装依赖

```bash
flutter pub get
```

### 配置环境变量

复制 `.env.example` 到 `.env` 并配置后端 API 地址：

```env
API_BASE_URL=http://your-backend-url/api/v1
```

### 运行应用

```bash
# 开发模式
flutter run

# 发布模式
flutter run --release
```

### 构建应用

```bash
# Android
flutter build apk

# iOS
flutter build ios
```

## 项目结构

```
lib/
├── main.dart                 # 应用入口
├── core/                     # 核心配置
│   ├── constants/           # 常量定义
│   ├── router/              # 路由配置
│   └── theme/               # 主题配置
├── models/                   # 数据模型
├── providers/                # 状态管理
├── screens/                  # 页面
│   ├── auth/                # 认证页面
│   ├── home/                # 首页
│   ├── dining/              # 餐饮页面
│   ├── travel/              # 旅游页面
│   └── user/                # 用户中心
└── services/                 # 服务层
```

## 主要依赖

- `provider` - 状态管理
- `dio` - 网络请求
- `hive` - 本地存储
- `go_router` - 路由导航
- `image_picker` - 图片选择
- `speech_to_text` - 语音识别

## 开发说明

### 状态管理

使用 Provider 进行状态管理，主要包括：
- `AuthProvider` - 认证状态
- `UserProvider` - 用户信息
- `TokenProvider` - Token 余额

### API 调用

所有 API 调用统一通过 `ApiService` 进行，自动处理 Token 认证。

### 本地存储

使用 Hive 进行本地数据存储，支持离线查看历史记录。

## 许可证

MIT License
