# API 文档

## 基础信息

- **Base URL**: `http://localhost:8000/api/v1`
- **认证方式**: Bearer Token (JWT)

## 认证接口

### 1. 用户注册

**POST** `/auth/register`

**请求体**:
```json
{
  "username": "string",
  "password": "string",
  "email": "string" (可选)
}
```

**响应**:
```json
{
  "id": 1,
  "username": "testuser",
  "email": "test@example.com",
  "token_balance": 500,
  "created_at": "2025-12-14T00:00:00"
}
```

### 2. 用户登录

**POST** `/auth/login`

**请求体**:
```json
{
  "username": "string",
  "password": "string"
}
```

**响应**:
```json
{
  "access_token": "eyJ0eXAiOiJKV1QiLCJhbGc...",
  "token_type": "bearer"
}
```

## 用户接口

### 3. 获取用户档案

**GET** `/user/profile`

**Headers**: `Authorization: Bearer {token}`

**响应**:
```json
{
  "id": 1,
  "username": "testuser",
  "nickname": "小明",
  "token_balance": 450,
  "allergies": ["海鲜", "花生"],
  "dietary_preferences": ["素食", "低糖"],
  "signin_streak": 5
}
```

### 4. 更新用户档案

**PUT** `/user/profile`

**Headers**: `Authorization: Bearer {token}`

**请求体**:
```json
{
  "nickname": "string",
  "allergies": ["string"],
  "dietary_preferences": ["string"]
}
```

### 5. 每日签到

**POST** `/user/signin`

**Headers**: `Authorization: Bearer {token}`

**响应**:
```json
{
  "success": true,
  "message": "签到成功！",
  "tokens_gained": 50,
  "new_balance": 500,
  "streak": 6
}
```

### 6. 获取 Token 余额

**GET** `/user/token/balance`

**Headers**: `Authorization: Bearer {token}`

**响应**:
```json
{
  "user_id": 1,
  "balance": 450
}
```

### 7. 获取 Token 记录

**GET** `/user/token/records?limit=20`

**Headers**: `Authorization: Bearer {token}`

**响应**:
```json
[
  {
    "id": 1,
    "amount": -10,
    "balance_after": 490,
    "transaction_type": "menu_recognition",
    "description": "菜单识别",
    "created_at": "2025-12-14T00:00:00"
  }
]
```

## 餐饮接口

### 8. 菜单识别

**POST** `/dining/recognize`

**Headers**: `Authorization: Bearer {token}`

**请求体**:
```json
{
  "image_base64": "string",
  "user_tags": ["低糖", "低脂"] (可选)
}
```

**响应**:
```json
{
  "success": true,
  "dishes": [
    {
      "name": "宫保鸡丁",
      "estimated_calories": 320,
      "ingredients": ["鸡肉", "花生"],
      "allergens": ["花生"],
      "tags": ["高蛋白"]
    }
  ],
  "recommendations": [...],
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

### 9. 获取餐饮历史

**GET** `/dining/history?limit=10`

**Headers**: `Authorization: Bearer {token}`

## 旅游接口

### 10. 创建旅游规划

**POST** `/travel/plan`

**Headers**: `Authorization: Bearer {token}`

**请求体**:
```json
{
  "text_input": "帮我规划周末去苏州的亲子游",
  "destination": "苏州" (可选),
  "start_date": "2025-12-21" (可选),
  "end_date": "2025-12-22" (可选),
  "preferences": ["亲子游"] (可选)
}
```

**响应**:
```json
{
  "success": true,
  "plan_id": 1,
  "title": "苏州周末游",
  "destination": "苏州",
  "itinerary": [
    {
      "date": "2025-12-21",
      "day_title": "第一天：苏州古城探索",
      "activities": [
        {
          "time": "09:00",
          "title": "拙政园",
          "description": "游览江南四大名园之一",
          "duration": "2小时"
        }
      ]
    }
  ],
  "weather_summary": "晴转多云，15-25℃",
  "tokens_used": 50,
  "remaining_balance": 440
}
```

### 11. 获取旅游历史

**GET** `/travel/history?limit=10`

**Headers**: `Authorization: Bearer {token}`

## 错误码

- `400` - 请求参数错误
- `401` - 未认证或 Token 无效
- `402` - Token 余额不足
- `403` - 禁止访问
- `404` - 资源不存在
- `500` - 服务器内部错误

## Token 计费标准

| 功能 | Token 消耗 |
|------|-----------|
| 菜单识别 | 10 |
| 旅游规划 | 50 |
| 每日签到 | +50 |
| 新用户注册 | +500 |
