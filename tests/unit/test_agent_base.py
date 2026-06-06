"""ResGenie 智能体基类测试

测试 src/agents/base.py 模块的所有功能，包括：
- AgentStatus 枚举类
- AgentState TypedDict
- AgentError 异常类及其子类
- BaseAgent 抽象基类的所有方法

运行方式:
    python -m unittest tests.unit.test_agent_base -v
"""
import os
os.environ["RESGENIE_ENV"] = "testing"

import unittest
import asyncio

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_core.tools import tool

from src.agents import (
    AgentError,
    AgentState,
    AgentStatus,
    BaseAgent,
    StateValidationError,
    ToolExecutionError,
    ToolNotFoundError,
)


@tool
def sample_search_tool(query: str) -> str:
    """示例搜索工具"""
    return f"搜索结果: {query}"


@tool
def failing_tool(query: str) -> str:
    """总是失败的工具"""
    raise RuntimeError("工具执行失败")


class MockAgent(BaseAgent):
    """测试用模拟智能体"""
    
    @property
    def name(self) -> str:
        return "mock_agent"
    
    @property
    def description(self) -> str:
        return "用于测试的模拟智能体"
    
    async def run(self, state: AgentState) -> AgentState:
        state["status"] = AgentStatus.COMPLETED
        return state


class TestAgentStatus(unittest.TestCase):
    """AgentStatus 枚举类测试"""
    
    def setUp(self):
        """测试前准备"""
        pass
    
    def tearDown(self):
        """测试后清理"""
        pass
    
    def test_idle_value(self):
        """测试 IDLE 状态值"""
        self.assertEqual(AgentStatus.IDLE.value, "idle")
    
    def test_running_value(self):
        """测试 RUNNING 状态值"""
        self.assertEqual(AgentStatus.RUNNING.value, "running")
    
    def test_waiting_value(self):
        """测试 WAITING 状态值"""
        self.assertEqual(AgentStatus.WAITING.value, "waiting")
    
    def test_completed_value(self):
        """测试 COMPLETED 状态值"""
        self.assertEqual(AgentStatus.COMPLETED.value, "completed")
    
    def test_failed_value(self):
        """测试 FAILED 状态值"""
        self.assertEqual(AgentStatus.FAILED.value, "failed")
    
    def test_string_comparison(self):
        """测试字符串比较"""
        self.assertEqual(AgentStatus.IDLE, "idle")
    
    def test_string_formatting(self):
        """测试字符串格式化"""
        status = AgentStatus.RUNNING
        self.assertEqual(f"状态: {status}", "状态: running")


class TestAgentState(unittest.TestCase):
    """AgentState TypedDict 测试"""
    
    def setUp(self):
        """测试前准备"""
        self.state = AgentState(
            messages=[],
            current_task="测试任务",
            agent_type="test",
            status=AgentStatus.IDLE,
            tools_output={},
            context={},
            error="",
            metadata={}
        )
    
    def tearDown(self):
        """测试后清理"""
        pass
    
    def test_current_task_field(self):
        """测试 current_task 字段访问"""
        self.assertEqual(self.state["current_task"], "测试任务")
    
    def test_status_field(self):
        """测试 status 字段"""
        self.assertEqual(self.state["status"], AgentStatus.IDLE)
    
    def test_messages_append(self):
        """测试 messages 添加"""
        self.state["messages"] = [HumanMessage(content="你好")]
        self.assertEqual(len(self.state["messages"]), 1)


class TestAgentError(unittest.TestCase):
    """AgentError 异常类测试"""
    
    def setUp(self):
        """测试前准备"""
        pass
    
    def tearDown(self):
        """测试后清理"""
        pass
    
    def test_basic_message(self):
        """测试基本错误消息"""
        e = AgentError("测试错误")
        self.assertEqual(str(e), "测试错误")
    
    def test_with_agent_name(self):
        """测试带智能体名称的错误"""
        e = AgentError("测试错误", agent_name="test_agent")
        self.assertEqual(str(e), "[test_agent] | 测试错误")
    
    def test_with_original_error(self):
        """测试带原始异常的错误"""
        try:
            raise ValueError("原始错误")
        except ValueError as original:
            e = AgentError("测试错误", agent_name="test_agent", original_error=original)
            self.assertIn("[test_agent]", str(e))
            self.assertIn("测试错误", str(e))
            self.assertIn("原始错误", str(e))


