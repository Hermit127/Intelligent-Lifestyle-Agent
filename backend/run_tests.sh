#!/bin/bash

# Bash 测试运行脚本

echo -e "\033[36m智能生活服务助手 - 测试脚本\033[0m"
echo -e "\033[36m================================\033[0m"
echo ""

# 检查 Docker 是否运行
echo -e "\033[33m检查 Docker 状态...\033[0m"
if ! docker ps > /dev/null 2>&1; then
    echo -e "\033[31m错误: Docker 未运行或未安装\033[0m"
    echo -e "\033[33m请启动 Docker 或手动配置 PostgreSQL 数据库\033[0m"
    exit 1
fi

# 启动测试数据库
echo -e "\033[33m启动测试数据库...\033[0m"
docker-compose -f docker-compose.test.yml up -d

if [ $? -ne 0 ]; then
    echo -e "\033[31m错误: 无法启动测试数据库\033[0m"
    exit 1
fi

# 等待数据库就绪
echo -e "\033[33m等待数据库就绪...\033[0m"
sleep 5

# 检查数据库健康状态
max_retries=10
retry_count=0
while [ $retry_count -lt $max_retries ]; do
    health=$(docker inspect --format='{{.State.Health.Status}}' lifestyle_agent_test_db 2>/dev/null)
    if [ "$health" = "healthy" ]; then
        echo -e "\033[32m数据库已就绪!\033[0m"
        break
    fi
    retry_count=$((retry_count + 1))
    echo -e "\033[33m等待数据库启动... ($retry_count/$max_retries)\033[0m"
    sleep 2
done

if [ $retry_count -eq $max_retries ]; then
    echo -e "\033[33m警告: 数据库健康检查超时，尝试继续运行测试...\033[0m"
fi

echo ""
echo -e "\033[36m运行测试...\033[0m"
echo -e "\033[36m================================\033[0m"

# 运行测试
pytest -v "$@"
test_exit_code=$?

echo ""
echo -e "\033[36m================================\033[0m"

if [ $test_exit_code -eq 0 ]; then
    echo -e "\033[32m测试通过! ✓\033[0m"
else
    echo -e "\033[31m测试失败! ✗\033[0m"
fi

echo ""
echo -e "\033[33m清理资源 (按 Ctrl+C 取消)...\033[0m"
echo -e "\033[90m提示: 如果想保留测试数据库以便快速重复测试，请按 Ctrl+C\033[0m"
sleep 3

docker-compose -f docker-compose.test.yml down

echo ""
echo -e "\033[36m测试完成!\033[0m"

exit $test_exit_code
