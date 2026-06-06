"""ResGenie LLM服务模块

该模块提供统一的LLM调用接口，支持多种LLM后端：
- Ollama（本地部署，主要使用）
- GLM（云端API，备用方案）

特性：
- 统一的调用接口
- 自动重试和容错机制
- 多模型支持
- 请求超时控制
- 详细的日志记录
"""
import time
from enum import Enum
from typing import List, Optional, Any

from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage
from langchain_ollama import OllamaLLM
from langchain_openai import ChatOpenAI

from ..core.config import settings
from ..core.logging import get_logger


logger = get_logger(__name__)


class LLMProvider(str, Enum):
    """LLM服务提供商枚举
    
    Attributes:
        OLLAMA: 本地Ollama服务
        GLM: GLM云端API
    """
    OLLAMA = "Ollama"
    GLM = "GLM"


class LLMServiceError(Exception):
    """LLM服务异常基类"""
    
    def __init__(self, message: str, provider: Optional[str] = None, original_error: Optional[Exception] = None):
        self.provider = provider
        self.message = message
        self.original_error = original_error
        logger.error(self._format_message())
        super().__init__(self._format_message())
    
    def _format_message(self) -> str:
        parts = []
        if self.provider:
            parts.append(f"[{self.provider}]")
        parts.append(self.message)
        if self.original_error:
            parts.append(f"原因: {str(self.original_error)}")
        return " | ".join(parts)


class LLMConnectionError(LLMServiceError):
    """LLM连接异常"""
    pass


class LLMTimeoutError(LLMServiceError):
    """LLM超时异常"""
    pass


class LLMRateLimitError(LLMServiceError):
    """LLM速率限制异常"""
    pass