class TestToolNotFoundError(unittest.TestCase):
    """ToolNotFoundError 异常类测试"""
    
    def setUp(self):
        """测试前准备"""
        pass
    
    def tearDown(self):
        """测试后清理"""
        pass
    
    def test_error_message_format(self):
        """测试错误消息格式"""
        e = ToolNotFoundError("工具不存在", agent_name="mock_agent")
        self.assertIn("[mock_agent]", str(e))
        self.assertIn("工具不存在", str(e))


class TestToolExecutionError(unittest.TestCase):
    """ToolExecutionError 异常类测试"""
    
    def setUp(self):
        """测试前准备"""
        self.original = RuntimeError("连接超时")
    
    def tearDown(self):
        """测试后清理"""
        pass
    
    def test_error_message(self):
        """测试错误消息"""
        e = ToolExecutionError("执行失败", agent_name="mock_agent", original_error=self.original)
        self.assertIn("执行失败", str(e))
    
    def test_original_error_in_message(self):
        """测试原始错误在消息中"""
        e = ToolExecutionError("执行失败", agent_name="mock_agent", original_error=self.original)
        self.assertIn("连接超时", str(e))


class TestStateValidationError(unittest.TestCase):
    """StateValidationError 异常类测试"""
    
    def setUp(self):
        """测试前准备"""
        pass
    
    def tearDown(self):
        """测试后清理"""
        pass
    
    def test_error_message(self):
        """测试错误消息"""
        e = StateValidationError("状态无效", agent_name="mock_agent")
        self.assertIn("状态无效", str(e))


class TestBaseAgentInit(unittest.TestCase):
    """BaseAgent 初始化测试"""
    
    def setUp(self):
        """测试前准备"""
        self.agent = MockAgent()
    
    def tearDown(self):
        """测试后清理"""
        pass
    
    def test_name_property(self):
        """测试 name 属性"""
        self.assertEqual(self.agent.name, "mock_agent")
    
    def test_description_property(self):
        """测试 description 属性"""
        self.assertEqual(self.agent.description, "用于测试的模拟智能体")
    
    def test_max_retries_default(self):
        """测试 max_retries 默认值"""
        self.assertEqual(self.agent.max_retries, 3)
    
    def test_timeout_default(self):
        """测试 timeout 默认值"""
        self.assertEqual(self.agent.timeout, 30.0)
    
    def test_tools_default_empty(self):
        """测试 tools 默认为空列表"""
        self.assertEqual(self.agent.tools, [])
    
    def test_initial_status(self):
        """测试初始状态"""
        self.assertEqual(self.agent.state["status"], AgentStatus.IDLE)
    
    def test_custom_max_retries(self):
        """测试自定义 max_retries"""
        agent = MockAgent(max_retries=5)
        self.assertEqual(agent.max_retries, 5)
    
    def test_custom_timeout(self):
        """测试自定义 timeout"""
        agent = MockAgent(timeout=60.0)
        self.assertEqual(agent.timeout, 60.0)


class TestBaseAgentReprStr(unittest.TestCase):
    """BaseAgent __repr__ 和 __str__ 测试"""
    
    def setUp(self):
        """测试前准备"""
        self.agent = MockAgent()
    
    def tearDown(self):
        """测试后清理"""
        pass
    
    def test_repr_contains_class_name(self):
        """测试 __repr__ 包含类名"""
        repr_result = repr(self.agent)
        self.assertIn("MockAgent", repr_result)
    
    def test_repr_contains_agent_name(self):
        """测试 __repr__ 包含智能体名称"""
        repr_result = repr(self.agent)
        self.assertIn("mock_agent", repr_result)
    
    def test_str_output(self):
        """测试 __str__ 输出"""
        str_result = str(self.agent)
        self.assertEqual(str_result, "[mock_agent] 用于测试的模拟智能体")


class TestStateManagement(unittest.TestCase):
    """状态管理方法测试"""
    
    def setUp(self):
        """测试前准备"""
        self.agent = MockAgent()
    
    def tearDown(self):
        """测试后清理"""
        pass
    
    def test_update_state_status(self):
        """测试更新状态 status"""
        self.agent.update_state(status=AgentStatus.RUNNING)
        self.assertEqual(self.agent.state["status"], AgentStatus.RUNNING)
    
    def test_update_state_current_task(self):
        """测试更新状态 current_task"""
        self.agent.update_state(current_task="测试任务")
        self.assertEqual(self.agent.state["current_task"], "测试任务")
    
    def test_update_state_ignores_invalid_field(self):
        """测试更新状态忽略无效字段"""
        self.agent.update_state(invalid_key="无效值")
        self.assertNotIn("invalid_key", self.agent.state)
    
    def test_reset_state(self):
        """测试重置状态"""
        self.agent.update_state(status=AgentStatus.RUNNING, current_task="测试任务")
        self.agent.reset_state()
        self.assertEqual(self.agent.state["status"], AgentStatus.IDLE)
        self.assertEqual(self.agent.state["current_task"], "")
    
    def test_validate_state_valid(self):
        """测试验证有效状态"""
        result = self.agent.validate_state()
        self.assertTrue(result)


