# 部署指南

## 目录

- [环境准备](#环境准备)
- [后端部署](#后端部署)
- [前端部署](#前端部署)
- [Docker 部署（推荐）](#docker-部署推荐)
- [生产环境配置](#生产环境配置)

## 环境准备

### 系统要求

- Python 3.10+
- PostgreSQL 15+
- Redis 7+
- Flutter 3.0+

### 获取 API Keys

在部署前，需要获取以下 API Keys：

1. **Qwen API Key** - [阿里云通义千问](https://dashscope.aliyun.com/)
2. **DeepSeek API Key** - [DeepSeek](https://www.deepseek.com/)
3. **Tavily API Key** - [Tavily AI](https://tavily.com/)

## 后端部署

### 1. 克隆项目

```bash
git clone <repository-url>
cd Intelligent-Lifestyle-Agent/backend
```

### 2. 创建虚拟环境

```bash
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
```

### 3. 安装依赖

```bash
pip install -r requirements.txt
```

### 4. 配置环境变量

创建 `.env` 文件：

```bash
cp .env.example .env
```

编辑 `.env` 文件，配置数据库、API Keys 等：

```env
DATABASE_URL=postgresql://user:password@localhost:5432/lifestyle_agent
SECRET_KEY=your-super-secret-key-here
QWEN_API_KEY=your-qwen-api-key
DEEPSEEK_API_KEY=your-deepseek-api-key
TAVILY_API_KEY=your-tavily-api-key
```

### 5. 初始化数据库

```bash
# 启动 PostgreSQL
# 创建数据库
createdb lifestyle_agent

# 运行应用（会自动创建表）
python -m app.main
```

### 6. 启动服务

```bash
# 开发环境
uvicorn app.main:app --reload

# 生产环境
uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 4
```

## 前端部署

### 1. 配置环境

```bash
cd mobile_app
cp .env.example .env
```

编辑 `.env` 文件：

```env
API_BASE_URL=http://your-backend-url/api/v1
```

### 2. 安装依赖

```bash
flutter pub get
```

### 3. 构建应用

**Android**:
```bash
flutter build apk --release
# APK 文件位于: build/app/outputs/flutter-apk/app-release.apk
```

**iOS**:
```bash
flutter build ios --release
# 需要在 Xcode 中进行进一步配置和签名
```

## Docker 部署（推荐）

### 1. 使用 Docker Compose

```bash
# 在项目根目录
docker-compose up -d
```

这将启动：
- PostgreSQL (端口 5432)
- Redis (端口 6379)
- FastAPI 后端 (端口 8000)

### 2. 查看日志

```bash
docker-compose logs -f backend
```

### 3. 停止服务

```bash
docker-compose down
```

### 4. 重新构建

```bash
docker-compose up -d --build
```

## 生产环境配置

### 1. 使用 Nginx 反向代理

创建 Nginx 配置文件 `/etc/nginx/sites-available/lifestyle-agent`:

```nginx
server {
    listen 80;
    server_name your-domain.com;

    location /api/ {
        proxy_pass http://localhost:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }

    location / {
        root /var/www/html;
        try_files $uri $uri/ /index.html;
    }
}
```

启用配置：

```bash
sudo ln -s /etc/nginx/sites-available/lifestyle-agent /etc/nginx/sites-enabled/
sudo nginx -t
sudo systemctl reload nginx
```

### 2. 配置 HTTPS

使用 Let's Encrypt 获取免费 SSL 证书：

```bash
sudo apt install certbot python3-certbot-nginx
sudo certbot --nginx -d your-domain.com
```

### 3. 使用 Supervisor 管理进程

创建配置文件 `/etc/supervisor/conf.d/lifestyle-agent.conf`:

```ini
[program:lifestyle-agent]
command=/path/to/venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 4
directory=/path/to/backend
user=www-data
autostart=true
autorestart=true
stderr_logfile=/var/log/lifestyle-agent/err.log
stdout_logfile=/var/log/lifestyle-agent/out.log
```

启动服务：

```bash
sudo supervisorctl reread
sudo supervisorctl update
sudo supervisorctl start lifestyle-agent
```

### 4. 数据库备份

设置定期备份：

```bash
# 创建备份脚本
cat > /opt/backup-db.sh << 'EOF'
#!/bin/bash
BACKUP_DIR="/backup/lifestyle-agent"
DATE=$(date +%Y%m%d_%H%M%S)
mkdir -p $BACKUP_DIR
pg_dump -U lifestyle_user lifestyle_agent > $BACKUP_DIR/backup_$DATE.sql
# 保留最近 7 天的备份
find $BACKUP_DIR -name "backup_*.sql" -mtime +7 -delete
EOF

chmod +x /opt/backup-db.sh

# 添加 cron 任务（每天凌晨 2 点备份）
crontab -e
# 添加：0 2 * * * /opt/backup-db.sh
```

## 性能优化

### 1. 启用 Redis 缓存

在 `backend/app/core/config.py` 中确保 Redis 已配置。

### 2. 数据库索引

确保数据库表已创建必要的索引（已在模型中定义）。

### 3. CDN 加速

将静态资源（图片、CSS、JS）部署到 CDN。

### 4. 负载均衡

使用多个 worker 进程：

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 4
```

## 监控与日志

### 1. 应用监控

推荐使用：
- Sentry - 错误追踪
- Prometheus + Grafana - 性能监控

### 2. 日志管理

后端日志位置：
- 应用日志：使用 loguru，输出到 stdout
- Nginx 日志：`/var/log/nginx/`
- Supervisor 日志：`/var/log/supervisor/`

## 安全建议

1. **更改默认密码**：修改数据库默认密码
2. **限制访问**：配置防火墙，只开放必要端口
3. **定期更新**：及时更新依赖包和系统
4. **API 限流**：使用 FastAPI 的限流中间件
5. **HTTPS**：生产环境必须使用 HTTPS

## 故障排查

### 后端无法启动

检查：
1. 数据库连接是否正常
2. 环境变量是否正确配置
3. 端口是否被占用

```bash
# 查看日志
docker-compose logs backend
```

### 前端无法连接后端

检查：
1. API_BASE_URL 是否正确
2. 后端是否正常运行
3. 防火墙是否允许连接

## 技术支持

遇到问题请查看：
- [API 文档](./API_DOCUMENTATION.md)
- [GitHub Issues](repository-issues-url)
