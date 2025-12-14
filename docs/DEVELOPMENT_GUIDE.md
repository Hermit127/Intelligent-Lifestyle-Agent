# 开发指南

## 项目结构

```
intelligent-lifestyle-agent/
├── backend/                    # 后端服务（FastAPI）
│   ├── app/
│   │   ├── api/               # API 路由
│   │   │   └── v1/
│   │   │       ├── api.py     # 路由聚合
│   │   │       └── endpoints/ # 各模块端点
│   │   ├── core/              # 核心配置
│   │   │   ├── config.py      # 配置管理
│   │   │   └── security.py    # 安全认证
│   │   ├── db/                # 数据库配置
│   │   │   ├── base.py        # 基类
│   │   │   └── session.py     # 会话管理
│   │   ├── models/            # 数据模型
│   │   │   ├── user.py        # 用户模型
│   │   │   ├── dining.py      # 餐饮模型
│   │   │   └── travel.py      # 旅游模型
│   │   ├── schemas/           # Pydantic Schema
│   │   │   ├── user.py
│   │   │   ├── dining.py
│   │   │   └── travel.py
│   │   ├── services/          # 业务逻辑层
│   │   │   ├── ai_client.py   # AI 客户端
│   │   │   ├── dining_service.py
│   │   │   └── travel_service.py
│   │   └── main.py            # 应用入口
│   ├── requirements.txt
│   ├── Dockerfile
│   └── .env.example
│
├── mobile_app/                 # 移动端应用（Flutter）
│   ├── lib/
│   │   ├── core/              # 核心配置
│   │   │   ├── constants/     # 常量
│   │   │   ├── router/        # 路由
│   │   │   └── theme/         # 主题
│   │   ├── models/            # 数据模型
│   │   ├── providers/         # 状态管理
│   │   ├── screens/           # 页面
│   │   │   ├── auth/          # 认证页面
│   │   │   ├── home/          # 首页
│   │   │   ├── dining/        # 餐饮页面
│   │   │   ├── travel/        # 旅游页面
│   │   │   └── user/          # 用户中心
│   │   ├── services/          # 服务层
│   │   └── main.dart          # 应用入口
│   ├── pubspec.yaml
│   └── .env.example
│
├── docs/                       # 文档
│   ├── API_DOCUMENTATION.md
│   ├── DEPLOYMENT.md
│   └── DEVELOPMENT_GUIDE.md
│
├── docker-compose.yml          # Docker 编排
├── .gitignore
└── README.md
```

## 后端开发

### 添加新的 API 端点

1. **创建数据模型** (`app/models/`)

```python
from sqlalchemy import Column, Integer, String
from app.db.base import Base

class NewModel(Base):
    __tablename__ = "new_table"
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)
```

2. **创建 Pydantic Schema** (`app/schemas/`)

```python
from pydantic import BaseModel

class NewModelCreate(BaseModel):
    name: str

class NewModelResponse(BaseModel):
    id: int
    name: str
    
    class Config:
        from_attributes = True
```

3. **创建 API 端点** (`app/api/v1/endpoints/`)

```python
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.schemas.new_model import NewModelCreate, NewModelResponse

router = APIRouter()

@router.post("/", response_model=NewModelResponse)
async def create_item(
    data: NewModelCreate,
    db: AsyncSession = Depends(get_db)
):
    # 实现逻辑
    pass
```

4. **注册路由** (`app/api/v1/api.py`)

```python
from app.api.v1.endpoints import new_endpoint

api_router.include_router(
    new_endpoint.router, 
    prefix="/new", 
    tags=["新功能"]
)
```

### 添加新的 AI 服务

在 `app/services/ai_client.py` 中添加新的客户端类：

```python
class NewAIClient:
    def __init__(self):
        self.api_key = settings.NEW_AI_API_KEY
    
    async def process(self, data: str) -> str:
        # 实现 AI 调用逻辑
        pass
```

### 数据库迁移

虽然目前使用自动创建表的方式，但在生产环境建议使用 Alembic 进行迁移：

```bash
# 初始化 Alembic
alembic init migrations

# 创建迁移
alembic revision --autogenerate -m "Add new table"

# 应用迁移
alembic upgrade head
```

## 前端开发

### 添加新页面

1. **创建页面组件** (`lib/screens/`)

```dart
import 'package:flutter/material.dart';

class NewScreen extends StatefulWidget {
  const NewScreen({super.key});

  @override
  State<NewScreen> createState() => _NewScreenState();
}

class _NewScreenState extends State<NewScreen> {
  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('新页面')),
      body: const Center(child: Text('内容')),
    );
  }
}
```

2. **添加路由** (`lib/core/router/app_router.dart`)

```dart
GoRoute(
  path: '/new',
  builder: (context, state) => const NewScreen(),
),
```

### 添加新的 Provider

1. **创建 Provider** (`lib/providers/`)