class TestToolRegistration(unittest.TestCase):
    """工具注册方法测试"""
    
    def setUp(self):
        """测试前准备"""
        self.agent = MockAgent()
    
    def tearDown(self):
        """测试后清理"""
        pass
    
    def test_register_tool(self):
        """测试注册工具"""
        self.agent.register_tool(sample_search_tool)
        self.assertEqual(len(self.agent.tools), 1)
    
    def test_tool_names(self):
        """测试工具名称列表"""
        self.agent.register_tool(sample_search_tool)
        self.assertEqual(self.agent.tool_names, ["sample_search_tool"])
    
    def test_register_function_as_tool(self):
        """测试注册函数为工具"""
        def custom_tool(x: int) -> int:
            """自定义工具"""
            return x * 2
        
        self.agent.register_tool(custom_tool, name="double")
        self.assertIn("double", self.agent.tool_names)
    
    def test_register_duplicate_tool_raises_error(self):
        """测试重复注册工具抛出异常"""
        self.agent.register_tool(sample_search_tool)
        with self.assertRaises(ValueError):
            self.agent.register_tool(sample_search_tool)
    
    def test_register_tool_with_overwrite(self):
        """测试覆盖注册工具"""
        self.agent.register_tool(sample_search_tool)
        self.agent.register_tool(sample_search_tool, overwrite=True)
        self.assertEqual(len(self.agent.tools), 1)
    
    def test_unregister_tool_success(self):
        """测试成功注销工具"""
        self.agent.register_tool(sample_search_tool)
        result = self.agent.unregister_tool("sample_search_tool")
        self.assertTrue(result)
        self.assertNotIn("sample_search_tool", self.agent.tool_names)
    
    def test_unregister_non_existent_tool(self):
        """测试注销不存在的工具"""
        result = self.agent.unregister_tool("non_existent")
        self.assertFalse(result)
    
    def test_get_tool_exists(self):
        """测试获取存在的工具"""
        self.agent.register_tool(sample_search_tool)
        tool = self.agent.get_tool("sample_search_tool")
        self.assertIsNotNone(tool)
    
    def test_get_tool_not_exists(self):
        """测试获取不存在的工具"""
        tool = self.agent.get_tool("non_existent")
        self.assertIsNone(tool)


class TestToolInvocationSync(unittest.TestCase):
    """同步工具调用测试"""
    
    def setUp(self):
        """测试前准备"""
        self.agent = MockAgent(tools=[sample_search_tool])
    
    def tearDown(self):
        """测试后清理"""
        pass
    
    def test_invoke_tool_sync_success(self):
        """测试同步调用工具成功"""
        result = self.agent.invoke_tool_sync("sample_search_tool", {"query": "测试查询"})
        self.assertEqual(result, "搜索结果: 测试查询")
    
    def test_tool_result_cached(self):
        """测试工具结果缓存"""
        self.agent.invoke_tool_sync("sample_search_tool", {"query": "测试查询"})
        self.assertIn("sample_search_tool", self.agent.state["tools_output"])
    
    def test_invoke_non_existent_tool_raises_error(self):
        """测试调用不存在的工具抛出异常"""
        with self.assertRaises(ToolNotFoundError):
            self.agent.invoke_tool_sync("non_existent")


class TestToolInvocationAsync(unittest.TestCase):
    """异步工具调用测试"""
    
    def setUp(self):
        """测试前准备"""
        self.agent = MockAgent(tools=[sample_search_tool])
    
    def tearDown(self):
        """测试后清理"""
        pass
    
    def test_invoke_tool_async_success(self):
        """测试异步调用工具成功"""
        async def run_test():
            result = await self.agent.invoke_tool("sample_search_tool", {"query": "异步测试"})
            self.assertEqual(result, "搜索结果: 异步测试")
        asyncio.run(run_test())
    
    def test_invoke_non_existent_tool_async_raises_error(self):
        """测试异步调用不存在的工具抛出异常"""
        async def run_test():
            with self.assertRaises(ToolNotFoundError):
                await self.agent.invoke_tool("non_existent")
        asyncio.run(run_test())


