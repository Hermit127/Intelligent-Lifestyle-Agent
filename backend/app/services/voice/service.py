"""
语音助手服务：LLM 意图解析 + 工具执行，返回路由与数据。
"""
from __future__ import annotations

import json
from typing import Any, Dict, List

from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.user.ai_client import DeepSeekClient


VOICE_TOOLS: List[Dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "navigate_dining",
            "description": "打开智能餐饮页面。用户说打开餐饮、去吃饭、看菜单等时调用。",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "navigate_travel",
            "description": "打开智能出行页面。用户说打开出行、旅游、规划行程等时调用。",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "navigate_health",
            "description": "打开健康档案页面。用户说打开健康、看卡路里、今日摄入等时调用。",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "navigate_user",
            "description": "打开用户中心。用户说打开个人中心、我的、用户中心等时调用。",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "navigate_calculator",
            "description": "打开卡路里计算器。用户说算卡路里、计算器、算热量等时调用。",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "navigate_home",
            "description": "返回首页。用户说回首页、去首页、主页等时调用。",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "user_signin",
            "description": "每日签到，领取 Token。用户说签到、打卡等时调用。",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "create_travel_plan",
            "description": "创建旅游规划。用户说规划行程、去某地玩几天、北京五日游等时调用。",
            "parameters": {
                "type": "object",
                "properties": {
                    "text_input": {
                        "type": "string",
                        "description": "用户原话或整理后的需求描述，如「北京5日亲子游」",
                    },
                    "destination": {
                        "type": "string",
                        "description": "目的地，如北京、上海",
                    },
                    "days": {
                        "type": "integer",
                        "description": "旅游天数，如 3、5",
                    },
                    "preferences": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "偏好标签，如亲子游、美食、文化",
                    },
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_today_calories",
            "description": "获取今日卡路里追踪。用户说今天吃了多少、今日卡路里、今日摄入等时调用。",
            "parameters": {"type": "object", "properties": {}},
        },
    },
]

INTENT_ROUTE_MAP: Dict[str, str] = {
    "navigate_dining": "/dining",
    "navigate_travel": "/travel",
    "navigate_health": "/user/health",
    "navigate_user": "/user",
    "navigate_calculator": "/dining/calculator",
    "navigate_home": "/home",
    "user_signin": "/home",
    "create_travel_plan": "/travel",
    "get_today_calories": "/user/health",
}

INTENT_MESSAGE_MAP: Dict[str, str] = {
    "navigate_dining": "正在打开智能餐饮",
    "navigate_travel": "正在打开智能出行",
    "navigate_health": "正在打开健康档案",
    "navigate_user": "正在打开用户中心",
    "navigate_calculator": "正在打开卡路里计算器",
    "navigate_home": "正在返回首页",
    "user_signin": "签到成功",
    "create_travel_plan": "已为您生成旅游规划",
    "get_today_calories": "已为您查询今日卡路里",
}


async def process(
    user_id: int,
    text: str,
    db: AsyncSession,
) -> Dict[str, Any]:
    """
    解析用户文本 → 调用 LLM 工具 → 执行 → 返回 { intent, route, route_params, data, message }。
    """
    text = (text or "").strip()
    if not text:
        return {
            "success": False,
            "intent": "unknown",
            "route": "/home",
            "route_params": {},
            "data": None,
            "message": "请说出您的需求",
        }

    client = DeepSeekClient()
    messages = [
        {
            "role": "system",
            "content": "你是智能生活助手的意图解析器。根据用户输入，只调用一个最合适的工具，不要解释。"
            "若无法匹配任何工具，调用 navigate_home 并保持友好。",
        },
        {"role": "user", "content": text},
    ]

    try:
        msg = await client.chat_completion_with_tools(
            messages=messages,
            tools=VOICE_TOOLS,
            tool_choice="auto",
            temperature=0.2,
            max_tokens=1024,
        )
    except Exception as e:
        return {
            "success": False,
            "intent": "unknown",
            "route": "/home",
            "route_params": {},
            "data": None,
            "message": f"解析失败: {e}",
        }

    tool_calls = msg.get("tool_calls") or []
    if not tool_calls:
        return {
            "success": True,
            "intent": "navigate_home",
            "route": "/home",
            "route_params": {},
            "data": None,
            "message": INTENT_MESSAGE_MAP.get("navigate_home", "正在返回首页"),
        }

    tc = tool_calls[0]
    fname = (tc.get("function") or {}).get("name") or ""
    try:
        raw_args = (tc.get("function") or {}).get("arguments") or "{}"
        fargs = json.loads(raw_args) if isinstance(raw_args, str) else (raw_args or {})
    except json.JSONDecodeError:
        fargs = {}

    route = INTENT_ROUTE_MAP.get(fname, "/home")
    base_message = INTENT_MESSAGE_MAP.get(fname, "处理完成")
    data: Dict[str, Any] | None = None

    if fname == "user_signin":
        try:
            from app.services.user.signin_logic import do_daily_signin

            data = await do_daily_signin(user_id, db)
            base_message = f"签到成功，获得 {data.get('tokens_gained', 0)} Tokens，连续 {data.get('streak', 0)} 天"
        except HTTPException as e:
            return {
                "success": False,
                "intent": "user_signin",
                "route": "/home",
                "route_params": {},
                "data": None,
                "message": e.detail or "签到失败",
            }

    elif fname == "create_travel_plan":
        try:
            from app.services.travel.plan_handler import create_travel_plan_for_user

            text_input = fargs.get("text_input") or text
            dest = fargs.get("destination")
            days = fargs.get("days")
            prefs = fargs.get("preferences")
            if isinstance(prefs, list):
                prefs = [str(p) for p in prefs if p]
            else:
                prefs = None
            data = await create_travel_plan_for_user(
                user_id,
                db,
                text_input=text_input or None,
                destination=dest or None,
                days=days,
                preferences=prefs,
                plan_type="auto",
                attraction_mode="balanced",
                learning_mode=False,
            )
            base_message = f"已为您生成「{data.get('title', '')}」规划"
        except HTTPException as e:
            return {
                "success": False,
                "intent": "create_travel_plan",
                "route": "/travel",
                "route_params": {},
                "data": None,
                "message": e.detail or "规划失败",
            }

    elif fname == "get_today_calories":
        try:
            from app.services.health.calories import get_today_calories_for_user

            data = await get_today_calories_for_user(user_id, db)
            base_message = "已为您查询今日卡路里"
        except HTTPException as e:
            return {
                "success": False,
                "intent": "get_today_calories",
                "route": "/user/health",
                "route_params": {},
                "data": None,
                "message": e.detail or "查询失败",
            }

    return {
        "success": True,
        "intent": fname,
        "route": route,
        "route_params": {},
        "data": data,
        "message": base_message,
    }