class LLMService:
    """LLM服务类
    
    提供统一的LLM调用接口，支持多种LLM后端。
    实现自动重试、容错和降级机制。
    
    示例:
        >>> service = LLMService()
        >>> response = service.generate("你好，请介绍一下自己")
        >>> print(response)
    """
    
    def __init__(
        self,
        provider: Optional[LLMProvider] = None,
        model: Optional[str] = None,
        temperature: float = 0.7,
        max_retries: int = 3,
        timeout: int = 120,
        fallback_to_glm: bool = True
    ):
        """初始化LLM服务
        
        Args:
            provider: LLM服务提供商，默认使用Ollama
            model: 模型名称，默认使用配置中的模型
            temperature: 温度参数，控制生成随机性（0-1）
            max_retries: 最大重试次数
            timeout: 请求超时时间（秒）
            fallback_to_glm: 是否在Ollama失败时降级到GLM云端API
        """
        self.provider = provider or LLMProvider.OLLAMA
        self.model = model or self._get_default_model()
        self.temperature = temperature
        self.max_retries = max_retries
        self.timeout = timeout
        self.fallback_to_glm = fallback_to_glm
        
        self._ollama_client: Optional[Any] = None
        self._glm_client: Optional[Any] = None
        
        self._init_clients()
        
        logger.info(
            f"[LLMService] 初始化完成 - Provider: {self.provider.value}, "
            f"Model: {self.model}, Temperature: {self.temperature}"
        )
    
    def _get_default_model(self) -> str:
        """获取默认模型名称"""
        if self.provider == LLMProvider.OLLAMA:
            return settings.ollama_model
        else:
            return settings.glm_model
    
    def _init_clients(self):
        """初始化LLM客户端"""
        if self.provider == LLMProvider.OLLAMA:
            self._init_ollama_client()
        elif self.provider == LLMProvider.GLM:
            self._init_glm_client()
        
        if self.fallback_to_glm and settings.glm_api_key and self.provider != LLMProvider.GLM:
            self._init_glm_client()
    
    def _init_ollama_client(self):
        """初始化Ollama客户端"""
        try:
            self._ollama_client = OllamaLLM(
                base_url=settings.ollama_base_url,
                model=self.model,
                temperature=self.temperature,
                timeout=self.timeout
            )
            logger.debug(f"[LLMService] Ollama客户端初始化成功 - URL: {settings.ollama_base_url}, Model: {self.model}")
        except Exception as e:
            raise LLMConnectionError("Ollama客户端初始化失败", "[LLMService]", e)
    
    def _init_glm_client(self):
        """初始化GLM客户端"""
        try:
            self._glm_client = ChatOpenAI(
                api_key=settings.glm_api_key,
                base_url=settings.glm_api_base,
                model=self.model,
                temperature=self.temperature,
                timeout=self.timeout,
                max_retries=3,
                http_client=None
            )
            logger.debug(f"[LLMService] GLM客户端初始化成功 - Model: {self.model}")
        except Exception as e:
            raise LLMConnectionError("GLM客户端初始化失败", "[LLMService]", e)
    
    def generate(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        provider: Optional[LLMProvider] = None
    ) -> str:
        """生成文本
        
        Args:
            prompt: 用户提示词
            system_prompt: 系统提示词（可选）
            provider: 指定使用的LLM提供商（可选）
        
        Returns:
            生成的文本内容
        
        Raises:
            LLMServiceError: 生成失败时抛出
        """
        messages: List[BaseMessage] = []
        
        if system_prompt:
            messages.append(SystemMessage(content=system_prompt))
        
        messages.append(HumanMessage(content=prompt))
        
        return self.generate_messages(messages, provider)
    
    def generate_messages(
        self,
        messages: List[BaseMessage],
        provider: Optional[LLMProvider] = None
    ) -> str:
        """基于消息列表生成文本
        
        Args:
            messages: 消息列表
            provider: 指定使用的LLM提供商（可选）
        
        Returns:
            生成的文本内容
        
        Raises:
            LLMServiceError: 生成失败时抛出
        """
        target_provider = provider or self.provider
        
        logger.debug(
            f"[LLMService] 开始生成 - Provider: {target_provider.value}, "
            f"Messages Length: {len(messages)}"
        )
        
        for attempt in range(self.max_retries):
            try:
                if target_provider == LLMProvider.OLLAMA:
                    result = self._generate_with_ollama(messages)
                else:
                    result = self._generate_with_glm(messages)
                
                logger.info(f"[LLMService] 生成成功 - Provider: {target_provider.value} - Model: {self.model}")
                return result
            except Exception as e:
                logger.warning(
                    f"[LLMService] 生成失败 (尝试 {attempt + 1}/{self.max_retries}) - "
                    f"Provider: {target_provider.value}, Error: {e}"
                )

                if attempt == self.max_retries - 1:
                    if target_provider == LLMProvider.OLLAMA and self.fallback_to_glm and self._glm_client:
                        logger.warning("[LLMService] Ollama失败，尝试降级到GLM")
                        return self._generate_with_glm(messages)
                    else:
                        raise LLMServiceError(
                            f"生成失败，已重试{self.max_retries}次",
                            target_provider.value,
                            e
                        )
                
                time.sleep(2 ** attempt)
    
    def _generate_with_ollama(self, messages: List[BaseMessage]) -> str:
        """使用Ollama生成文本
        
        Args:
            messages: 消息列表
        
        Returns:
            生成的文本内容
        
        Raises:
            LLMConnectionError: 连接失败
            LLMTimeoutError: 超时
        """
        if not self._ollama_client:
            raise LLMConnectionError("Ollama客户端未初始化", "[LLMService]")
        
        try:
            response = self._ollama_client.invoke(messages)
            return response.content if hasattr(response, 'content') else str(response)
        except TimeoutError as e:
            raise LLMTimeoutError("Ollama请求超时", LLMProvider.OLLAMA.value, e)
        except ConnectionError as e:
            raise LLMConnectionError("Ollama连接失败", LLMProvider.OLLAMA.value, e)
        except Exception as e:
            raise LLMServiceError("Ollama生成失败", LLMProvider.OLLAMA.value, e)
    
    def _generate_with_glm(self, messages: List[BaseMessage]) -> str:
        """使用GLM生成文本
        
        Args:
            messages: 消息列表
        
        Returns:
            生成的文本内容
        
        Raises:
            LLMConnectionError: 连接失败
            LLMRateLimitError: 速率限制
        """
        if not self._glm_client:
            raise LLMConnectionError("GLM客户端未初始化", "[LLMService]")
        
        try:
            response = self._glm_client.invoke(messages)
            return response.content if hasattr(response, 'content') else str(response)
        except TimeoutError as e:
            raise LLMTimeoutError("GLM请求超时", LLMProvider.GLM.value, e)
        except ConnectionError as e:
            raise LLMConnectionError("GLM连接失败", LLMProvider.GLM.value, e)
        except Exception as e:
            error_str = str(e).lower()
            if 'rate limit' in error_str or 'quota' in error_str:
                raise LLMRateLimitError("GLM速率限制", LLMProvider.GLM.value, e)
            raise LLMServiceError("GLM生成失败", LLMProvider.GLM.value, e)
    
    def generate_stream(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        provider: Optional[LLMProvider] = None
    ):
        """流式生成文本
        
        Args:
            prompt: 用户提示词
            system_prompt: 系统提示词（可选）
            provider: 指定使用的LLM提供商（可选）
        
        Yields:
            生成的文本片段
        """
        target_provider = provider or self.provider
        
        messages: List[BaseMessage] = []
        if system_prompt:
            messages.append(SystemMessage(content=system_prompt))
        messages.append(HumanMessage(content=prompt))
        
        logger.debug(
            f"[LLMService] 开始流式生成 - Provider: {target_provider.value}"
        )
        
        max_stream_retries = 3
        for attempt in range(max_stream_retries):
            try:
                if target_provider == LLMProvider.OLLAMA:
                    if not self._ollama_client:
                        raise LLMConnectionError("Ollama客户端未初始化", "[LLMService]")
                    for chunk in self._ollama_client.stream(messages):
                        if hasattr(chunk, 'content'):
                            content = chunk.content
                        else:
                            content = str(chunk)
                        if content:
                            yield content
                else:
                    if not self._glm_client:
                        raise LLMConnectionError("GLM客户端未初始化", "[LLMService]")
                    for chunk in self._glm_client.stream(messages):
                        if hasattr(chunk, 'content'):
                            content = chunk.content
                        else:
                            content = str(chunk)
                        if content:
                            yield content
                return
            except Exception as e:
                error_str = str(e).lower()
                is_connection_error = (
                    'ssl' in error_str or 
                    'connection' in error_str or 
                    'eof' in error_str or
                    'timeout' in error_str
                )
                
                if is_connection_error and attempt < max_stream_retries - 1:
                    logger.warning(
                        f"[{target_provider.value}] 流式生成错误 (尝试 {attempt + 1}/{max_stream_retries}) - "
                        f"Error: {e}"
                    )
                    
                    time.sleep(2 ** attempt)
                    continue
                else:
                    logger.error(f"[{target_provider.value}] 流式生成失败: {e}")
                    
                    if target_provider == LLMProvider.OLLAMA and self.fallback_to_glm and self._glm_client:
                        logger.warning("[LLMService] Ollama失败，尝试降级到GLM")

                        messages: List[BaseMessage] = []
                        if system_prompt:
                            messages.append(SystemMessage(content=system_prompt))
                        messages.append(HumanMessage(content=prompt))

                        try:
                            for chunk in self._glm_client.stream(messages):
                                if hasattr(chunk, 'content'):
                                    content = chunk.content
                                else:
                                    content = str(chunk)
                                if content:
                                    yield content
                            return
                        except Exception as glm_e:
                            raise LLMServiceError("GLM降级失败", "[LLMService]", glm_e)
                    elif target_provider == LLMProvider.GLM and self._ollama_client:
                        logger.warning("[LLMService] GLM失败，尝试降级到Ollama")

                        messages: List[BaseMessage] = []
                        if system_prompt:
                            messages.append(SystemMessage(content=system_prompt))
                        messages.append(HumanMessage(content=prompt))

                        try:
                            for chunk in self._ollama_client.stream(messages):
                                if hasattr(chunk, 'content'):
                                    content = chunk.content
                                else:
                                    content = str(chunk)
                                if content:
                                    yield content
                            return
                        except Exception as ollama_e:
                            raise LLMServiceError("Ollama降级失败", "[LLMService]", ollama_e)
                    else:
                        raise LLMServiceError("流式生成失败", "[LLMService]", e)
    
    def set_temperature(self, temperature: float):
        """设置温度参数
        
        Args:
            temperature: 温度参数（0-1）
        """
        if not 0 <= temperature <= 1:
            raise ValueError("温度参数必须在0到1之间")
        
        self.temperature = temperature
        
        if self._ollama_client:
            self._ollama_client.temperature = temperature
        
        if self._glm_client:
            self._glm_client.temperature = temperature
        
        logger.info(f"[LLMService] Temperature 参数更新: {temperature}")
    
    def set_model(self, model: str, provider: Optional[LLMProvider] = None):
        """设置模型
        
        Args:
            model: 模型名称
            provider: LLM提供商（可选）
        """
        target_provider = provider or self.provider
        
        if target_provider == LLMProvider.OLLAMA:
            if not self._ollama_client:
                raise LLMConnectionError("Ollama客户端未初始化", "[LLMService]")
            self._ollama_client.model = model
            logger.info(f"[LLMService] Ollama模型已更新: {model}")
        else:
            if not self._glm_client:
                raise LLMConnectionError("GLM客户端未初始化", "[LLMService]")
            self._glm_client.model = model
            logger.info(f"[LLMService] GLM模型已更新: {model}")

        self.model = model
    
    def health_check(self, provider: Optional[LLMProvider] = None) -> bool:
        """健康检查
        
        Args:
            provider: 指定检查的LLM提供商（可选）
        
        Returns:
            服务是否可用
        """
        target_provider = provider or self.provider
        
        try:
            if target_provider == LLMProvider.OLLAMA:
                if not self._ollama_client:
                    return False
                test_prompt = "Hello"
                response = self._ollama_client.invoke([HumanMessage(content=test_prompt)])
                return bool(response)
            else:
                if not self._glm_client:
                    return False
                test_prompt = "Hello"
                response = self._glm_client.invoke([HumanMessage(content=test_prompt)])
                return bool(response)
        except Exception as e:
            logger.error(f"[LLMService] 健康检查失败 - Provider: {target_provider.value}, Error: {e}")
            return False


def create_llm_service(
    provider: Optional[LLMProvider] = None,
    model: Optional[str] = None,
    temperature: float = 0.7,
    max_retries: int = 3,
    timeout: int = 120,
    fallback_to_glm: bool = True
) -> LLMService:
    """创建LLM服务实例的工厂函数
    
    Args:
        provider: LLM服务提供商
        model: 模型名称
        temperature: 温度参数
        max_retries: 最大重试次数
        timeout: 请求超时时间
        fallback_to_glm: 是否降级到GLM
    
    Returns:
        LLMService实例
    """
    return LLMService(
        provider=provider,
        model=model,
        temperature=temperature,
        max_retries=max_retries,
        timeout=timeout,
        fallback_to_glm=fallback_to_glm
    )


def get_default_llm_service() -> LLMService:
    """获取默认LLM服务实例
    
    Returns:
        默认配置的LLMService实例
    """
    return create_llm_service()