class TestToolRetry(unittest.TestCase):
    """工具重试机制测试"""
    
    def setUp(self):
        """测试前准备"""
        self.agent = MockAgent(tools=[failing_tool], max_retries=2)
    
    def tearDown(self):
        """测试后清理"""
        pass
    
    def test_tool_retry_on_failure(self):
        """测试工具失败时重试"""
        with self.assertRaises(ToolExecutionError):
            self.agent.invoke_tool_sync("failing_tool", {"query": "测试"})


class TestMessageManagement(unittest.TestCase):
    """消息管理方法测试"""
    
    def setUp(self):
        """测试前准备"""
        self.agent = MockAgent()
    
    def tearDown(self):
        """测试后清理"""
        pass
    
    def test_add_system_message(self):
        """测试添加系统消息"""
        self.agent.add_system_message("系统消息")
        self.assertEqual(len(self.agent.state["messages"]), 1)
        self.assertIsInstance(self.agent.state["messages"][0], SystemMessage)
    
    def test_add_human_message(self):
        """测试添加用户消息"""
        self.agent.add_human_message("用户消息")
        self.assertEqual(len(self.agent.state["messages"]), 1)
        self.assertIsInstance(self.agent.state["messages"][0], HumanMessage)
    
    def test_add_ai_message(self):
        """测试添加 AI 消息"""
        self.agent.add_ai_message("AI消息")
        self.assertEqual(len(self.agent.state["messages"]), 1)
        self.assertIsInstance(self.agent.state["messages"][0], AIMessage)
    
    def test_add_tool_message(self):
        """测试添加工具消息"""
        self.agent.add_tool_message("工具结果", tool_call_id="call_123")
        self.assertEqual(len(self.agent.state["messages"]), 1)
        self.assertIsInstance(self.agent.state["messages"][0], ToolMessage)
    
    def test_get_messages_all(self):
        """测试获取全部消息"""
        self.agent.add_system_message("系统消息")
        self.agent.add_human_message("用户消息")
        messages = self.agent.get_messages()
        self.assertEqual(len(messages), 2)
    
    def test_get_messages_exclude_system(self):
        """测试获取消息排除系统消息"""
        self.agent.add_system_message("系统消息")
        self.agent.add_human_message("用户消息")
        messages = self.agent.get_messages(include_system=False)
        self.assertEqual(len(messages), 1)
    
    def test_get_last_message(self):
        """测试获取最后一条消息"""
        self.agent.add_human_message("消息1")
        self.agent.add_human_message("消息2")
        last = self.agent.get_last_message()
        self.assertIsNotNone(last)
        self.assertEqual(last.content, "消息2")
    
    def test_get_last_message_empty(self):
        """测试空消息列表获取最后一条"""
        last = self.agent.get_last_message()
        self.assertIsNone(last)
    
    def test_clear_messages(self):
        """测试清空消息"""
        self.agent.add_human_message("消息")
        self.agent.clear_messages()
        self.assertEqual(len(self.agent.state["messages"]), 0)


class TestContextManagement(unittest.TestCase):
    """上下文管理方法测试"""
    
    def setUp(self):
        """测试前准备"""
        self.agent = MockAgent()
    
    def tearDown(self):
        """测试后清理"""
        pass
    
    def test_set_get_context_string(self):
        """测试设置和获取字符串上下文"""
        self.agent.set_context("key1", "value1")
        self.assertEqual(self.agent.get_context("key1"), "value1")
    
    def test_set_get_context_dict(self):
        """测试设置和获取字典上下文"""
        self.agent.set_context("key2", {"nested": "data"})
        self.assertEqual(self.agent.get_context("key2"), {"nested": "data"})
    
    def test_get_context_non_existent(self):
        """测试获取不存在的上下文"""
        result = self.agent.get_context("non_existent")
        self.assertIsNone(result)
    
    def test_get_context_with_default(self):
        """测试带默认值获取上下文"""
        result = self.agent.get_context("non_existent", default="默认值")
        self.assertEqual(result, "默认值")


