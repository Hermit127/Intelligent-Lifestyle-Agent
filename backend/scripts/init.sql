-- 初始化数据库脚本
-- 此脚本会在 Docker 容器首次启动时自动执行

-- 创建数据库（如果不存在）
-- CREATE DATABASE IF NOT EXISTS lifestyle_agent;

-- 切换到目标数据库
-- \c lifestyle_agent;

-- 设置时区
SET timezone = 'UTC';

-- 创建扩展（如果需要）
-- CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- 这里可以添加初始数据或其他设置
-- 例如：创建管理员账号等

