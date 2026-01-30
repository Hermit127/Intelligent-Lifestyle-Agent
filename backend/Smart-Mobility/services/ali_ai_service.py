"""
阿里云AI大模型服务调用模块
支持通义千问等模型
"""
import json
import logging
from typing import Dict, Any, Optional
import httpx
from pydantic import BaseModel

logger = logging.getLogger(__name__)

class AliAIConfig(BaseModel):
    """阿里云AI配置"""
    api_key: str
    api_endpoint: str = "https://dashscope.aliyuncs.com/api/v1/services/aigc/text-generation/generation"
    model: str = "qwen-turbo"  # 默认使用通义千问Turbo
    timeout: int = 300

class AliAIService:
    """阿里云AI服务类"""
    
    def __init__(self, config: AliAIConfig):
        self.config = config
        self.headers = {
            "Authorization": f"Bearer {config.api_key}",
            "Content-Type": "application/json"
        }
    
    async def generate_text(self, prompt: str, system_prompt: str = None, **kwargs) -> Optional[str]:
        """
        调用阿里云AI大模型生成文本
        
        Args:
            prompt: 用户输入的提示词
            system_prompt: 可选的系统提示词，默认为出行助手
            **kwargs: 其他参数
            
        Returns:
            模型生成的文本
        """
        try:
            # 使用传入的系统提示词或默认值
            if system_prompt is None:
                system_prompt = "你是一个智能出行助手，帮助用户规划出行、查询天气、购买票务等。"
            
            # 构建请求数据
            request_data = {
                "model": kwargs.get("model", self.config.model),
                "input": {
                    "messages": [
                        {
                            "role": "system",
                            "content": system_prompt
                        },
                        {
                            "role": "user",
                            "content": prompt
                        }
                    ]
                },
                "parameters": {
                    "result_format": "message",
                    "max_tokens": kwargs.get("max_tokens", 2000),
                    "temperature": kwargs.get("temperature", 0.7),
                    "top_p": kwargs.get("top_p", 0.8)
                }
            }
            
            # 调用阿里云API
            async with httpx.AsyncClient(timeout=self.config.timeout) as client:
                response = await client.post(
                    self.config.api_endpoint,
                    headers=self.headers,
                    json=request_data
                )
                
                if response.status_code == 200:
                    result = response.json()
                    if "output" in result and "choices" in result["output"]:
                        return result["output"]["choices"][0]["message"]["content"]
                    else:
                        logger.error(f"API返回格式异常: {result}")
                        return None
                else:
                    logger.error(f"API调用失败: {response.status_code}, {response.text}")
                    return None
                    
        except Exception as e:
            logger.error(f"调用AI服务异常: {e}")
            return None
    
    async def smart_mobility_search(self, query: str, context: Dict[str, Any] = None) -> Dict[str, Any]:
        """
        智能出行专用搜索
        
        Args:
            query: 用户查询
            context: 上下文信息（如位置、偏好等）
            
        Returns:
            结构化搜索结果
        """
        # 构建智能出行专用提示词
        system_prompt = """
        你是一个智能出行助手，请根据用户查询提供以下信息：
        1. 分析查询意图（天气查询、路线规划、票务购买等）
        2. 提取关键信息（地点、时间、偏好等）
        3. 提供结构化建议
        
        请以JSON格式返回，包含以下字段：
        - intent: 查询意图
        - extracted_info: 提取的关键信息
        - suggestions: 具体建议
        - follow_up_questions: 可能需要追问的问题
        """
        
        user_prompt = f"用户查询: {query}\n"
        if context:
            user_prompt += f"上下文: {json.dumps(context)}\n"
        
        # 调用AI模型
        response = await self.generate_text(
            prompt=user_prompt,
            system_prompt=system_prompt
        )
        
        # 解析响应
        try:
            if response:
                # 尝试提取JSON部分
                json_start = response.find('{')
                json_end = response.rfind('}') + 1
                if json_start != -1 and json_end != 0:
                    json_str = response[json_start:json_end]
                    result = json.loads(json_str)
                    return result
        except json.JSONDecodeError:
            logger.warning(f"无法解析AI响应为JSON: {response}")
        
        # 如果无法解析为JSON，返回原始响应
        return {
            "intent": "general",
            "extracted_info": {},
            "suggestions": response or "无法处理您的查询",
            "follow_up_questions": []
        }