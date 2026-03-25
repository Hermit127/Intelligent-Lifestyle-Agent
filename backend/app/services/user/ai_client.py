"""
AI 服务客户端封装
"""
import asyncio
import httpx
import base64
import binascii
import io
from typing import Optional, List, Dict, Any
from datetime import date, timedelta
from app.core.config import settings

from PIL import Image

class QwenVLClient:
    """Qwen-VL-Max 视觉识别客户端"""

    def __init__(self):
        self.api_key = settings.QWEN_API_KEY
        self.api_base = settings.QWEN_API_BASE

    def _compress_image_base64(self, image_base64: str, max_side: int = 1024, jpeg_quality: int = 80) -> str:
        """对传入图片做轻量压缩，减少上传体积与超时概率。

        支持两种输入：
        - 纯 base64
        - data URL（data:image/...;base64,xxxx）
        """

        raw = (image_base64 or "").strip()
        if not raw:
            return raw

        prefix = ""
        if raw.startswith("data:image/"):
            comma = raw.find(",")
            if comma != -1:
                prefix = raw[: comma + 1]
                raw = raw[comma + 1 :]

        try:
            img_bytes = base64.b64decode(raw, validate=True)
        except (binascii.Error, ValueError):
            # 输入不是标准 base64，原样返回，交给下游报错更明确
            return image_base64

        try:
            with Image.open(io.BytesIO(img_bytes)) as im:
                # 转 RGB，避免 PNG/WEBP alpha 导致 JPEG 保存失败
                if im.mode not in ("RGB", "L"):
                    im = im.convert("RGB")
                elif im.mode == "L":
                    im = im.convert("RGB")

                w, h = im.size
                if max(w, h) > max_side:
                    scale = max_side / float(max(w, h))
                    new_size = (max(1, int(w * scale)), max(1, int(h * scale)))
                    im = im.resize(new_size, Image.Resampling.LANCZOS)

                out = io.BytesIO()
                im.save(out, format="JPEG", quality=jpeg_quality, optimize=True)
                compressed_b64 = base64.b64encode(out.getvalue()).decode("utf-8")
        except Exception:
            # 任何 Pillow 处理异常都不阻断流程，回退为原图
            return image_base64

        if prefix:
            return prefix + compressed_b64
        return compressed_b64

    async def recognize_image(self, image_base64: str, prompt: str) -> str:
        """
        图像识别

        Args:
            image_base64: Base64 编码的图片
            prompt: 提示词

        Returns:
            识别结果文本
        """
        if not self.api_key:
            raise ValueError("QWEN_API_KEY 未配置")

        # 这里使用通义千问 API 格式
        # 实际使用时需要根据官方文档调整
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            # DashScope 也接受该头；同时发送可提升兼容性
            "X-DashScope-Api-Key": self.api_key,
            "Content-Type": "application/json",
        }

        # 上传前压缩图片，降低网络负载并减少超时概率
        compressed = self._compress_image_base64(image_base64)

        image_payload = compressed.strip()
        # Accept either a full data URL or raw base64.
        if not image_payload.startswith("data:image/"):
            image_payload = f"data:image/jpeg;base64,{image_payload}"

        payload = {
            "model": "qwen-vl-max",
            "input": {
                "messages": [
                    {
                        "role": "user",
                        "content": [
                            {"image": image_payload},
                            {"text": prompt}
                        ]
                    }
                ]
            },
            "parameters": {
                "result_format": "message"
            }
        }

        # 视觉模型推理通常较慢：加长 read timeout。
        timeout = httpx.Timeout(connect=200.0, read=1800.0, write=600.0, pool=200.0)

        # 用户要求“无代理环境”：强制忽略任何 HTTP(S)_PROXY/ALL_PROXY。
        async with httpx.AsyncClient(timeout=timeout, trust_env=False) as client:
            last_exc: Optional[Exception] = None
            for attempt in range(3):
                try:
                    response = await client.post(
                        f"{self.api_base}/services/aigc/multimodal-generation/generation",
                        headers=headers,
                        json=payload,
                    )
                    response.raise_for_status()
                    last_exc = None
                    break
                except httpx.HTTPStatusError as e:
                    body = ""
                    try:
                        body = e.response.text
                    except Exception:
                        body = "(no response body)"
                    raise ValueError(f"Qwen API HTTP {e.response.status_code}: {body}") from e
                except (httpx.ReadTimeout, httpx.ConnectTimeout, httpx.ConnectError, httpx.RemoteProtocolError) as e:
                    # 这类错误多数是网络抖动/链路不稳：短暂退避后重试。
                    last_exc = e
                    await asyncio.sleep(1.5 * (attempt + 1))
                except httpx.RequestError as e:
                    last_exc = e
                    break

            if last_exc is not None:
                raise ValueError(f"Qwen API request error: {str(last_exc)}") from last_exc

            result = response.json()

            # 解析返回结果（兼容不同返回结构）
            content = (
                result.get("output", {})
                .get("choices", [{}])[0]
                .get("message", {})
                .get("content", [])
            )
            if isinstance(content, list) and content:
                first = content[0]
                if isinstance(first, dict):
                    return first.get("text", "") or ""
            if isinstance(content, str):
                return content
            return ""

