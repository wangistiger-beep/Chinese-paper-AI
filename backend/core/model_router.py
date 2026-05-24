"""
LLM 模型路由

根据任务类型智能选择合适的 LLM 模型：
- writing    → 写作模型（长文生成，高质量）
- analysis   → 分析模型（逻辑推理，结构化输出）
- polishing  → 润色模型（语言优化，格式调整）
- citation   → 引用模型（格式校验，快速处理）
- default    → 默认模型（通用轻量任务）

支持：
- OpenAI 兼容 API
- Mock 模式（测试用，返回预设回复）
- 自动重试与超时
"""

import asyncio
import logging
from typing import Optional

import httpx

from .config import get_config, LLMConfig

logger = logging.getLogger(__name__)


# 任务类型定义
TaskType = str  # "writing" | "analysis" | "polishing" | "citation" | "default"


class ModelRouter:
    """LLM 模型路由器"""

    def __init__(self, config: Optional[LLMConfig] = None):
        self._config = config or get_config().llm
        self._client: Optional[httpx.AsyncClient] = None

    async def _get_client(self) -> httpx.AsyncClient:
        """获取或创建 HTTP 客户端"""
        if self._client is None:
            self._client = httpx.AsyncClient(
                base_url=self._config.api_base,
                headers={
                    "Authorization": f"Bearer {self._config.api_key}",
                    "Content-Type": "application/json",
                },
                timeout=self._config.timeout,
            )
        return self._client

    def _get_model(self, task_type: str) -> str:
        """根据任务类型获取模型名"""
        return self._config.model_map.get(
            task_type,
            self._config.model_map.get("default", "gpt-4o-mini"),
        )

    async def generate(
        self,
        prompt: str,
        task_type: str = "default",
        system_prompt: Optional[str] = None,
        max_tokens: Optional[int] = None,
        temperature: Optional[float] = None,
    ) -> str:
        """
        调用 LLM 生成文本

        Args:
            prompt: 用户提示词
            task_type: 任务类型
            system_prompt: 系统提示词
            max_tokens: 最大token数
            temperature: 采样温度

        Returns:
            LLM 生成的文本
        """
        if self._config.mock_mode:
            return self._mock_generate(prompt, task_type)

        model = self._get_model(task_type)
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        payload = {
            "model": model,
            "messages": messages,
            "max_tokens": max_tokens or self._config.max_tokens,
            "temperature": temperature or self._config.temperature,
        }

        logger.info(f"LLM 请求: model={model}, task_type={task_type}, prompt_len={len(prompt)}")

        for attempt in range(self._config.max_retry_count if hasattr(self._config, 'max_retry_count') else 3):
            try:
                client = await self._get_client()
                response = await client.post("/chat/completions", json=payload)
                response.raise_for_status()
                data = response.json()

                content = data["choices"][0]["message"]["content"]
                logger.info(f"LLM 响应: model={model}, tokens={data.get('usage', {}).get('total_tokens', '?')}")
                return content

            except httpx.HTTPStatusError as e:
                logger.error(f"LLM HTTP 错误 (尝试 {attempt + 1}): {e.response.status_code}")
                if attempt == self._config.max_retry_count - 1:
                    raise
                await asyncio.sleep(2 ** attempt)

            except httpx.RequestError as e:
                logger.error(f"LLM 请求错误 (尝试 {attempt + 1}): {e}")
                if attempt == self._config.max_retry_count - 1:
                    raise
                await asyncio.sleep(2 ** attempt)

        raise RuntimeError("LLM 调用失败: 已达最大重试次数")

    async def generate_with_retry(
        self,
        prompt: str,
        task_type: str = "default",
        max_retries: int = 3,
        **kwargs,
    ) -> str:
        """带重试的生成方法"""
        last_error = None
        for i in range(max_retries):
            try:
                return await self.generate(prompt, task_type, **kwargs)
            except Exception as e:
                last_error = e
                logger.warning(f"生成失败 (尝试 {i + 1}/{max_retries}): {e}")
                if i < max_retries - 1:
                    await asyncio.sleep(2 ** i)
        raise last_error or RuntimeError("LLM 生成失败")

    def _mock_generate(self, prompt: str, task_type: str) -> str:
        """Mock 模式生成（测试用）"""
        mock_responses = {
            "writing": "【Mock写作输出】这是一段模拟的论文正文内容，涵盖引言、文献综述、研究方法等章节。",
            "analysis": "【Mock分析输出】数据分析结果：核心变量呈显著正相关（r=0.78, p<0.01）。",
            "polishing": "【Mock润色输出】原文已优化：修正语法错误3处，改善句式结构5处，调整格式2处。",
            "citation": "【Mock引用输出】引用校验完成：共检测12条引用，格式符合GB7714标准。",
            "default": "【Mock默认输出】这是一段模拟的LLM生成文本。",
        }
        logger.info(f"Mock LLM: task_type={task_type}")
        return mock_responses.get(task_type, mock_responses["default"])

    async def close(self) -> None:
        """关闭 HTTP 客户端"""
        if self._client:
            await self._client.aclose()
            self._client = None


# 全局单例
_router: Optional[ModelRouter] = None


def get_router() -> ModelRouter:
    """获取模型路由器单例"""
    global _router
    if _router is None:
        _router = ModelRouter()
    return _router


def reset_router() -> None:
    """重置路由器（测试用）"""
    global _router
    _router = None