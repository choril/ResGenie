"""ResGenie 数据模型测试"""
import os
os.environ["RESGENIE_ENV"] = "testing"

import unittest

from src.models.agent_execution import AgentExecution, AgentStatus, AgentType


class TestAgentExecutionModel(unittest.TestCase):
    """AgentExecution 模型测试"""

    def test_repr_uses_existing_fields(self):
        """测试 __repr__ 不引用不存在的字段"""
        execution = AgentExecution(
            task_id=1,
            agent_type=AgentType.PLANNER,
            status=AgentStatus.PENDING,
        )

        result = repr(execution)

        self.assertIn("task_id='1'", result)
        self.assertIn("agent_type=", result)
        self.assertIn("status=", result)
        self.assertNotIn("context_id", result)


if __name__ == '__main__':
    unittest.main()
