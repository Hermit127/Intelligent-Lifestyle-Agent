# 测试指南

## 测试环境配置

本项目使用 PostgreSQL 作为测试数据库，以确保测试环境与生产环境一致。

### 前置要求

#### 方法一：使用 Docker（推荐）

```bash
docker-compose -f docker-compose.test.yml up -d --build

docker-compose -f docker-compose.test.yml exec app pytest -v

# （若测试挂了）看错误日志用
# docker-compose -f docker-compose.test.yml logs -f

#清理环境
docker-compose -f docker-compose.test.yml down
```

#### 方法二：使用 Docker Compose 启动测试数据库：

```bash
# 启动测试数据库
docker-compose -f docker-compose.test.yml up -d

# 等待数据库就绪
docker-compose -f docker-compose.test.yml ps

# 运行测试
pytest -v

# 测试完成后停止数据库
docker-compose -f docker-compose.test.yml down
```

#### 方法三：使用本地 PostgreSQL

如果你已经安装了 PostgreSQL，可以手动创建测试数据库：

```bash
# 连接到 PostgreSQL
psql -U postgres

# 创建测试数据库
CREATE DATABASE lifestyle_agent_test;

# 创建用户（如果不存在）
CREATE USER lifestyle_user WITH PASSWORD 'lifestyle_pass';

# 授权
GRANT ALL PRIVILEGES ON DATABASE lifestyle_agent_test TO lifestyle_user;
```

然后设置环境变量：
```bash
# Windows PowerShell
$env:TEST_DATABASE_URL="postgresql+asyncpg://lifestyle_user:lifestyle_pass@localhost:5432/lifestyle_agent_test"

# Linux/Mac
export TEST_DATABASE_URL="postgresql+asyncpg://lifestyle_user:lifestyle_pass@localhost:5432/lifestyle_agent_test"
```

#### 安装 Python 依赖

```bash
pip install -r requirements.txt
```

### 环境变量配置

测试默认使用以下数据库连接：

- **Docker 方式**（默认）：`postgresql+asyncpg://lifestyle_user:lifestyle_pass@localhost:5433/lifestyle_agent_test`
- **本地 PostgreSQL**：`postgresql+asyncpg://lifestyle_user:lifestyle_pass@localhost:5432/lifestyle_agent_test`

如需自定义，可通过环境变量 `TEST_DATABASE_URL` 覆盖。

## 运行测试

### 运行所有测试
```bash
cd backend
pytest -v
```

### 运行特定测试文件
```bash
pytest tests/test_auth.py -v
pytest tests/test_user.py -v
```

### 运行特定测试函数
```bash
pytest tests/test_auth.py::test_register_success -v
```

### 显示测试覆盖率
```bash
pytest --cov=app --cov-report=html
```

### 详细输出（包含 print 语句）
```bash
pytest -v -s
```

## 测试结构

```
tests/
├── __init__.py           # 测试包初始化
├── conftest.py           # pytest 配置和共享 fixtures
├── test_auth.py          # 认证相关测试
├── test_user.py          # 用户相关测试
└── README.md            # 本文档
```

## Fixtures 说明

### test_engine
创建测试数据库引擎，每个测试函数都会创建和销毁所有表。

### test_db
创建测试数据库会话，用于数据库操作。

### client
创建异步 HTTP 测试客户端，用于测试 API 端点。

### test_user
创建一个测试用户，密码为 `password123`。

### auth_token
为测试用户生成 JWT 认证令牌。

### auth_headers
生成包含认证令牌的请求头。

## 测试最佳实践

1. **数据隔离**：每个测试函数都在独立的数据库事务中运行，互不影响。

2. **异步测试**：使用 `async def` 定义异步测试函数，pytest-asyncio 会自动处理。

3. **清理**：测试结束后自动清理数据库，无需手动删除测试数据。

4. **Mock AI 服务**：对于需要调用外部 AI API 的测试，建议使用 mock 避免实际调用。

## 常见问题

### Q: 测试失败提示数据库连接错误
A: 确保 PostgreSQL 服务正在运行，且测试数据库已创建。

### Q: 测试运行很慢
A: 可以考虑使用 pytest-xdist 并行运行测试：
```bash
pip install pytest-xdist
pytest -n auto
```

### Q: 如何调试测试
A: 使用 `pytest --pdb` 在失败时进入调试器，或使用 `breakpoint()` 设置断点。

### Q: 如何在 CI/CD 中运行测试
A: 在 CI/CD 环境中使用以下命令：
```bash
# 启动测试数据库
docker-compose -f docker-compose.test.yml up -d

# 等待数据库就绪
sleep 10

# 运行测试
pytest -v --cov=app

# 清理
docker-compose -f docker-compose.test.yml down -v
```
