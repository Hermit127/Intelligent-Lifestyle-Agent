#!/bin/bash
# 一键安装所有后端依赖脚本

echo "========================================="
echo "  安装后端依赖"
echo "========================================="

cd backend

echo ""
echo "📦 安装核心依赖..."
conda install -y python-jose passlib bcrypt redis-py httpx pillow loguru pytest pytest-asyncio

echo ""
echo "📦 使用pip安装其他依赖..."
pip install pydantic-settings email-validator python-multipart aiohttp openai anthropic python-dotenv pytesseract aiosqlite black flake8 hiredis alembic psycopg2-binary

echo ""
echo "✅ 依赖安装完成！"
echo ""
echo "验证关键依赖..."
python -c "import asyncpg; print('✓ asyncpg:', asyncpg.__version__)"
python -c "from jose import jwt; print('✓ python-jose: OK')"
python -c "import passlib; print('✓ passlib: OK')"
python -c "import fastapi; print('✓ fastapi: OK')"
python -c "import uvicorn; print('✓ uvicorn: OK')"

echo ""
echo "========================================="
echo "  依赖安装完成！可以启动后端了"
echo "========================================="
echo ""
echo "启动后端命令："
echo "  cd backend"
echo "  uvicorn app.main:app --reload"