```dart
import 'package:flutter/foundation.dart';

class NewProvider extends ChangeNotifier {
  String _data = '';
  
  String get data => _data;
  
  Future<void> loadData() async {
    // 加载数据逻辑
    _data = 'loaded';
    notifyListeners();
  }
}
```

2. **注册 Provider** (`lib/main.dart`)

```dart
MultiProvider(
  providers: [
    // ...existing providers
    ChangeNotifierProvider(create: (_) => NewProvider()),
  ],
  child: // ...
)
```

### 调用 API

使用 `ApiService` 添加新的 API 方法：

```dart
// lib/services/api_service.dart
Future<Map<String, dynamic>?> newApiCall({
  required String param,
}) async {
  try {
    final response = await _dio.post(
      '/new/endpoint',
      data: {'param': param},
    );
    return response.data;
  } catch (e) {
    debugPrint('API 调用失败: $e');
    return null;
  }
}
```

## 代码规范

### Python (后端)

- 使用 Black 进行代码格式化
- 使用 Flake8 进行代码检查
- 遵循 PEP 8 规范
- 使用类型提示

```bash
# 格式化代码
black .

# 检查代码
flake8 .
```

### Dart (前端)

- 使用 `dart format` 格式化代码
- 使用 `flutter analyze` 检查代码
- 遵循 Effective Dart 规范

```bash
# 格式化代码
dart format .

# 分析代码
flutter analyze
```

## 测试

### 后端测试

使用 pytest 进行测试：

```python
# tests/test_auth.py
import pytest
from httpx import AsyncClient
from app.main import app

@pytest.mark.asyncio
async def test_register():
    async with AsyncClient(app=app, base_url="http://test") as client:
        response = await client.post(
            "/api/v1/auth/register",
            json={
                "username": "testuser",
                "password": "testpass123"
            }
        )
        assert response.status_code == 201
```

运行测试：

```bash
pytest
```

### 前端测试

使用 Flutter 测试框架：

```dart
// test/widget_test.dart
import 'package:flutter_test/flutter_test.dart';

void main() {
  testWidgets('Login screen test', (WidgetTester tester) async {
    await tester.pumpWidget(MyApp());
    
    expect(find.text('登录'), findsOneWidget);
  });
}
```

运行测试：

```bash
flutter test
```

## 调试技巧

### 后端调试

1. **查看日志**：应用会输出详细的调试信息
2. **使用 Swagger UI**：访问 `http://localhost:8000/docs` 测试 API
3. **使用 Python 调试器**：在代码中添加 `breakpoint()` 或使用 IDE 调试功能

### 前端调试

1. **使用 Flutter DevTools**：
```bash
flutter pub global activate devtools
flutter pub global run devtools
```

2. **查看网络请求**：在 `ApiService` 的拦截器中查看请求/响应
3. **使用断点调试**：在 VSCode 或 Android Studio 中设置断点

## 常见问题

### Q: 如何处理跨域问题？

A: 后端已配置 CORS 中间件，开发环境允许所有来源。生产环境需要限制具体域名：

```python
app.add_middleware(
    CORSMiddleware,
    allow_origins=["https://your-domain.com"],
    # ...
)
```

### Q: 如何添加新的环境变量？

A: 
1. 在 `backend/app/core/config.py` 的 `Settings` 类中添加字段
2. 在 `.env` 文件中添加对应的值
3. 在 `.env.example` 中添加示例

### Q: Token 如何刷新？

A: 当前实现中 Token 有效期为 7 天。可以实现刷新机制：
1. 添加 refresh token 逻辑
2. 在 Token 即将过期时自动刷新
3. 在 `ApiService` 拦截器中处理 401 错误

### Q: 如何添加图片上传功能？

A: 
1. 后端添加文件上传端点
2. 使用 `image_picker` 选择图片
3. 转换为 Base64 或使用 multipart/form-data 上传

## 性能优化建议

### 后端

1. **使用数据库连接池**：已在 SQLAlchemy 中配置
2. **添加缓存**：使用 Redis 缓存频繁查询的数据
3. **异步处理**：使用 FastAPI 的异步特性
4. **批量操作**：使用 SQLAlchemy 的批量插入/更新

### 前端

1. **延迟加载**：使用 `FutureBuilder` 和 `ListView.builder`
2. **图片缓存**：使用 `cached_network_image`
3. **状态管理优化**：避免不必要的 `notifyListeners()`
4. **减少重建**：使用 `const` 构造函数

## 贡献指南

1. Fork 项目
2. 创建功能分支 (`git checkout -b feature/AmazingFeature`)
3. 提交更改 (`git commit -m 'Add some AmazingFeature'`)
4. 推送到分支 (`git push origin feature/AmazingFeature`)
5. 开启 Pull Request

## 参考资源

- [FastAPI 文档](https://fastapi.tiangolo.com/)
- [Flutter 文档](https://flutter.dev/docs)
- [SQLAlchemy 文档](https://docs.sqlalchemy.org/)
- [Provider 文档](https://pub.dev/packages/provider)
