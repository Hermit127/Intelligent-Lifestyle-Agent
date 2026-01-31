FROM python:3.10-slim-bookworm

WORKDIR /app

# 安装系统依赖（含 ffmpeg，用于语音识别 m4a→PCM 转换）
# 使用官方源，增加重试和超时配置
RUN apt-get update && apt-get install -y \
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
