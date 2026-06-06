"""ResGenie LLM服务测试

测试 src/services/llm_service.py 模块的所有功能，包括：
- LLMProvider 枚举类
- LLMService 类的所有方法
- 异常处理
- 重试机制
- 降级机制

运行方式:
    python -m unittest tests.unit.test_llm_service -v
"""
import os
os.environ["RESGENIE_ENV"] = "testing"

import unittest
from unittest.mock import Mock, patch
from langchain_core.messages import HumanMessage, SystemMessage

from src.services.llm_service import (
    LLMProvider,
    LLMService,
    LLMServiceError,
    LLMConnectionError,
    LLMTimeoutError,
    LLMRateLimitError,
    create_llm_service,
    get_default_llm_service
)


class TestLLMProvider(unittest.TestCase):
    """测试LLMProvider枚举类"""
    
    def test_ollama_provider(self):
        """测试Ollama提供商"""
        self.assertEqual(LLMProvider.OLLAMA.value, "Ollama")
    
    def test_glm_provider(self):
        """测试GLM提供商"""
        self.assertEqual(LLMProvider.GLM.value, "GLM")


class TestLLMServiceError(unittest.TestCase):
    """测试LLM服务异常类"""
    
    def test_base_error(self):
        """测试基础异常"""
        error = LLMServiceError("测试错误")
        self.assertEqual(error.message, "测试错误")
        self.assertIsNone(error.provider)
        self.assertIn("测试错误", str(error))
    
    def test_error_with_provider(self):
        """测试带提供商的异常"""
        error = LLMServiceError("测试错误", provider="ollama")
        self.assertEqual(error.provider, "ollama")
        self.assertIn("[ollama]", str(error))
    
    def test_error_with_original_error(self):
        """测试带原始异常的异常"""
        original = ValueError("原始错误")
        error = LLMServiceError("测试错误", original_error=original)
        self.assertEqual(error.original_error, original)
        self.assertIn("原始错误", str(error))
    
    def test_connection_error(self):
        """测试连接异常"""
        error = LLMConnectionError("连接失败")
        self.assertIsInstance(error, LLMServiceError)
    
    def test_timeout_error(self):
        """测试超时异常"""
        error = LLMTimeoutError("请求超时")
        self.assertIsInstance(error, LLMServiceError)
    
    def test_rate_limit_error(self):
        """测试速率限制异常"""
        error = LLMRateLimitError("速率限制")
        self.assertIsInstance(error, LLMServiceError)


