"""ResGenie 日志系统功能测试

测试 src/core/logging.py 模块的所有功能，包括：
- 基本日志功能
- 日志级别设置
- 日志上下文管理器
- 函数调用日志装饰器
- 多日志器管理

运行方式:
    python -m unittest tests.unit.test_logging -v
"""
import os
os.environ["RESGENIE_ENV"] = "testing"

import unittest
import logging
from io import StringIO

from src.core.config import settings
from src.core.logging import (
    get_logger,
    init_logging,
    set_log_level,
    LogContext,
    log_function_call,
)


class TestGetLogger(unittest.TestCase):
    """get_logger 函数测试"""
    
    def setUp(self):
        """测试前准备"""
        self.logger = init_logging("test_get_logger", log_to_console=False, log_to_file=False)
    
    def tearDown(self):
        """测试后清理"""
        for handler in self.logger.handlers[:]:
            handler.close()
            self.logger.removeHandler(handler)
    
    def test_get_logger_returns_logger(self):
        """测试获取日志器返回 Logger 实例"""
        self.assertIsInstance(self.logger, logging.Logger)
    
    def test_get_logger_with_name(self):
        """测试获取指定名称的日志器"""
        logger = init_logging("custom_logger", log_to_console=False, log_to_file=False)
        self.assertEqual(logger.name, "custom_logger")
    
    def test_get_logger_same_name_returns_same_instance(self):
        """测试相同名称返回相同实例"""
        logger1 = get_logger("same_logger_test")
        logger2 = get_logger("same_logger_test")
        self.assertIs(logger1, logger2)


class TestBasicLogging(unittest.TestCase):
    """基本日志功能测试"""
    
    def setUp(self):
        """测试前准备"""
        self.logger = init_logging("test_basic", log_to_console=False, log_to_file=False)
        self.log_capture = StringIO()
        self.handler = logging.StreamHandler(self.log_capture)
        self.logger.addHandler(self.handler)
    
    def tearDown(self):
        """测试后清理"""
        self.logger.removeHandler(self.handler)
        self.handler.close()
    
    def test_debug_logging(self):
        """测试调试级别日志"""
        self.logger.setLevel(logging.DEBUG)
        self.logger.debug("这是一条调试信息")
        self.assertIn("这是一条调试信息", self.log_capture.getvalue())
    
    def test_info_logging(self):
        """测试信息级别日志"""
        self.logger.setLevel(logging.INFO)
        self.logger.info("这是一条普通信息")
        self.assertIn("这是一条普通信息", self.log_capture.getvalue())
    
    def test_warning_logging(self):
        """测试警告级别日志"""
        self.logger.setLevel(logging.WARNING)
        self.logger.warning("这是一条警告信息")
        self.assertIn("这是一条警告信息", self.log_capture.getvalue())
    
    def test_error_logging(self):
        """测试错误级别日志"""
        self.logger.setLevel(logging.ERROR)
        self.logger.error("这是一条错误信息")
        self.assertIn("这是一条错误信息", self.log_capture.getvalue())
    
    def test_critical_logging(self):
        """测试严重错误级别日志"""
        self.logger.setLevel(logging.CRITICAL)
        self.logger.critical("这是一条严重错误信息")
        self.assertIn("这是一条严重错误信息", self.log_capture.getvalue())


class TestSetLogLevel(unittest.TestCase):
    """日志级别设置测试"""
    
    def setUp(self):
        """测试前准备"""
        self.logger = init_logging("test_level", log_to_console=False, log_to_file=False)
    
    def tearDown(self):
        """测试后清理"""
        for handler in self.logger.handlers[:]:
            handler.close()
            self.logger.removeHandler(handler)
    
    def test_set_log_level_debug(self):
        """测试设置 DEBUG 级别"""
        set_log_level("DEBUG")
        self.assertEqual(self.logger.level, logging.DEBUG)
    
    def test_set_log_level_info(self):
        """测试设置 INFO 级别"""
        set_log_level("INFO")
        self.assertEqual(self.logger.level, logging.INFO)
    
    def test_set_log_level_warning(self):
        """测试设置 WARNING 级别"""
        set_log_level("WARNING")
        self.assertEqual(self.logger.level, logging.WARNING)
    
    def test_set_log_level_error(self):
        """测试设置 ERROR 级别"""
        set_log_level("ERROR")
        self.assertEqual(self.logger.level, logging.ERROR)

    def test_set_log_level_based_on_env(self):
        """测试根据环境变量设置日志级别"""
        env = settings.resgenie_env
        env_level_map = {
            "development": logging.DEBUG,
            "testing": logging.CRITICAL,
            "production": logging.INFO,
        }
        self.assertEqual(self.logger.level, env_level_map.get(env, logging.DEBUG))


