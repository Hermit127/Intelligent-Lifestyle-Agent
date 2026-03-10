# 智能生活服务助手 API 文档

## 概述

智能生活服务助手是一个基于 FastAPI 的 RESTful API 服务，提供智能餐饮识别和旅游规划功能。

- **Base URL**: `http://localhost:8000/api/v1`
- **API 版本**: v1
- **认证方式**: Bearer Token (JWT)
- **文档地址**: 
  - Swagger UI: `http://localhost:8000/docs`
  - ReDoc: `http://localhost:8000/redoc`

## 认证

大部分 API 端点需要认证。认证方式为在请求头中添加 JWT Token：

```
Authorization: Bearer <access_token>
```

获取 Token 的方式：
1. 用户注册后自动返回用户信息
2. 用户登录后返回 `access_token`

Token 有效期：7天（10080分钟）

---

## 1. 认证模块 (Authentication)

### 1.1 用户注册

注册新用户账户。

**端点**: `POST /api/v1/auth/register`

**认证**: 不需要

**请求体**:
```json
{
  "username": "string",      // 必填，3-50字符
  "password": "string",      // 必填，6-50字符
  "email": "string"          // 可选，邮箱格式
}
```

**响应**: `201 Created`
```json
{
  "id": 1,
  "username": "testuser",
  "email": "test@example.com",
  "nickname": null,
  "avatar_url": null,
  "token_balance": 500,
  "allergies": null,
  "dietary_preferences": null,
  "signin_streak": 0,
  "last_signin_date": null,
  "created_at": "2025-01-20T10:00:00"
}
```

**说明**:
- 新用户注册后自动获得 500 Tokens 新手礼包
- 用户名必须唯一
- 密码会被加密存储

**错误响应**:
- `400 Bad Request`: 用户名已存在
- `422 Unprocessable Entity`: 参数验证失败

---

### 1.2 用户登录

用户登录获取访问令牌。

**端点**: `POST /api/v1/auth/login`

**认证**: 不需要

**请求体**:
```json
{
  "username": "string",
  "password": "string"
}
```

**响应**: `200 OK`
```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "token_type": "bearer"
}
```

**错误响应**:
- `401 Unauthorized`: 用户名或密码错误
- `403 Forbidden`: 账号已被禁用

---

## 2. 用户模块 (User)

所有用户相关 API 都需要认证。

### 2.1 获取用户档案

获取当前登录用户的完整档案信息。

**端点**: `GET /api/v1/user/profile`

**认证**: 需要

**响应**: `200 OK`
```json
{
  "id": 1,
  "username": "testuser",
  "email": "test@example.com",
  "nickname": "测试用户",
  "avatar_url": "/static/avatars/uuid.jpg",
  "token_balance": 500,
  "allergies": ["海鲜", "花生"],
  "dietary_preferences": ["素食", "少油"],
  "signin_streak": 5,
  "last_signin_date": "2025-01-20T10:00:00",
  "created_at": "2025-01-15T10:00:00"
}
```

---

### 2.2 更新用户档案

更新当前用户的档案信息。

**端点**: `PUT /api/v1/user/profile`

**认证**: 需要

**请求体**:
```json
{
  "nickname": "string",              // 可选
  "avatar_url": "string",            // 可选
  "allergies": ["string"],            // 可选，过敏源列表
  "dietary_preferences": ["string"]  // 可选，饮食偏好列表
}
```

**响应**: `200 OK` - 返回更新后的完整用户档案

---

### 2.3 每日签到

用户每日签到，获得 Token 奖励。

**端点**: `POST /api/v1/user/signin`

**认证**: 需要

**响应**: `200 OK`
```json
{
  "success": true,
  "message": "签到成功！",
  "tokens_gained": 50,
  "new_balance": 550,
  "streak": 6
}
```

**说明**:
- 每天只能签到一次
- 连续签到天数会自动计算
- 每次签到获得 50 Tokens

**错误响应**:
- `400 Bad Request`: 今天已经签到过了

---

### 2.4 获取 Token 余额

获取当前用户的 Token 余额。

**端点**: `GET /api/v1/user/token/balance`

**认证**: 需要