class TestLLMService(unittest.TestCase):
    """测试LLMService类"""
    
    def setUp(self):
        """测试前准备"""
        self.mock_ollama = Mock()
        self.mock_glm = Mock()
    
    @patch('src.services.llm_service.OllamaLLM')
    @patch('src.services.llm_service.settings')
    def test_init_ollama_provider(self, mock_settings, mock_ollama_class):
        """测试初始化Ollama提供商"""
        mock_settings.ollama_base_url = "http://localhost:11434"
        mock_settings.ollama_model = "qwen:7b"
        mock_settings.glm_api_key = None
        mock_settings.glm_api_base = "https://open.bigmodel.cn/api/paas/v4"
        mock_settings.glm_model = "glm-4"
        
        mock_ollama_instance = Mock()
        mock_ollama_class.return_value = mock_ollama_instance
        
        service = LLMService(provider=LLMProvider.OLLAMA)
        
        self.assertEqual(service.provider, LLMProvider.OLLAMA)
        self.assertEqual(service.model, "qwen:7b")
        self.assertIsNotNone(service._ollama_client)
        mock_ollama_class.assert_called_once()
    
    @patch('src.services.llm_service.OllamaLLM')
    @patch('src.services.llm_service.ChatOpenAI')
    @patch('src.services.llm_service.settings')
    def test_init_with_fallback(self, mock_settings, mock_glm_class, mock_ollama_class):
        """测试初始化带降级功能"""
        mock_settings.ollama_base_url = "http://localhost:11434"
        mock_settings.ollama_model = "qwen:7b"
        mock_settings.glm_api_key = "test_key"
        mock_settings.glm_api_base = "https://open.bigmodel.cn/api/paas/v4"
        mock_settings.glm_model = "glm-4"
        
        mock_ollama_instance = Mock()
        mock_ollama_class.return_value = mock_ollama_instance
        
        mock_glm_instance = Mock()
        mock_glm_class.return_value = mock_glm_instance
        
        service = LLMService(fallback_to_glm=True)
        
        self.assertIsNotNone(service._ollama_client)
        self.assertIsNotNone(service._glm_client)
    
    @patch('src.services.llm_service.OllamaLLM')
    @patch('src.services.llm_service.settings')
    def test_generate_with_ollama(self, mock_settings, mock_ollama_class):
        """测试使用Ollama生成文本"""
        mock_settings.ollama_base_url = "http://localhost:11434"
        mock_settings.ollama_model = "qwen:7b"
        mock_settings.glm_api_key = None
        
        mock_ollama_instance = Mock()
        mock_response = Mock()
        mock_response.content = "测试响应"
        mock_ollama_instance.invoke.return_value = mock_response
        mock_ollama_class.return_value = mock_ollama_instance
        
        service = LLMService(provider=LLMProvider.OLLAMA)
        result = service.generate("测试提示")
        
        self.assertEqual(result, "测试响应")
        mock_ollama_instance.invoke.assert_called_once()
    
    @patch('src.services.llm_service.ChatOpenAI')
    @patch('src.services.llm_service.settings')
    def test_generate_with_glm(self, mock_settings, mock_openai_class):
        """测试使用GLM生成文本"""
        mock_settings.glm_api_key = "test_key"
        mock_settings.glm_api_base = "https://open.bigmodel.cn/api/paas/v4"
        mock_settings.glm_model = "glm-4"
        
        mock_openai_instance = Mock()
        mock_response = Mock()
        mock_response.content = "GLM响应"
        mock_openai_instance.invoke.return_value = mock_response
        mock_openai_class.return_value = mock_openai_instance
        
        service = LLMService(provider=LLMProvider.GLM, fallback_to_glm=False)
        result = service.generate("测试提示")
        
        self.assertEqual(result, "GLM响应")
        mock_openai_instance.invoke.assert_called_once()
    
    @patch('src.services.llm_service.OllamaLLM')
    @patch('src.services.llm_service.settings')
    def test_generate_with_system_prompt(self, mock_settings, mock_ollama_class):
        """测试带系统提示词的生成"""
        mock_settings.ollama_base_url = "http://localhost:11434"
        mock_settings.ollama_model = "qwen:7b"
        mock_settings.glm_api_key = None
        
        mock_ollama_instance = Mock()
        mock_response = Mock()
        mock_response.content = "测试响应"
        mock_ollama_instance.invoke.return_value = mock_response
        mock_ollama_class.return_value = mock_ollama_instance
        
        service = LLMService(provider=LLMProvider.OLLAMA)
        result = service.generate("测试提示", system_prompt="系统提示")
        
        self.assertEqual(result, "测试响应")
        
        call_args = mock_ollama_instance.invoke.call_args[0][0]
        self.assertEqual(len(call_args), 2)
        self.assertIsInstance(call_args[0], SystemMessage)
        self.assertIsInstance(call_args[1], HumanMessage)
    
    @patch('src.services.llm_service.OllamaLLM')
    @patch('src.services.llm_service.settings')
    def test_generate_messages(self, mock_settings, mock_ollama_class):
        """测试基于消息列表生成"""
        mock_settings.ollama_base_url = "http://localhost:11434"
        mock_settings.ollama_model = "qwen:7b"
        mock_settings.glm_api_key = None
        
        mock_ollama_instance = Mock()
        mock_response = Mock()
        mock_response.content = "测试响应"
        mock_ollama_instance.invoke.return_value = mock_response
        mock_ollama_class.return_value = mock_ollama_instance
        
        service = LLMService(provider=LLMProvider.OLLAMA)
        messages = [HumanMessage(content="测试")]
        result = service.generate_messages(messages)
        
        self.assertEqual(result, "测试响应")
    
    @patch('src.services.llm_service.OllamaLLM')
    @patch('src.services.llm_service.settings')
    def test_retry_on_failure(self, mock_settings, mock_ollama_class):
        """测试失败重试机制"""
        mock_settings.ollama_base_url = "http://localhost:11434"
        mock_settings.ollama_model = "qwen:7b"
        mock_settings.glm_api_key = None
        
        mock_ollama_instance = Mock()
        mock_response = Mock()
        mock_response.content = "测试响应"
        mock_ollama_instance.invoke.side_effect = [
            ConnectionError("第一次失败"),
            mock_response
        ]
        mock_ollama_class.return_value = mock_ollama_instance
        
        service = LLMService(provider=LLMProvider.OLLAMA, max_retries=2)
        result = service.generate("测试提示")
        
        self.assertEqual(result, "测试响应")
        self.assertEqual(mock_ollama_instance.invoke.call_count, 2)
    
    @patch('src.services.llm_service.OllamaLLM')
    @patch('src.services.llm_service.settings')
    def test_max_retries_exceeded(self, mock_settings, mock_ollama_class):
        """测试超过最大重试次数"""
        mock_settings.ollama_base_url = "http://localhost:11434"
        mock_settings.ollama_model = "qwen:7b"
        mock_settings.glm_api_key = None
        
        mock_ollama_instance = Mock()
        mock_ollama_instance.invoke.side_effect = ConnectionError("连接失败")
        mock_ollama_class.return_value = mock_ollama_instance
        
        service = LLMService(provider=LLMProvider.OLLAMA, max_retries=2)
        
        with self.assertRaises(LLMServiceError):
            service.generate("测试提示")
        
        self.assertEqual(mock_ollama_instance.invoke.call_count, 2)
    
    @patch('src.services.llm_service.OllamaLLM')
    @patch('src.services.llm_service.ChatOpenAI')
    @patch('src.services.llm_service.settings')
    def test_fallback_to_glm(self, mock_settings, mock_openai_class, mock_ollama_class):
        """测试降级到GLM"""
        mock_settings.ollama_base_url = "http://localhost:11434"
        mock_settings.ollama_model = "qwen:7b"
        mock_settings.glm_api_key = "test_key"
        mock_settings.glm_api_base = "https://open.bigmodel.cn/api/paas/v4"
        mock_settings.glm_model = "glm-4"
        
        mock_ollama_instance = Mock()
        mock_ollama_instance.invoke.side_effect = ConnectionError("Ollama失败")
        mock_ollama_class.return_value = mock_ollama_instance
        
        mock_openai_instance = Mock()
        mock_response = Mock()
        mock_response.content = "GLM降级响应"
        mock_openai_instance.invoke.return_value = mock_response
        mock_openai_class.return_value = mock_openai_instance
        
        service = LLMService(provider=LLMProvider.OLLAMA, max_retries=1, fallback_to_glm=True)
        result = service.generate("测试提示")
        
        self.assertEqual(result, "GLM降级响应")
        mock_openai_instance.invoke.assert_called_once()
    
    @patch('src.services.llm_service.OllamaLLM')
    @patch('src.services.llm_service.settings')
    def test_generate_stream(self, mock_settings, mock_ollama_class):
        """测试流式生成"""
        mock_settings.ollama_base_url = "http://localhost:11434"
        mock_settings.ollama_model = "qwen:7b"
        mock_settings.glm_api_key = None
        
        mock_ollama_instance = Mock()
        mock_chunk1 = Mock()
        mock_chunk1.content = "测试"
        mock_chunk2 = Mock()
        mock_chunk2.content = "响应"
        mock_ollama_instance.stream.return_value = [mock_chunk1, mock_chunk2]
        mock_ollama_class.return_value = mock_ollama_instance
        
        service = LLMService(provider=LLMProvider.OLLAMA)
        chunks = list(service.generate_stream("测试提示"))
        
        self.assertEqual(len(chunks), 2)
        self.assertEqual(chunks[0], "测试")
        self.assertEqual(chunks[1], "响应")
    
    @patch('src.services.llm_service.OllamaLLM')
    @patch('src.services.llm_service.settings')
    def test_set_temperature(self, mock_settings, mock_ollama_class):
        """测试设置温度参数"""
        mock_settings.ollama_base_url = "http://localhost:11434"
        mock_settings.ollama_model = "qwen:7b"
        mock_settings.glm_api_key = None
        
        mock_ollama_instance = Mock()
        mock_ollama_instance.temperature = 0.7
        mock_ollama_class.return_value = mock_ollama_instance
        
        service = LLMService(provider=LLMProvider.OLLAMA)
        service.set_temperature(0.9)
        
        self.assertEqual(service.temperature, 0.9)
        self.assertEqual(mock_ollama_instance.temperature, 0.9)
    
    def test_set_temperature_invalid(self):
        """测试设置无效温度参数"""
        service = LLMService.__new__(LLMService)
        service.temperature = 0.7
        
        with self.assertRaises(ValueError):
            service.set_temperature(1.5)
        
        with self.assertRaises(ValueError):
            service.set_temperature(-0.1)
    
    @patch('src.services.llm_service.OllamaLLM')
    @patch('src.services.llm_service.settings')
    def test_set_model(self, mock_settings, mock_ollama_class):
        """测试设置模型"""
        mock_settings.ollama_base_url = "http://localhost:11434"
        mock_settings.ollama_model = "qwen:7b"
        mock_settings.glm_api_key = None
        
        mock_ollama_instance = Mock()
        mock_ollama_instance.model = "qwen:7b"
        mock_ollama_class.return_value = mock_ollama_instance
        
        service = LLMService(provider=LLMProvider.OLLAMA)
        service.set_model("gemma:7b")

        self.assertEqual(mock_ollama_instance.model, "gemma:7b")
        self.assertEqual(service.model, "gemma:7b")
    
    @patch('src.services.llm_service.OllamaLLM')
    @patch('src.services.llm_service.settings')
    def test_health_check_success(self, mock_settings, mock_ollama_class):
        """测试健康检查成功"""
        mock_settings.ollama_base_url = "http://localhost:11434"
        mock_settings.ollama_model = "qwen:7b"
        mock_settings.glm_api_key = None
        
        mock_ollama_instance = Mock()
        mock_response = Mock()
        mock_ollama_instance.invoke.return_value = mock_response
        mock_ollama_class.return_value = mock_ollama_instance
        
        service = LLMService(provider=LLMProvider.OLLAMA)
        result = service.health_check()
        
        self.assertTrue(result)
    
    @patch('src.services.llm_service.OllamaLLM')
    @patch('src.services.llm_service.settings')
    def test_health_check_failure(self, mock_settings, mock_ollama_class):
        """测试健康检查失败"""
        mock_settings.ollama_base_url = "http://localhost:11434"
        mock_settings.ollama_model = "qwen:7b"
        mock_settings.glm_api_key = None
        
        mock_ollama_instance = Mock()
        mock_ollama_instance.invoke.side_effect = ConnectionError("连接失败")
        mock_ollama_class.return_value = mock_ollama_instance
        
        service = LLMService(provider=LLMProvider.OLLAMA)
        result = service.health_check()
        
        self.assertFalse(result)


class TestFactoryFunctions(unittest.TestCase):
    """测试工厂函数"""
    
    @patch('src.services.llm_service.LLMService')
    def test_create_llm_service(self, mock_llm_service_class):
        """测试创建LLM服务"""
        mock_instance = Mock()
        mock_llm_service_class.return_value = mock_instance
        
        service = create_llm_service(
            provider=LLMProvider.OLLAMA,
            temperature=0.8,
            max_retries=5
        )
        
        mock_llm_service_class.assert_called_once()
        self.assertEqual(service, mock_instance)
    
    @patch('src.services.llm_service.create_llm_service')
    def test_get_default_llm_service(self, mock_create):
        """测试获取默认LLM服务"""
        mock_instance = Mock()
        mock_create.return_value = mock_instance
        
        service = get_default_llm_service()
        
        mock_create.assert_called_once()
        self.assertEqual(service, mock_instance)


if __name__ == '__main__':
    unittest.main()
