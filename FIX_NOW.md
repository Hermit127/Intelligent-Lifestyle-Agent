# 🚨 立即修复 - 后端依赖问题

## 当前状态
✅ `asyncpg` 已安装（版本 0.31.0）  
❌ `jose` 模块缺失 - 后端无法启动

## 🎯 快速修复（2分钟）

在终端1（后端目录）执行以下命令：

### 方法1：一键安装所有依赖（推荐）

```bash
cd /Users/Zhuanz/Projects/Intelligent-Lifestyle-Agent/backend

# 使用conda安装核心依赖
conda install -y -c conda-forge python-jose passlib bcrypt

# 使用pip安装其他依赖
pip install --trusted-host pypi.org --trusted-host files.pythonhosted.org \
    pydantic-settings email-validator python-multipart aiohttp \
    openai anthropic python-dotenv pillow loguru pytest \
    pytest-asyncio aiosqlite alembic psycopg2-binary hiredis
```

### 方法2：只修复当前错误（最快）

```bash
conda install -y -c conda-forge python-jose
```

然后重新启动后端：
```bash
uvicorn app.main:app --reload
```

---

## 📝 详细步骤

### Step 1: 停止当前进程
在终端1按 `Ctrl+C` 停止uvicorn

### Step 2: 安装依赖
执行上面的方法1或方法2

### Step 3: 启动后端
```bash
cd backend
uvicorn app.main:app --reload
```

### Step 4: 验证启动成功
看到以下输出表示成功：
```
INFO:     Uvicorn running on http://127.0.0.1:8000 (Press CTRL+C to quit)
启动智能生活助手...
应用版本: 1.0.0
INFO:     Application startup complete.
```

### Step 5: 运行测试
在终端7执行：
```bash
python test_backend_api.py
```

---

## ⚠️ 可能遇到的其他错误

### 如果出现其他 `ModuleNotFoundError`

逐个安装缺失的模块：
```bash
# 缺少 passlib
conda install -y passlib

# 缺少 bcrypt  
conda install -y bcrypt

# 缺少 httpx
pip install httpx

# 缺少 redis
conda install -y redis-py
```

### 如果数据库连接错误

确保PostgreSQL正在运行：
```bash
# 检查PostgreSQL状态
pg_ctl status

# 或使用Docker启动
docker-compose up -d postgres
```

---

## 🎉 成功标志

后端启动成功后，你应该能够：

1. **访问根路径**：`http://localhost:8000/`
2. **访问健康检查**：`http://localhost:8000/health`
3. **访问API文档**：`http://localhost:8000/docs`
4. **运行测试**：`python test_backend_api.py` 应该能连接成功

---

## 💡 一劳永逸的解决方案

创建虚拟环境并安装所有依赖：

```bash
cd /Users/Zhuanz/Projects/Intelligent-Lifestyle-Agent

# 使用conda创建新环境
conda create -n lifestyle python=3.12 -y
conda activate lifestyle

# 安装所有依赖
cd backend
pip install -r requirements.txt --trusted-host pypi.org --trusted-host files.pythonhosted.org
```

以后每次启动时：
```bash
conda activate lifestyle
cd backend
uvicorn app.main:app --reload
```

---

**现在执行：**

```bash
# 在终端1执行
conda install -y -c conda-forge python-jose passlib bcrypt
uvicorn app.main:app --reload
```

然后后端就能正常启动了！🚀