**响应**: `200 OK`
```json
{
  "user_id": 1,
  "balance": 500,
  "last_updated": "2025-01-20T10:00:00"
}
```

---

### 2.5 获取 Token 消费记录

获取用户的 Token 交易记录。

**端点**: `GET /api/v1/user/token/records`

**认证**: 需要

**查询参数**:
- `limit` (int, 可选): 返回记录数量，默认 20

**响应**: `200 OK`
```json
[
  {
    "id": 1,
    "amount": 50,
    "balance_after": 550,
    "transaction_type": "signin",
    "description": "每日签到（连续6天）",
    "created_at": "2025-01-20T10:00:00"
  },
  {
    "id": 2,
    "amount": -10,
    "balance_after": 540,
    "transaction_type": "menu_recognition",
    "description": "菜单识别",
    "created_at": "2025-01-20T09:00:00"
  }
]
```

**交易类型**:
- `signin`: 签到获得
- `menu_recognition`: 菜单识别消费
- `travel_planning`: 旅游规划消费
- `gift`: 新手礼包

---

### 2.6 修改密码

修改当前用户的密码。

**端点**: `PUT /api/v1/user/password`

**认证**: 需要

**请求体**:
```json
{
  "old_password": "string",  // 必填，旧密码
  "new_password": "string"   // 必填，新密码，6-50字符
}
```

**响应**: `200 OK`
```json
{
  "success": true,
  "message": "密码修改成功"
}
```

**错误响应**:
- `400 Bad Request`: 旧密码错误或新密码与旧密码相同

---

### 2.7 重置密码

重置用户密码（简化版本，需要邮箱验证）。

**端点**: `POST /api/v1/user/password/reset`

**认证**: 不需要

**请求体**:
```json
{
  "username": "string",      // 必填
  "email": "string"          // 可选，用于验证
}
```

**响应**: `200 OK`
```json
{
  "success": true,
  "message": "密码重置功能需要邮箱验证，请联系管理员或使用修改密码功能"
}
```

**说明**: 当前为简化版本，生产环境需要实现邮箱验证功能。

---

### 2.8 获取用户统计数据

获取用户的详细统计数据。

**端点**: `GET /api/v1/user/stats`

**认证**: 需要

**响应**: `200 OK`
```json
{
  "user_id": 1,
  "username": "testuser",
  "token_stats": {
    "total_earned": 600,
    "total_spent": 100,
    "current_balance": 500,
    "transaction_count": 5
  },
  "signin_stats": {
    "streak_days": 6,
    "total_signins": 12
  },
  "usage_stats": {
    "menu_recognition_count": 3,
    "travel_planning_count": 2
  }
}
```

---

### 2.9 获取用户偏好

获取用户的偏好设置（过敏源、饮食偏好）。

**端点**: `GET /api/v1/user/preferences`

**认证**: 需要

**响应**: `200 OK`
```json
{
  "allergies": ["海鲜", "花生", "麸质"],
  "dietary_preferences": ["素食", "少油少盐", "控糖"]
}
```

---

### 2.10 更新用户偏好

更新用户的偏好设置。

**端点**: `PUT /api/v1/user/preferences`

**认证**: 需要

**请求体**:
```json
{
  "allergies": ["string"],            // 可选
  "dietary_preferences": ["string"]   // 可选
}
```

**响应**: `200 OK` - 返回更新后的偏好设置

---

### 2.11 获取用户设置

获取用户的设置信息。

**端点**: `GET /api/v1/user/settings`

**认证**: 需要

**响应**: `200 OK`
```json
{
  "email": "test@example.com",
  "nickname": "测试用户",
  "avatar_url": "/static/avatars/uuid.jpg",
  "is_active": true
}
```

---

### 2.12 更新用户设置

更新用户的设置信息。

**端点**: `PUT /api/v1/user/settings`

**认证**: 需要

**请求体**:
```json
{
  "email": "string",    // 可选，邮箱格式
  "nickname": "string"  // 可选
}
```

**响应**: `200 OK` - 返回更新后的设置

**错误响应**:
- `400 Bad Request`: 邮箱已被其他用户使用

---

### 2.13 上传头像

上传用户头像图片。

**端点**: `POST /api/v1/user/avatar`

**认证**: 需要

**请求类型**: `multipart/form-data`