class TestMetadataManagement(unittest.TestCase):
    """元数据管理方法测试"""
    
    def setUp(self):
        """测试前准备"""
        self.agent = MockAgent()
    
    def tearDown(self):
        """测试后清理"""
        pass
    
    def test_set_get_metadata_task_id(self):
        """测试设置和获取 task_id"""
        self.agent.set_metadata("task_id", 123)
        self.assertEqual(self.agent.get_metadata("task_id"), 123)
    
    def test_set_get_metadata_user_id(self):
        """测试设置和获取 user_id"""
        self.agent.set_metadata("user_id", "user_001")
        self.assertEqual(self.agent.get_metadata("user_id"), "user_001")
    
    def test_get_metadata_non_existent(self):
        """测试获取不存在的元数据"""
        result = self.agent.get_metadata("non_existent")
        self.assertIsNone(result)
    
    def test_get_metadata_with_default(self):
        """测试带默认值获取元数据"""
        result = self.agent.get_metadata("non_existent", default=0)
        self.assertEqual(result, 0)


class TestErrorHandling(unittest.TestCase):
    """错误处理方法测试"""
    
    def setUp(self):
        """测试前准备"""
        self.agent = MockAgent()
    
    def tearDown(self):
        """测试后清理"""
        pass
    
    def test_set_error_message(self):
        """测试设置错误信息"""
        self.agent.set_error("测试错误信息")
        self.assertEqual(self.agent.state["error"], "测试错误信息")
    
    def test_set_error_changes_status(self):
        """测试设置错误改变状态"""
        self.agent.set_error("测试错误信息")
        self.assertEqual(self.agent.state["status"], AgentStatus.FAILED)


class TestPrepareMessagesForLLM(unittest.TestCase):
    """LLM 消息准备测试"""
    
    def setUp(self):
        """测试前准备"""
        self.agent = MockAgent(system_prompt="你是一个测试智能体")
        self.agent.add_human_message("你好")
        self.agent.add_ai_message("你好！有什么可以帮助你的？")
    
    def tearDown(self):
        """测试后清理"""
        pass
    
    def test_prepare_messages_count(self):
        """测试准备消息数量"""
        messages = self.agent.prepare_messages_for_llm()
        self.assertEqual(len(messages), 3)
    
    def test_prepare_messages_first_is_system(self):
        """测试第一条消息是系统消息"""
        messages = self.agent.prepare_messages_for_llm()
        self.assertIsInstance(messages[0], SystemMessage)
    
    def test_prepare_messages_system_content(self):
        """测试系统消息内容"""
        messages = self.agent.prepare_messages_for_llm()
        self.assertEqual(messages[0].content, "你是一个测试智能体")


class TestGetSummary(unittest.TestCase):
    """状态摘要测试"""
    
    def setUp(self):
        """测试前准备"""
        self.agent = MockAgent()
        long_task = "这是一个非常非常非常非常非常非常非常非常非常非常非常非常非常非常非常非常非常长的任务描述，用于测试截断功能是否正常工作"
        self.agent.update_state(current_task=long_task)
        self.agent.add_human_message("测试消息")
        self.agent.register_tool(sample_search_tool)
        self.summary = self.agent.get_states_summary()
    
    def tearDown(self):
        """测试后清理"""
        pass
    
    def test_summary_name(self):
        """测试摘要 name"""
        self.assertEqual(self.summary["name"], "mock_agent")
    
    def test_summary_status(self):
        """测试摘要 status"""
        self.assertEqual(self.summary["status"], AgentStatus.IDLE)
    
    def test_summary_message_count(self):
        """测试摘要 message_count"""
        self.assertEqual(self.summary["message_count"], 1)
    
    def test_summary_tool_count(self):
        """测试摘要 tool_count"""
        self.assertEqual(self.summary["tool_count"], 1)
    
    def test_summary_has_error(self):
        """测试摘要 has_error"""
        self.assertEqual(self.summary["has_error"], False)
    
    def test_summary_current_task_truncated(self):
        """测试摘要 current_task 截断"""
        self.assertIn("...", self.summary["current_task"])


class TestRunMethod(unittest.TestCase):
    """run 方法测试"""
    
    def setUp(self):
        """测试前准备"""
        self.agent = MockAgent()
        self.state = AgentState(
            messages=[],
            current_task="测试",
            agent_type="mock",
            status=AgentStatus.IDLE,
            tools_output={},
            context={},
            error="",
            metadata={}
        )
    
    def tearDown(self):
        """测试后清理"""
        pass
    
    def test_run_method_completes(self):
        """测试 run 方法执行完成"""
        async def run_test():
            result = await self.agent.run(self.state)
            self.assertEqual(result["status"], AgentStatus.COMPLETED)
        asyncio.run(run_test())


if __name__ == "__main__":
    unittest.main()
