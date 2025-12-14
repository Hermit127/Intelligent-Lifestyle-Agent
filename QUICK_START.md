# 快速启动指南 🚀

欢迎使用智能生活服务助手！本指南将帮助您快速启动并运行整个项目。

## 📋 准备工作

### 必需工具

- **Python 3.10+** - 后端开发
- **Flutter 3.0+** - 移动端开发
- **Docker & Docker Compose** (推荐) - 容器化部署
- **PostgreSQL 15+** - 数据库
- **Redis 7+** - 缓存

### 获取 API Keys

在开始前，请先获取以下 API Keys：

1. **通义千问 Qwen-VL-Max**: [阿里云 DashScope](https://dashscope.aliyun.com/)
2. **DeepSeek-V3**: [DeepSeek](https://www.deepseek.com/)
3. **Tavily AI Search**: [Tavily](https://tavily.com/)

> 💡 提示：如果暂时没有 API Keys，项目会使用模拟数据，仍可正常运行测试

## 🐳 方式一：Docker 一键启动（推荐）

最简单的启动方式！

### 1. 克隆项目

```bash
git clone <repository-url>
cd Intelligent-Lifestyle-Agent
```

### 2. 配置环境变量

```bash
cd backend
cp .env.example .env
# 编辑 .env 文件，填入您的 API Keys
nano .env
```

### 3. 启动所有服务

```bash
cd ..
docker-compose up -d
```

### 4. 查看服务状态

```bash
docker-compose ps
```

### 5. 访问服务

- **后端 API**: http://localhost:8000
- **API 文档**: http://localhost:8000/docs
- **数据库**: localhost:5432
- **Redis**: localhost:6379

### 6. 查看日志

```bash
docker-compose logs -f backend
```

### 7. 停止服务

```bash
docker-compose down
```

## 💻 方式二：本地开发模式

适合开发调试。

### 后端启动

```bash
# 1. 进入后端目录
cd backend

# 2. 创建虚拟环境
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# 3. 安装依赖
pip install -r requirements.txt

# 4. 配置环境变量
cp .env.example .env
# 编辑 .env 文件

# 5. 启动服务
uvicorn app.main:app --reload

# 🎉 后端运行在 http://localhost:8000
```

### 前端启动

```bash
# 1. 进入前端目录
cd mobile_app

# 2. 安装依赖
flutter pub get

# 3. 配置 API 地址
# 在 lib/core/constants/api_constants.dart 中修改 baseUrl

# 4. 运行应用
flutter run

# 或选择特定设备
flutter devices
flutter run -d <device-id>
```

## 📱 测试流程

### 1. 注册新用户

```bash
curl -X POST "http://localhost:8000/api/v1/auth/register" \
  -H "Content-Type: application/json" \
  -d '{
    "username": "testuser",
    "password": "test123456"
  }'
```

**预期结果**：注册成功，自动获得 500 Tokens

### 2. 用户登录

```bash
curl -X POST "http://localhost:8000/api/v1/auth/login" \
  -H "Content-Type: application/json" \
  -d '{
    "username": "testuser",
    "password": "test123456"
  }'
```

**预期结果**：返回 JWT Token

### 3. 获取用户信息

```bash
curl -X GET "http://localhost:8000/api/v1/user/profile" \
  -H "Authorization: Bearer <your-token>"
```

### 4. 每日签到

```bash
curl -X POST "http://localhost:8000/api/v1/user/signin" \
  -H "Authorization: Bearer <your-token>"
```

**预期结果**：获得 50 Tokens

## 🎯 功能演示

### 智能餐饮助手

1. 在移动端打开"智能餐饮助手"
2. 拍摄或上传菜单图片
3. 选择健康标签（可选）
4. 点击"开始分析"
5. 查看识别结果、推荐菜品和过敏警告

**消耗**: 10 Tokens

### 智能出行助手

1. 在移动端打开"智能出行助手"
2. 输入旅游需求，例如：
   - "帮我规划周末去苏州的亲子游"
   - "下周去成都，想吃美食、看熊猫"
3. 点击"生成行程"
4. 查看详细的日程安排和旅游建议

**消耗**: 50 Tokens

### Token 管理

- **查看余额**：首页顶部显示
- **获取 Tokens**：
  - 新用户注册：+500
  - 每日签到：+50
- **消费记录**：个人中心查看详细记录

## 🔍 访问 API 文档

访问 Swagger UI 查看完整的 API 文档：

http://localhost:8000/docs

或使用 ReDoc：

http://localhost:8000/redoc

## 📚 项目文档

- [完整 README](./README.md) - 项目概述
- [API 文档](./docs/API_DOCUMENTATION.md) - 接口说明
- [部署指南](./docs/DEPLOYMENT.md) - 生产环境部署
- [开发指南](./docs/DEVELOPMENT_GUIDE.md) - 开发规范与技巧

## 🎨 项目特色

### 后端亮点

✅ **FastAPI** - 高性能异步 Web 框架  
✅ **SQLAlchemy** - 异步 ORM  
✅ **JWT 认证** - 安全的用户认证  
✅ **多模态 AI** - 集成视觉识别和大语言模型  
✅ **RESTful API** - 标准化接口设计  
✅ **Docker 支持** - 容器化部署  

### 前端亮点

✅ **Flutter** - 跨平台移动应用  
✅ **Material Design 3** - 现代化 UI  
✅ **Provider** - 简洁的状态管理  
✅ **Go Router** - 声明式路由  
✅ **离线支持** - Hive 本地存储  
✅ **图片识别** - 相机/相册集成  

### AI 能力

✅ **视觉识别** - Qwen-VL-Max 菜单 OCR  
✅ **智能推理** - DeepSeek-V3 营养分析  
✅ **信息检索** - Tavily AI 景点搜索  
✅ **过敏检测** - 自动标记过敏原  
✅ **行程规划** - 智能生成旅游行程  

## ⚙️ 配置说明

### 后端配置 (backend/.env)

```env
# 数据库
DATABASE_URL=postgresql://lifestyle_user:lifestyle_pass@localhost:5432/lifestyle_agent

# JWT
SECRET_KEY=your-super-secret-key-change-this
ACCESS_TOKEN_EXPIRE_MINUTES=10080

# AI 服务
QWEN_API_KEY=your-qwen-api-key
DEEPSEEK_API_KEY=your-deepseek-api-key
TAVILY_API_KEY=your-tavily-api-key

# Token 计费
TOKEN_MENU_RECOGNITION=10
TOKEN_TRAVEL_PLANNING=50
TOKEN_DAILY_SIGNIN=50
TOKEN_NEW_USER_GIFT=500
```

### 前端配置 (mobile_app/lib/core/constants/api_constants.dart)

```dart
static const String baseUrl = 'http://localhost:8000/api/v1';
// 或者使用真实服务器地址
// static const String baseUrl = 'https://your-domain.com/api/v1';
```

## 🐛 常见问题

### Q: Docker 容器无法启动？

```bash
# 查看详细日志
docker-compose logs backend

# 重新构建镜像
docker-compose up -d --build

# 清理并重启
docker-compose down -v
docker-compose up -d
```

### Q: 前端无法连接后端？

1. 检查后端是否正常运行：`curl http://localhost:8000/health`
2. 检查 API 地址是否正确配置
3. 如果使用模拟器，改用 `10.0.2.2:8000`（Android）或电脑 IP

### Q: 数据库连接失败？

1. 确保 PostgreSQL 正在运行
2. 检查 `.env` 中的数据库连接串
3. 创建数据库：`createdb lifestyle_agent`

### Q: Token 不足怎么办？

- 每日签到获取 50 Tokens
- 或直接在数据库中增加余额（测试用）

## 🎓 学习路径

1. **第一步**：使用 Docker 快速启动，熟悉功能
2. **第二步**：查看 API 文档，了解接口
3. **第三步**：阅读开发指南，理解架构
4. **第四步**：开始开发新功能！

## 📞 技术支持

- **问题反馈**: [GitHub Issues](repository-issues-url)
- **功能建议**: [GitHub Discussions](repository-discussions-url)
- **文档贡献**: 欢迎提交 PR

## 🎉 开始你的 AI 之旅！

现在您已经完成了所有设置，可以开始探索这个智能生活服务助手了！

```bash
# 启动后端
cd backend && uvicorn app.main:app --reload

# 启动前端
cd mobile_app && flutter run
```

祝您开发愉快！🚀✨