**请求参数**:
- `file` (file, 必填): 图片文件

**文件要求**:
- 支持格式: JPEG, PNG, GIF, WebP
- 最大大小: 5MB

**响应**: `200 OK`
```json
{
  "success": true,
  "message": "头像上传成功",
  "avatar_url": "/static/avatars/uuid.jpg"
}
```

**错误响应**:
- `400 Bad Request`: 不支持的文件类型或文件过大
- `500 Internal Server Error`: 文件保存失败

---

## 3. 智能餐饮模块 (Dining)

所有餐饮相关 API 都需要认证。

### 3.1 菜单识别与分析

识别菜单图片并分析菜品信息。

**端点**: `POST /api/v1/dining/recognize`

**认证**: 需要

**Token 消耗**: 10 Tokens

**请求体**:
```json
{
  "image_base64": "string",           // 必填，Base64编码的图片
  "user_tags": ["string"]             // 可选，用户选择的健康标签
}
```

**响应**: `200 OK`
```json
{
  "success": true,
  "dishes": [
    {
      "name": "宫保鸡丁",
      "category": "川菜",
      "price": 48.0,
      "estimated_calories": 320.5,
      "ingredients": ["鸡肉", "花生", "辣椒"],
      "allergens": ["花生"],
      "tags": ["高蛋白", "中辣"]
    }
  ],
  "recommendations": [
    {
      "name": "清炒时蔬",
      "category": "素菜",
      "estimated_calories": 120.0,
      "tags": ["低卡", "健康"]
    }
  ],
  "allergy_warnings": [
    {
      "dish_name": "宫保鸡丁",
      "allergens": ["花生"],
      "severity": "high"
    }
  ],
  "tokens_used": 10,
  "remaining_balance": 490
}
```

**错误响应**:
- `402 Payment Required`: Token 余额不足
- `500 Internal Server Error`: 识别失败

---

### 3.2 获取菜单分析历史

获取用户的菜单识别历史记录。

**端点**: `GET /api/v1/dining/history`

**认证**: 需要

**查询参数**:
- `limit` (int, 可选): 返回记录数量，默认 10

**响应**: `200 OK`
```json
[
  {
    "id": 1,
    "dishes": [
      {
        "name": "宫保鸡丁",
        "category": "川菜",
        "price": 48.0,
        "estimated_calories": 320.5,
        "ingredients": ["鸡肉", "花生", "辣椒"],
        "allergens": ["花生"],
        "tags": ["高蛋白", "中辣"]
      }
    ],
    "recommendations": [],
    "allergy_warnings": [
      {
        "dish_name": "宫保鸡丁",
        "allergens": ["花生"],
        "severity": "high"
      }
    ],
    "tokens_used": 10,
    "created_at": "2025-01-20T10:00:00"
  }
]
```

---

## 4. 智能出行模块 (Travel)

所有旅游规划相关 API 都需要认证。

### 4.1 创建旅游规划

生成个性化的旅游行程规划。

**端点**: `POST /api/v1/travel/plan`

**认证**: 需要

**Token 消耗**: 50 Tokens

**请求体**:
```json
{
  "voice_input": "string",            // 可选，语音转文字后的输入
  "text_input": "string",             // 可选，直接文字输入
  "destination": "北京",              // 可选，目的地
  "start_date": "2025-02-01",         // 可选，开始日期
  "end_date": "2025-02-05",           // 可选，结束日期
  "preferences": ["亲子游", "美食"]   // 可选，偏好标签
}
```

**响应**: `200 OK`
```json
{
  "success": true,
  "plan_id": 1,
  "title": "北京5日亲子游",
  "destination": "北京",
  "itinerary": [
    {
      "date": "2025-02-01",
      "day_title": "第一天：抵达北京，天安门广场",
      "activities": [
        {
          "time": "09:00",
          "title": "天安门广场",
          "description": "参观天安门广场，感受首都的庄严",
          "location": "天安门广场",
          "duration": "2小时",
          "ticket_link": "https://...",
          "map_link": "https://..."
        }
      ],
      "weather": "晴，5-15°C"
    }
  ],
  "weather_summary": "整体天气晴朗，适合出行",
  "route_info": "建议乘坐地铁1号线到达天安门",
  "estimated_cost": "约5000元/人",
  "tips": [
    "建议提前预订景点门票",
    "注意保暖，早晚温差较大"
  ],
  "tokens_used": 50,
  "remaining_balance": 450
}
```