class TestLogContext(unittest.TestCase):
    """日志上下文管理器测试"""
    
    def setUp(self):
        """测试前准备"""
        self.logger = init_logging("test_context", log_to_console=False, log_to_file=False)
        self.log_capture = StringIO()
        self.handler = logging.StreamHandler(self.log_capture)
        self.logger.addHandler(self.handler)
    
    def tearDown(self):
        """测试后清理"""
        self.logger.removeHandler(self.handler)
        self.handler.close()
    
    def test_log_context_temporary_level(self):
        """测试日志上下文临时改变级别"""
        self.logger.setLevel(logging.INFO)
        
        with LogContext(self.logger, "DEBUG"):
            self.assertEqual(self.logger.level, logging.DEBUG)
            self.logger.debug("上下文中的调试信息")
        
        self.assertEqual(self.logger.level, logging.INFO)
    
    def test_log_context_restores_original_level(self):
        """测试日志上下文恢复原始级别"""
        self.logger.setLevel(logging.WARNING)
        
        with LogContext(self.logger, "DEBUG"):
            pass
        
        self.assertEqual(self.logger.level, logging.WARNING)


class TestFunctionDecorator(unittest.TestCase):
    """函数调用日志装饰器测试"""
    
    def setUp(self):
        """测试前准备"""
        self.logger = init_logging("test_decorator", log_to_console=False, log_to_file=False)
        self.logger.setLevel(logging.DEBUG)
        self.log_capture = StringIO()
        self.handler = logging.StreamHandler(self.log_capture)
        self.logger.addHandler(self.handler)
    
    def tearDown(self):
        """测试后清理"""
        self.logger.removeHandler(self.handler)
        self.handler.close()
    
    def test_log_function_call_decorator(self):
        """测试函数调用日志装饰器"""
        @log_function_call(self.logger)
        def add(a, b):
            return a + b
        
        result = add(3, 5)
        
        self.assertEqual(result, 8)
        log_output = self.log_capture.getvalue()
        self.assertIn("add", log_output)
    
    def test_log_function_call_with_args(self):
        """测试带参数的函数调用日志"""
        @log_function_call(self.logger)
        def multiply(a, b):
            return a * b
        
        result = multiply(4, 7)
        
        self.assertEqual(result, 28)
        log_output = self.log_capture.getvalue()
        self.assertIn("multiply", log_output)
    
    def test_log_function_call_with_kwargs(self):
        """测试带关键字参数的函数调用日志"""
        @log_function_call(self.logger)
        def greet(name, greeting="Hello"):
            return f"{greeting}, {name}"
        
        result = greet("World", greeting="Hi")
        
        self.assertEqual(result, "Hi, World")


class TestMultipleLoggers(unittest.TestCase):
    """多日志器测试"""
    
    def setUp(self):
        """测试前准备"""
        pass
    
    def tearDown(self):
        """测试后清理"""
        pass
    
    def test_multiple_loggers_independent(self):
        """测试多个日志器相互独立"""
        logger1 = init_logging("module1", log_to_console=False, log_to_file=False)
        logger2 = init_logging("module2", log_to_console=False, log_to_file=False)
        logger3 = init_logging("module3", log_to_console=False, log_to_file=False)
        
        self.assertEqual(logger1.name, "module1")
        self.assertEqual(logger2.name, "module2")
        self.assertEqual(logger3.name, "module3")
    
    def test_multiple_loggers_different_instances(self):
        """测试不同名称返回不同实例"""
        logger1 = init_logging("unique1", log_to_console=False, log_to_file=False)
        logger2 = init_logging("unique2", log_to_console=False, log_to_file=False)
        
        self.assertIsNot(logger1, logger2)


class TestCustomInit(unittest.TestCase):
    """自定义初始化测试"""
    
    def setUp(self):
        """测试前准备"""
        pass
    
    def tearDown(self):
        """测试后清理"""
        pass
    
    def test_init_logging_with_name(self):
        """测试自定义名称初始化"""
        custom_logger = init_logging(name="custom_app", log_to_console=False, log_to_file=False)
        self.assertEqual(custom_logger.name, "custom_app")
    
    def test_init_logging_with_level(self):
        """测试自定义级别初始化"""
        custom_logger = init_logging(name="custom_level", level="DEBUG", log_to_console=False, log_to_file=False)
        self.assertEqual(custom_logger.level, logging.DEBUG)
    
    def test_init_logging_with_console(self):
        """测试控制台输出初始化"""
        custom_logger = init_logging(
            name="custom_console",
            level="INFO",
            log_to_console=True,
            log_to_file=False
        )
        self.assertIsNotNone(custom_logger)
    
    def test_init_logging_with_file(self):
        """测试文件输出初始化"""
        custom_logger = init_logging(
            name="custom_file",
            level="DEBUG",
            log_to_console=False,
            log_to_file=True
        )
        self.assertIsNotNone(custom_logger)


if __name__ == "__main__":
    unittest.main()
