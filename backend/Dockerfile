FROM python:3.10-slim-bookworm

WORKDIR /app

# 强制覆盖软件源为阿里云镜像，并安装系统依赖
# 合并为一个 RUN 指令以减少层数并确保换源生效
RUN echo "Types: deb\n\
URIs: http://mirrors.aliyun.com/debian\n\
Suites: bookworm bookworm-updates\n\
Components: main contrib non-free non-free-firmware\n\
Signed-By: /usr/share/keyrings/debian-archive-keyring.gpg\n\
\n\
Types: deb\n\
URIs: http://mirrors.aliyun.com/debian-security\n\
Suites: bookworm-security\n\
Components: main contrib non-free non-free-firmware\n\
Signed-By: /usr/share/keyrings/debian-archive-keyring.gpg" > /etc/apt/sources.list.d/debian.sources \
    && apt-get update \
    && apt-get install -y --fix-missing \
    --option Acquire::Retries=3 \
    --option Acquire::http::Timeout=60 \
    gcc \
    postgresql-client \
    tesseract-ocr \
    tesseract-ocr-chi-sim \
    ffmpeg \
    && rm -rf /var/lib/apt/lists/*

# 复制依赖文件
COPY requirements.txt .

# 安装Python依赖，使用清华镜像源加速
RUN pip install --no-cache-dir --timeout=300 \
    -i https://pypi.tuna.tsinghua.edu.cn/simple \
    -r requirements.txt

# 复制应用代码
COPY . .

# 暴露端口
EXPOSE 8000

# 启动命令
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]