**错误响应**:
- `402 Payment Required`: Token 余额不足
- `500 Internal Server Error`: 规划生成失败

---

### 4.2 获取旅游规划历史

获取用户的旅游规划历史记录。

**端点**: `GET /api/v1/travel/history`

**认证**: 需要

**查询参数**:
- `limit` (int, 可选): 返回记录数量，默认 10
- `offset` (int, 可选): 偏移量（分页），默认 0

**响应**: `200 OK`
```json
[
  {
    "id": 1,
    "title": "北京5日亲子游",
    "destination": "北京",
    "start_date": "2025-02-01",
    "end_date": "2025-02-05",
    "itinerary": [
      {
        "date": "2025-02-01",
        "day_title": "第一天：抵达北京",
        "activities": []
      }
    ],
    "tokens_used": 50,
    "is_saved_locally": false,
    "created_at": "2025-01-20T10:00:00"
  }
]
```

---

### 4.3 标记行程已保存到本地

标记某个旅游规划已保存到本地。

**端点**: `PUT /api/v1/travel/{plan_id}/save-locally`

**认证**: 需要

**路径参数**:
- `plan_id` (int): 规划 ID

**响应**: `200 OK`
```json
{
  "success": true,
  "message": "已标记为本地保存"
}
```

**错误响应**:
- `404 Not Found`: 规划不存在

---

### 4.4 获取旅游规划详情

获取指定规划的完整详情。

**端点**: `GET /api/v1/travel/{plan_id}`

**认证**: 需要

**路径参数**:
- `plan_id` (int): 规划 ID

**响应**: `200 OK` — 返回 `TravelPlanResponse` 完整结构

**错误响应**:
- `404 Not Found`: 规划不存在

---

### 4.5 删除旅游规划

删除用户的指定旅游规划记录。

**端点**: `DELETE /api/v1/travel/{plan_id}`

**认证**: 需要

**路径参数**:
- `plan_id` (int): 规划 ID

**响应**: `200 OK`
```json
{
  "success": true,
  "message": "规划已删除"
}
```

**错误响应**:
- `404 Not Found`: 规划不存在

---

## 4B. AI 模型配置模块 (AI Config)

用户可以配置自己的 AI 模型 API Key，使用自定义模型进行智能分析和推理。所有端点均需认证。

### 4B.1 获取支持的 AI 提供商列表

**端点**: `GET /api/v1/ai-config/providers`

**认证**: 需要

**响应**: `200 OK`
```json
[
  {
    "provider": "deepseek",
    "name": "DeepSeek",
    "default_model": "deepseek-chat",
    "default_api_base": "https://api.deepseek.com/v1",
    "models": ["deepseek-chat", "deepseek-reasoner"]
  },
  {
    "provider": "qwen",
    "name": "通义千问 (Qwen)",
    "default_model": "qwen-plus",
    "default_api_base": "https://dashscope.aliyuncs.com/compatible-mode/v1",
    "models": ["qwen-turbo", "qwen-plus", "qwen-max"]
  },
  {
    "provider": "zhipu",
    "name": "智谱 (GLM)",
    "default_model": "glm-4-flash",
    "default_api_base": "https://open.bigmodel.cn/api/paas/v4",
    "models": ["glm-4-flash", "glm-4-air", "glm-4"]
  },
  {
    "provider": "moonshot",
    "name": "月之暗面 (Kimi)",
    "default_model": "moonshot-v1-8k",
    "default_api_base": "https://api.moonshot.cn/v1",
    "models": ["moonshot-v1-8k", "moonshot-v1-32k", "moonshot-v1-128k"]
  },
  {
    "provider": "baichuan",
    "name": "百川智能",
    "default_model": "Baichuan4",
    "default_api_base": "https://api.baichuan-ai.com/v1",
    "models": ["Baichuan4", "Baichuan3-Turbo", "Baichuan3-Turbo-128k"]
  }
]
```

---

### 4B.2 获取用户 AI 配置列表

**端点**: `GET /api/v1/ai-config`