class DeepSeekClient:
    """DeepSeek-V3 推理客户端（支持兼容 OpenAI 格式的多种提供商）"""

    def __init__(self, api_key: Optional[str] = None, api_base: Optional[str] = None, model: Optional[str] = None):
        provider = str(getattr(settings, "PRIMARY_LLM_PROVIDER", "doubao") or "doubao").strip().lower()

        if api_key:
            self.api_key = api_key
        elif provider == "doubao":
            self.api_key = settings.DOUBAO_API_KEY or settings.DEEPSEEK_API_KEY
        else:
            self.api_key = settings.DEEPSEEK_API_KEY or settings.DOUBAO_API_KEY

        if api_base:
            self.api_base = api_base
        elif provider == "doubao":
            self.api_base = settings.DOUBAO_API_BASE or settings.DEEPSEEK_API_BASE
        else:
            self.api_base = settings.DEEPSEEK_API_BASE or settings.DOUBAO_API_BASE

        if model:
            self.model = model
        elif provider == "doubao":
            self.model = settings.DOUBAO_MODEL or settings.REACT_LLM_MODEL
        else:
            self.model = settings.REACT_LLM_MODEL or "deepseek-chat"

    @staticmethod
    async def from_user_config(user_id: int, db) -> "DeepSeekClient":
        """根据用户激活的 AI 配置构建客户端，若无配置则用系统默认。"""
        from sqlalchemy import select
        from app.models.ai_config import UserAIConfig

        result = await db.execute(
            select(UserAIConfig).where(
                UserAIConfig.user_id == user_id,
                UserAIConfig.is_active.is_(True),
            ).limit(1)
        )
        cfg = result.scalar_one_or_none()
        if cfg:
            return DeepSeekClient(api_key=cfg.api_key, api_base=cfg.api_base, model=cfg.model_name)
        return DeepSeekClient()

    async def chat_completion(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.7,
        max_tokens: int = 2000,
        response_format: Optional[Dict[str, Any]] = None,
    ) -> str:
        """
        对话补全

        Args:
            messages: 消息列表
            temperature: 温度参数
            max_tokens: 最大 token 数

        Returns:
            回复文本
        """
        if not self.api_key:
            raise ValueError("主力 LLM API Key 未配置")

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }

        if response_format is not None:
            payload["response_format"] = response_format

        timeout = httpx.Timeout(connect=200.0, read=1800.0, write=600.0, pool=200.0)

        # 用户环境要求“无代理”：忽略任何 HTTP(S)_PROXY/ALL_PROXY。
        async with httpx.AsyncClient(timeout=timeout, trust_env=False) as client:
            last_exc: Optional[Exception] = None
            for attempt in range(3):
                try:
                    response = await client.post(
                        f"{self.api_base}/chat/completions",
                        headers=headers,
                        json=payload,
                    )
                    response.raise_for_status()
                    last_exc = None
                    break
                except httpx.HTTPStatusError as e:
                    body = ""
                    try:
                        body = e.response.text
                    except Exception:
                        body = "(no response body)"
                    raise ValueError(f"DeepSeek API HTTP {e.response.status_code}: {body}") from e
                except (httpx.ReadTimeout, httpx.ConnectTimeout, httpx.ConnectError, httpx.RemoteProtocolError) as e:
                    last_exc = e
                    await asyncio.sleep(1.5 * (attempt + 1))
                except httpx.RequestError as e:
                    last_exc = e
                    break

            if last_exc is not None:
                raise ValueError(f"DeepSeek API request error: {str(last_exc)}") from last_exc

            result = response.json()
            return result["choices"][0]["message"]["content"]

    async def chat_completion_with_tools(
        self,
        messages: List[Dict[str, Any]],
        tools: List[Dict[str, Any]],
        tool_choice: str = "auto",
        temperature: float = 0.2,
        max_tokens: int = 2000,
    ) -> Dict[str, Any]:
        """
        带 function calling 的对话补全，返回完整 message（含 tool_calls 或 content）。
        """
        if not self.api_key:
            raise ValueError("主力 LLM API Key 未配置")

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": self.model,
            "messages": messages,
            "tools": tools,
            "tool_choice": tool_choice,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        timeout = httpx.Timeout(connect=20.0, read=180.0, write=60.0, pool=20.0)
        async with httpx.AsyncClient(timeout=timeout, trust_env=False) as client:
            last_exc: Optional[Exception] = None
            for attempt in range(3):
                try:
                    response = await client.post(
                        f"{self.api_base}/chat/completions",
                        headers=headers,
                        json=payload,
                    )
                    response.raise_for_status()
                    last_exc = None
                    break
                except httpx.HTTPStatusError as e:
                    body = ""
                    try:
                        body = e.response.text
                    except Exception:
                        body = "(no response body)"
                    raise ValueError(
                        f"DeepSeek API HTTP {e.response.status_code}: {body}"
                    ) from e
                except (
                    httpx.ReadTimeout,
                    httpx.ConnectTimeout,
                    httpx.ConnectError,
                    httpx.RemoteProtocolError,
                ) as e:
                    last_exc = e
                    await asyncio.sleep(1.5 * (attempt + 1))
                except httpx.RequestError as e:
                    last_exc = e
                    break
            if last_exc is not None:
                raise ValueError(
                    f"DeepSeek API request error: {str(last_exc)}"
                ) from last_exc
            result = response.json()
            return result["choices"][0]["message"]

    @staticmethod
    def _extract_json_object(text: str) -> Optional[str]:
        """从文本中提取第一个完整 JSON 对象（基于花括号配对）。

        用于兜底：当模型输出混入了说明文字/Markdown 时，正则可能误伤。
        """

        s = (text or "").strip()
        start = s.find("{")
        if start < 0:
            return None

        depth = 0
        in_string = False
        escape = False
        for i in range(start, len(s)):
            ch = s[i]

            if in_string:
                if escape:
                    escape = False
                elif ch == "\\":
                    escape = True
                elif ch == '"':
                    in_string = False
                continue

            if ch == '"':
                in_string = True
                continue

            if ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    return s[start : i + 1]

        return None

    async def analyze_dishes(self, dish_names: List[str], user_allergies: Optional[List[str]] = None) -> Dict:
        """
分析菜品信息"""
        dish_block = "\n".join(f"{i + 1}. {dish}" for i, dish in enumerate(dish_names))
        allergy_text = ", ".join(user_allergies) if user_allergies else "无"

        # NOTE: Don't use an f-string containing unescaped `{}` for the JSON example.
        prompt = (
            "请分析以下菜品的详细信息：\n\n"
            f"菜品列表：\n{dish_block}\n\n"
            f"用户过敏源：{allergy_text}\n\n"
            "请提供：\n"
            "1. 每道菜的主要食材和配料\n"
            "2. 可能的过敏原（海鲜、花生、麸质、蛋奶等）\n"
            "3. 大致热量估算（kcal/份）\n"
            "4. 健康标签（低糖、低脂、高蛋白等）\n\n"
            "请以 JSON 格式返回，格式如下：\n"
            "{\n"
            '  "dishes": [\n'
            "    {\n"
            '      "name": "菜品名",\n'
            '      "ingredients": ["食材1", "食材2"],\n'
            '      "allergens": ["过敏原1"],\n'
            '      "calories": 估算热量,\n'
            '      "tags": ["标签1", "标签2"]\n'
            "    }\n"
            "  ]\n"
            "}\n"
        )

        messages = [{"role": "user", "content": prompt}]
        response = await self.chat_completion(
            messages,
            temperature=0.3,
            response_format={"type": "json_object"},
        )

        import json

        try:
            return json.loads(response)
        except json.JSONDecodeError:
            extracted = self._extract_json_object(response)
            if extracted:
                try:
                    return json.loads(extracted)
                except json.JSONDecodeError as e:
                    preview = (response or "")[:400].replace("\n", " ")
                    raise ValueError(f"DeepSeek returned invalid JSON (preview): {preview}") from e

        return {"dishes": []}

    async def analyze_dishes_map(
        self,
        dish_names: List[str],
        user_allergies: Optional[List[str]] = None,
    ) -> Dict[str, Dict[str, Any]]:
        """按菜名返回简化结构。

        返回示例：
        {
          "宫保鸡丁": {"ingredients": [...], "allergens": [...], "calories": 320, "tags": [...]},
          ...
        }
        """

        names = [n.strip() for n in (dish_names or []) if isinstance(n, str) and n.strip()]
        if not names:
            return {}

        dish_block = "\n".join(f"- {n}" for n in names)
        allergy_text = ", ".join(user_allergies) if user_allergies else "无"

        prompt = (
            "请分析以下菜品，并严格只输出一个 JSON 对象（不要 Markdown、不要代码块、不要解释文字）。\n\n"
            f"菜品列表：\n{dish_block}\n\n"
            f"用户过敏原：{allergy_text}\n\n"
            "输出 JSON 结构要求：\n"
            "- 顶层必须是对象（dict），每个 key 是菜品名（与输入一致）\n"
            "- value 只能包含 4 个字段：ingredients(数组)、allergens(数组)、calories(数字)、tags(数组)\n"
            "- 不要输出任何其他字段\n\n"
            "示例：\n"
            "{\n"
            "  \"宫保鸡丁\": {\"ingredients\": [\"鸡肉\"], \"allergens\": [\"花生\"], \"calories\": 320, \"tags\": [\"高蛋白\"]}\n"
            "}\n"
        )

        response = await self.chat_completion(
            [{"role": "user", "content": prompt}],
            temperature=0.2,
            response_format={"type": "json_object"},
        )

        import json

        try:
            data = json.loads(response)
        except json.JSONDecodeError:
            extracted = self._extract_json_object(response)
            if not extracted:
                return {}
            data = json.loads(extracted)

        if not isinstance(data, dict):
            return {}

        # 轻量清洗：只保留要求的四个字段
        def _to_str_list(val: Any) -> List[str]:
            if isinstance(val, list):
                items: List[str] = []
                for x in val:
                    if isinstance(x, str) and x.strip():
                        items.append(x.strip())
                return items
            if isinstance(val, str):
                s = val.strip()
                if not s:
                    return []
                # Split by common Chinese/English separators
                for sep in ["、", "，", ",", ";", "；", "|", "/"]:
                    s = s.replace(sep, ",")
                parts = [p.strip() for p in s.split(",")]
                return [p for p in parts if p]
            return []

        def _to_number(val: Any) -> Optional[float]:
            if isinstance(val, (int, float)):
                return float(val)
            if isinstance(val, str):
                s = val.strip().lower()
                if not s:
                    return None
                # keep digits/decimal only
                import re
                m = re.search(r"(\d+(?:\.\d+)?)", s)
                if m:
                    try:
                        return float(m.group(1))
                    except Exception:
                        return None
            return None

        out: Dict[str, Dict[str, Any]] = {}
        for k, v in data.items():
            if not isinstance(k, str) or not isinstance(v, dict):
                continue
            out[k] = {
                "ingredients": _to_str_list(v.get("ingredients")),
                "allergens": _to_str_list(v.get("allergens")),
                "calories": _to_number(v.get("calories")),
                "tags": _to_str_list(v.get("tags")),
            }
        return out
    
    async def analyze_dishes_enhanced(
        self,
        dish_names: List[str],
        allergies: Optional[List[str]] = None,
        preferences: Optional[List[str]] = None,
        daily_status: Optional[Dict] = None,
        include_calories_per_100g: bool = True,
        user_context_snippet: Optional[str] = None,
    ) -> Dict[str, Dict[str, Any]]:
        """
        增强版菜品分析（包含每100g卡路里）
        
        Args:
            dish_names: 菜品名称列表
            allergies: 用户过敏源
            preferences: 用户偏好
            daily_status: 当天状态
            include_calories_per_100g: 是否包含每100g卡路里
            
        Returns:
            菜品分析结果字典
        """
        names = [n.strip() for n in (dish_names or []) if isinstance(n, str) and n.strip()]
        if not names:
            return {}

        dish_block = "\n".join(f"- {n}" for n in names)
        allergy_text = ", ".join(allergies) if allergies else "无"
        pref_text = ", ".join(preferences) if preferences else "无特殊偏好"
        
        # 构建状态文本
        status_text = "无特殊状态"
        if daily_status and daily_status.get("status_list"):
            status_text = ", ".join(daily_status["status_list"])

        # 用户个性化知识库上下文
        context_block = ""
        if user_context_snippet:
            context_block = f"\n{user_context_snippet}\n\n"

        prompt = (
            "请分析以下菜品的详细营养信息，并严格只输出一个 JSON 对象（不要 Markdown、不要代码块、不要解释文字）。\n\n"
            f"{context_block}"
            f"菜品列表：\n{dish_block}\n\n"
            f"用户过敏原：{allergy_text}\n"
            f"用户偏好：{pref_text}\n"
            f"当天状态：{status_text}\n\n"
            "输出 JSON 结构要求：\n"
            "- 顶层必须是对象（dict），每个 key 是菜品名（与输入一致）\n"
            "- value 必须包含以下字段：\n"
            "  * ingredients (数组): 主要食材\n"
            "  * allergens (数组): 可能的过敏原\n"
            "  * calories (数字): 估算热量（千卡/份，**必须是有效数字，不能为0或null**）\n"
            "  * calories_per_100g (数字): 每100克的卡路里（必须是有效数字）\n"
            "  * macros_g (对象): 营养素，格式 {\"protein\": 数字, \"carbs\": 数字, \"fat\": 数字}\n"
            "  * tags (数组): 健康标签（如：高蛋白、低脂、清淡、易消化等）\n"
            "  * score (数字): 0-1之间的推荐分数\n\n"
            "**重要提示 - 卡路里估算：**\n"
            "- 请根据菜品类型、烹饪方式、食材给出合理的卡路里估算\n"
            "- 参考范围：\n"
            "  * 清淡蔬菜类：50-150千卡/份\n"
            "  * 豆制品类：150-300千卡/份\n"
            "  * 鱼虾海鲜类：200-400千卡/份\n"
            "  * 禽肉类：250-450千卡/份\n"
            "  * 猪肉/牛肉类：300-600千卡/份\n"
            "  * 油炸类：400-800千卡/份\n"
            "  * 主食类：米饭150千卡/碗，面条300千卡/份\n"
            "- 每道菜的 calories 字段**不能为0或null**，必须是合理的正数\n\n"
            "注意：\n"
            "- 根据用户的当天状态调整推荐分数和标签\n"
            "- 如果用户生病，推荐清淡易消化的菜品（score较高）\n"
            "- 如果是训练日，推荐高蛋白菜品（score较高）\n"
            "- 如果熬夜或工作繁忙，推荐高能量菜品（score较高）\n\n"
            "示例：\n"
            "{\n"
            "  \"宫保鸡丁\": {\n"
            "    \"ingredients\": [\"鸡肉\", \"花生\", \"干辣椒\"],\n"
            "    \"allergens\": [\"花生\"],\n"
            "    \"calories\": 380,\n"
            "    \"calories_per_100g\": 190,\n"
            "    \"macros_g\": {\"protein\": 22, \"carbs\": 15, \"fat\": 26},\n"
            "    \"tags\": [\"高蛋白\", \"辣\", \"川菜\"],\n"
            "    \"score\": 0.75\n"
            "  },\n"
            "  \"清炒西兰花\": {\n"
            "    \"ingredients\": [\"西兰花\", \"蒜\"],\n"
            "    \"allergens\": [],\n"
            "    \"calories\": 80,\n"
            "    \"calories_per_100g\": 40,\n"
            "    \"macros_g\": {\"protein\": 4, \"carbs\": 8, \"fat\": 3},\n"
            "    \"tags\": [\"低脂\", \"清淡\", \"高纤维\"],\n"
            "    \"score\": 0.9\n"
            "  }\n"
            "}\n"
        )

        response = await self.chat_completion(
            [{"role": "user", "content": prompt}],
            temperature=0.3,
            response_format={"type": "json_object"},
        )

        import json

        try:
            data = json.loads(response)
        except json.JSONDecodeError:
            extracted = self._extract_json_object(response)
            if not extracted:
                return {}
            data = json.loads(extracted)

        if not isinstance(data, dict):
            return {}

        # 清洗和标准化数据
        def _to_str_list(val: Any) -> List[str]:
            if isinstance(val, list):
                return [str(x).strip() for x in val if x]
            if isinstance(val, str):
                s = val.strip()
                if not s:
                    return []
                for sep in ["、", "，", ",", ";", "；"]:
                    s = s.replace(sep, ",")
                return [p.strip() for p in s.split(",") if p.strip()]
            return []

        def _to_number(val: Any) -> Optional[float]:
            if isinstance(val, (int, float)):
                return float(val)
            if isinstance(val, str):
                import re
                m = re.search(r"(\d+(?:\.\d+)?)", val.strip())
                if m:
                    try:
                        return float(m.group(1))
                    except Exception:
                        return None
            return None

        out: Dict[str, Dict[str, Any]] = {}
        for k, v in data.items():
            if not isinstance(k, str) or not isinstance(v, dict):
                continue
            
            macros = {}
            if isinstance(v.get("macros_g"), dict):
                macros = {
                    "protein": _to_number(v["macros_g"].get("protein")) or 0,
                    "carbs": _to_number(v["macros_g"].get("carbs")) or 0,
                    "fat": _to_number(v["macros_g"].get("fat")) or 0,
                }
            
            result = {
                "ingredients": _to_str_list(v.get("ingredients")),
                "allergens": _to_str_list(v.get("allergens")),
                "calories": _to_number(v.get("calories")),
                "calories_per_100g": _to_number(v.get("calories_per_100g")),
                "tags": _to_str_list(v.get("tags")),
                "macros_g": macros,
                "score": _to_number(v.get("score")) or 0.5,
            }
            
            out[k] = result

        return out

    async def analyze_menu(
        self,
        dishes: List[Dict[str, str]],
        user_allergies: Optional[List[str]] = None,
        user_tags: Optional[List[str]] = None,
        dietary_preferences: Optional[List[str]] = None,
        daily_status: Optional[Dict[str, Any]] = None,
    ) -> Dict:
        """结合用户档案和每日状态对菜单做营养/过敏原/推荐分析。

        返回严格 JSON（无 markdown），用于后端合并到结构化响应。
        """

        allergy_text = ", ".join(user_allergies) if user_allergies else "无"
        tag_text = ", ".join(user_tags) if user_tags else "无"
        pref_text = ", ".join(dietary_preferences) if dietary_preferences else "无"

        # 处理每日状态信息
        status_context = ""
        if daily_status:
            status_list = daily_status.get("status_list", [])
            mood = daily_status.get("mood")
            energy = daily_status.get("energy_level")
            special = daily_status.get("special_needs")
            
            parts = []
            if status_list:
                parts.append(f"当前状态标签: {', '.join(status_list)}")
            if mood:
                parts.append(f"心情: {mood}")
            if energy:
                parts.append(f"能量水平: {energy}/10")
            if special:
                parts.append(f"特殊需求: {special}")
            
            if parts:
                status_context = "【用户今日实时状态（极重要，请据此调整推荐逻辑）】\n- " + "\n- ".join(parts) + "\n"
                
                # 针对特定状态的引导
                guidance = []
                status_str = " ".join(status_list).lower()
                if "生病" in status_str or "感冒" in status_str or "胃痛" in status_str:
                    guidance.append("用户身体不适，请严格优先推荐清淡、易消化、温热的食物，避开辛辣、油腻、生冷、刺激性菜品。")
                if "训练日" in status_str or "运动" in status_str:
                    guidance.append("今天是训练日，请优先推荐高蛋白、含适量优质碳水的食物以补充能量和修复肌肉。")
                if "熬夜" in status_str or "加班" in status_str:
                    guidance.append("用户熬夜或加班，请优先推荐清爽、富含维生素、能缓解疲劳的食物，避免重油重盐增加负担。")
                if "聚餐" in status_str:
                    guidance.append("用户晚上有聚餐，建议当前这餐选择低热量、高纤维的轻食以平衡全天摄入。")
                
                if guidance:
                    status_context += "\n提示引导：\n" + "\n".join(guidance) + "\n"

        # Provide menu context (name/category/price/description) to improve reasoning.
        dish_lines: List[str] = []
        for i, d in enumerate(dishes):
            name = (d.get("name") or "").strip()
            if not name:
                continue
            category = (d.get("category") or "").strip()
            price = (d.get("price") or "").strip()
            desc = (d.get("description") or "").strip()
            dish_lines.append(
                f"{i + 1}. 名称: {name} | 分类: {category or '未知'} | 价格: {price or '未知'} | 描述: {desc or '无'}"
            )
        dish_block = "\n".join(dish_lines) if dish_lines else "(无菜品)"

        prompt = (
            "你是一个餐饮健康助手，需要在不泄露用户隐私的前提下给出建议。\n"
            "请严格遵守：只输出一个 JSON 对象（不要 Markdown、不要代码块、不要解释文字）。\n\n"
            "【用户隐私档案（仅用于内部判断，不要逐字复述到输出）】\n"
            f"- 用户过敏原: {allergy_text}\n"
            f"- 健康标签偏好: {tag_text}\n"
            f"- 饮食偏好/忌口: {pref_text}\n\n"
            f"{status_context}\n"
            "【菜单菜品】\n"
            f"{dish_block}\n\n"
            "【你需要产出】\n"
            "1) 对每道菜推断：主要食材/配料（ingredients，尽量具体）、可能过敏原（allergens）\n"
            "2) 营养估算：热量区间 calories_kcal_range=[min,max]（整数），以及可选 macros_g={protein_g,fat_g,carbs_g}、sodium_mg_range、sugar_g_range\n"
            "3) 结合用户过敏原、健康标签及今日实时状态，给出推荐分数 recommendation_score (0-1) 与推荐理由 recommendation_reason（1-2 句）。"
            "推荐理由应体现对用户今日状态的关怀（如：'考虑到您今天身体不适，这道菜清淡易消化...'）。\n"
            "4) 过敏风险：如果命中用户过敏原，必须给出 warning_severity=high 且 highlight=red，并写 warning_message（简短明确）\n"
            "5) 在 recommendations 输出 3-5 道最适合的菜（按 score 降序），每项给 name、reason、calories_kcal_range\n\n"
            "【输出 JSON 结构（必须完全一致，不可增删顶层字段）】\n"
            "{\n"
            "  \"dishes\": [\n"
            "    {\n"
            "      \"name\": \"\",\n"
            "      \"ingredients\": [],\n"
            "      \"allergens\": [],\n"
            "      \"tags\": [],\n"
            "      \"nutrition\": {\n"
            "        \"calories_kcal_range\": [0, 0],\n"
            "        \"macros_g\": {\"protein_g\": 0, \"fat_g\": 0, \"carbs_g\": 0},\n"
            "        \"sodium_mg_range\": [0, 0],\n"
            "        \"sugar_g_range\": [0, 0]\n"
            "      },\n"
            "      \"recommendation_score\": 0.0,\n"
            "      \"recommendation_reason\": \"\",\n"
            "      \"warning_severity\": \"none\",\n"
            "      \"highlight\": \"none\",\n"
            "      \"warning_message\": \"\"\n"
            "    }\n"
            "  ],\n"
            "  \"recommendations\": [\n"
            "    {\"name\": \"\", \"reason\": \"\", \"calories_kcal_range\": [0, 0]}\n"
            "  ]\n"
            "}\n"
        )

        messages = [{"role": "user", "content": prompt}]
        response = await self.chat_completion(
            messages,
            temperature=0.2,
            response_format={"type": "json_object"},
        )

        import json

        try:
            return json.loads(response)
        except json.JSONDecodeError:
            extracted = self._extract_json_object(response)
            if extracted:
                try:
                    return json.loads(extracted)
                except json.JSONDecodeError as e:
                    preview = (response or "")[:400].replace("\n", " ")
                    raise ValueError(f"DeepSeek returned invalid JSON (preview): {preview}") from e

        return {"dishes": [], "recommendations": []}