**认证**: 需要

**响应**: `200 OK`
```json
{
  "configs": [
    {
      "id": 1,
      "provider": "deepseek",
      "provider_name": "DeepSeek",
      "model_name": "deepseek-chat",
      "api_base": "https://api.deepseek.com/v1",
      "api_key_preview": "sk-9****d999",
      "is_active": true,
      "created_at": "2025-01-20T10:00:00",
      "updated_at": "2025-01-20T10:00:00"
    }
  ],
  "providers": [ ... ]
}
```

---

### 4B.3 创建/覆盖 AI 配置

创建 AI 模型配置。同一提供商已存在则自动覆盖。

**端点**: `POST /api/v1/ai-config`

**认证**: 需要

**请求体**:
```json
{
  "provider": "deepseek",           // 必填，提供商标识
  "model_name": "deepseek-chat",    // 可选，为空则用提供商默认模型
  "api_key": "sk-xxxxxxxx",         // 必填，用户的 API Key
  "api_base": null                  // 可选，自定义 API 地址
}
```

**响应**: `201 Created` — 返回 `AIConfigResponse`

**错误响应**:
- `400 Bad Request`: 不支持的提供商

---

### 4B.4 更新 AI 配置

**端点**: `PUT /api/v1/ai-config/{config_id}`

**认证**: 需要

**请求体** (所有字段可选):
```json
{
  "provider": "qwen",
  "model_name": "qwen-max",
  "api_key": "sk-new-key",
  "api_base": null
}
```

**响应**: `200 OK` — 返回 `AIConfigResponse`

---

### 4B.5 激活指定 AI 配置

将指定配置设为活跃状态（其他配置自动停用）。活跃的配置将用于所有 AI 推理请求。

**端点**: `PUT /api/v1/ai-config/{config_id}/activate`

**认证**: 需要

**响应**: `200 OK` — 返回 `AIConfigResponse`

---

### 4B.6 删除 AI 配置

**端点**: `DELETE /api/v1/ai-config/{config_id}`

**认证**: 需要

**响应**: `200 OK`
```json
{
  "success": true,
  "message": "配置已删除"
}
```

---

## 5. 数据模型

### 5.1 用户相关模型

#### UserProfile
```json
{
  "id": 1,
  "username": "string",
  "email": "string | null",
  "nickname": "string | null",
  "avatar_url": "string | null",
  "token_balance": 500,
  "allergies": ["string"] | null,
  "dietary_preferences": ["string"] | null,
  "signin_streak": 0,
  "last_signin_date": "datetime | null",
  "created_at": "datetime"
}
```

#### TokenRecord
```json
{
  "id": 1,
  "amount": 50,                    // 正数=获得，负数=消费
  "balance_after": 550,
  "transaction_type": "signin",    // signin, menu_recognition, travel_planning, gift
  "description": "string | null",
  "created_at": "datetime"
}
```

### 5.2 餐饮相关模型

#### DishInfo
```json
{
  "name": "string",
  "category": "string | null",
  "price": 48.0,
  "estimated_calories": 320.5,
  "ingredients": ["string"] | null,
  "allergens": ["string"] | null,
  "tags": ["string"] | null
}
```

#### AllergyWarning
```json
{
  "dish_name": "string",
  "allergens": ["string"],
  "severity": "high"  // high, medium, low
}
```

### 5.3 旅游相关模型

#### DayItinerary
```json
{
  "date": "2025-02-01",
  "day_title": "第一天：北京探索",
  "activities": [
    {
      "time": "09:00",
      "title": "天安门广场",
      "description": "string | null",
      "location": "string | null",
      "duration": "2小时",
      "ticket_link": "string | null",
      "map_link": "string | null"
    }
  ],
  "weather": "string | null"
}
```

---

## 6. 错误码说明

| HTTP 状态码 | 说明 | 示例 |
|------------|------|------|
| 200 | 请求成功 | - |
| 201 | 资源创建成功 | 用户注册 |
| 400 | 请求参数错误 | 用户名已存在、密码错误 |
| 401 | 未授权 | Token 无效或缺失 |
| 402 | 支付要求 | Token 余额不足 |
| 403 | 禁止访问 | 账号被禁用 |
| 404 | 资源不存在 | 用户不存在、规划不存在 |
| 422 | 参数验证失败 | 密码长度不符合要求 |
| 500 | 服务器内部错误 | AI 服务调用失败 |