class AMapWeatherClient:
    """高德天气API客户端"""
    
    def __init__(self):
        self.api_key = settings.AMAP_API_KEY
        self.api_base = "https://restapi.amap.com/v3"
        
    async def get_city_code(self, city_name: str) -> Optional[str]:
        """根据城市名称获取城市编码"""
        if not self.api_key:
            print("AMAP_API_KEY 未配置，使用模拟数据")
            city_codes = {
                "苏州": "320500", "上海": "310000", "北京": "110000",
                "杭州": "330100", "南京": "320100", "成都": "510100",
                "西安": "610100", "重庆": "500000", "广州": "440100",
                "深圳": "440300",
            }
            return city_codes.get(city_name, "320500")
        
        try:
            async with httpx.AsyncClient(timeout=1000.0) as client:
                response = await client.get(
                    f"{self.api_base}/config/district",
                    params={
                        "key": self.api_key,
                        "keywords": city_name,
                        "subdistrict": 0,
                    }
                )
                response.raise_for_status()
                data = response.json()
                
                if data["status"] == "1" and data["districts"]:
                    return data["districts"][0]["adcode"]
                return None
        except Exception as e:
            print(f"获取城市编码失败: {e}")
            return None
    
    async def get_weather_forecast(self, city_name: str, start_date: date, end_date: date) -> Dict[str, Any]:
        """获取天气预报"""
        city_code = await self.get_city_code(city_name)
        if not city_code:
            return self._get_mock_weather(city_name, start_date, end_date)
        
        if not self.api_key:
            print("AMAP_API_KEY 未配置，使用模拟天气数据")
            return self._get_mock_weather(city_name, start_date, end_date)
        
        try:
            async with httpx.AsyncClient(timeout=1000.0) as client:
                response = await client.get(
                    f"{self.api_base}/weather/weatherInfo",
                    params={
                        "key": self.api_key,
                        "city": city_code,
                        "extensions": "all",
                    }
                )
                response.raise_for_status()
                data = response.json()
                
                if data["status"] == "1" and "forecasts" in data:
                    forecast_data = data["forecasts"][0]
                    return self._parse_weather_data(forecast_data, start_date, end_date)
                else:
                    return self._get_mock_weather(city_name, start_date, end_date)
                    
        except Exception as e:
            print(f"获取天气预报失败: {e}")
            return self._get_mock_weather(city_name, start_date, end_date)
    
    def _parse_weather_data(self, forecast_data: Dict, start_date: date, end_date: date) -> Dict[str, Any]:
        """解析高德天气API返回的数据"""
        casts = forecast_data.get("casts", [])
        days_count = (end_date - start_date).days + 1
        weather_details = []
        total_rain_prob = 0
        rainy_days = 0
        
        for i in range(min(days_count, len(casts))):
            cast = casts[i]
            current_date = start_date + timedelta(days=i)
            weather_type = cast.get("dayweather", "晴")
            has_rain = any(keyword in weather_type for keyword in ["雨", "雪", "雹"])
            rain_prob = self._estimate_rain_probability(weather_type)
            total_rain_prob += rain_prob
            if has_rain:
                rainy_days += 1
            
            weather_details.append({
                "date": current_date.strftime("%Y-%m-%d"),
                "weather_type": weather_type,
                "temperature_range": f"{cast.get('nighttemp', '15')}~{cast.get('daytemp', '25')}℃",
                "rain_probability": rain_prob,
                "wind_level": cast.get("daywind", "微风"),
            })
        
        avg_rain_prob = int(total_rain_prob / days_count) if days_count > 0 else 0
        recommendation = self._generate_weather_recommendation(avg_rain_prob, rainy_days, days_count)
        
        return {
            "destination": forecast_data.get("city", "未知"),
            "forecast_days": weather_details,
            "overall_rain_probability": avg_rain_prob,
            "recommendation": recommendation,
            "has_rainy_days": rainy_days > 0,
        }
    
    def _estimate_rain_probability(self, weather_type: str) -> int:
        """根据天气类型估算降雨概率"""
        if "暴雨" in weather_type or "大雨" in weather_type:
            return 90
        elif "中雨" in weather_type:
            return 70
        elif "小雨" in weather_type or "阵雨" in weather_type:
            return 50
        elif "雷阵雨" in weather_type:
            return 60
        elif "雨夹雪" in weather_type or "雪" in weather_type:
            return 70
        elif "阴" in weather_type:
            return 30
        elif "多云" in weather_type:
            return 15
        elif "晴" in weather_type:
            return 5
        else:
            return 20
    
    def _generate_weather_recommendation(self, avg_rain_prob: int, rainy_days: int, total_days: int) -> str:
        """生成天气建议"""
        if avg_rain_prob < 30:
            return f"未来{total_days}天天气良好，适合户外活动，建议安排户外景点游览。"
        elif avg_rain_prob < 50:
            return f"未来{total_days}天有{rainy_days}天可能有降雨，建议准备雨具，可考虑室内外活动结合。"
        elif avg_rain_prob < 70:
            return f"未来{total_days}天降雨概率较高（{avg_rain_prob}%），建议优先安排室内活动，准备好雨具。"
        else:
            return f"未来{total_days}天大概率降雨（{avg_rain_prob}%），强烈建议以室内景点为主，做好雨天出行准备。"
    
    def _get_mock_weather(self, city_name: str, start_date: date, end_date: date) -> Dict[str, Any]:
        """获取模拟天气数据（API未配置时使用）"""
        days_count = (end_date - start_date).days + 1
        weather_details = []
        
        for i in range(days_count):
            current_date = start_date + timedelta(days=i)
            weather_type = "晴" if i % 3 != 2 else "多云"
            rain_prob = 5 if weather_type == "晴" else 20
            
            weather_details.append({
                "date": current_date.strftime("%Y-%m-%d"),
                "weather_type": weather_type,
                "temperature_range": "15~25℃",
                "rain_probability": rain_prob,
                "wind_level": "微风",
            })
        
        return {
            "destination": city_name,
            "forecast_days": weather_details,
            "overall_rain_probability": 15,
            "recommendation": f"未来{days_count}天天气良好，适合户外活动（模拟数据）。",
            "has_rainy_days": False,
        }