### 错误响应格式

所有错误响应都遵循以下格式：

```json
{
  "detail": "错误描述信息"
}
```

---

## 7. Token 计费说明

| 功能 | Token 消耗 | 说明 |
|------|-----------|------|
| 新用户注册 | +500 | 新手礼包 |
| 每日签到 | +50 | 每天一次 |
| 菜单识别 | -10 | 每次识别 |
| 旅游规划 | -50 | 每次规划 |

---

## 8. 使用示例

### 8.1 完整流程示例

```bash
# 1. 用户注册
curl -X POST "http://localhost:8000/api/v1/auth/register" \
  -H "Content-Type: application/json" \
  -d '{
    "username": "testuser",
    "password": "password123",
    "email": "test@example.com"
  }'

# 2. 用户登录
curl -X POST "http://localhost:8000/api/v1/auth/login" \
  -H "Content-Type: application/json" \
  -d '{
    "username": "testuser",
    "password": "password123"
  }'

# 3. 获取用户档案（需要 Token）
curl -X GET "http://localhost:8000/api/v1/user/profile" \
  -H "Authorization: Bearer <access_token>"

# 4. 每日签到
curl -X POST "http://localhost:8000/api/v1/user/signin" \
  -H "Authorization: Bearer <access_token>"

# 5. 菜单识别
curl -X POST "http://localhost:8000/api/v1/dining/recognize" \
  -H "Authorization: Bearer <access_token>" \
  -H "Content-Type: application/json" \
  -d '{
    "image_base64": "base64_encoded_image_string",
    "user_tags": ["低卡", "健康"]
  }'

# 6. 创建旅游规划
curl -X POST "http://localhost:8000/api/v1/travel/plan" \
  -H "Authorization: Bearer <access_token>" \
  -H "Content-Type: application/json" \
  -d '{
    "text_input": "我想去北京玩5天，带小孩",
    "destination": "北京",
    "start_date": "2025-02-01",
    "end_date": "2025-02-05",
    "preferences": ["亲子游"]
  }'
```

### 8.2 上传头像示例

```bash
curl -X POST "http://localhost:8000/api/v1/user/avatar" \
  -H "Authorization: Bearer <access_token>" \
  -F "file=@/path/to/avatar.jpg"
```

---

## 9. 注意事项

1. **认证**: 除注册和登录外，所有 API 都需要在请求头中包含有效的 JWT Token
2. **Token 有效期**: Token 有效期为 7 天，过期后需要重新登录
3. **文件上传**: 头像上传使用 `multipart/form-data` 格式，文件大小限制为 5MB
4. **Base64 图片**: 菜单识别需要 Base64 编码的图片字符串
5. **日期格式**: 所有日期字段使用 ISO 8601 格式 (`YYYY-MM-DD`)
6. **时区**: 所有时间字段使用 UTC 时区
7. **CORS**: 当前配置允许所有来源，生产环境需要限制具体域名

---

## 10. 更新日志

### v1.1.0 (2025-07)
- 新增：用户个性化上下文知识库（RAG），将用户过敏原、饮食偏好、健康档案、历史记录注入 AI 推理
- 新增：旅游规划删除接口 `DELETE /api/v1/travel/{plan_id}`
- 新增：旅游规划历史分页支持（offset 参数）
- 新增：AI 模型配置模块，支持 DeepSeek、通义千问、智谱GLM、月之暗面Kimi、百川智能
- 新增：用户可使用自己的 API Key 接入自定义 AI 模型

### v1.0.0 (2025-01-20)
- 初始版本发布
- 实现用户认证、档案管理、签到功能
- 实现菜单识别和分析功能
- 实现旅游规划功能
- 添加 Token 计费系统
- 添加用户统计功能
- 添加头像上传功能

---

## 11. 联系与支持

- **API 文档**: `http://localhost:8000/docs`
- **ReDoc 文档**: `http://localhost:8000/redoc`
- **健康检查**: `http://localhost:8000/health`

---

*本文档最后更新时间: 2025-01-20*
