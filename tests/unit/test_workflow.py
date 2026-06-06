"""ResGenie 工作流引擎测试"""
import asyncio
import os
import unittest

os.environ["RESGENIE_ENV"] = "testing"

from langgraph.graph import END

from src.core.workflow import (
    ConditionalEdge,
    LoopControlConfig,
    LoopDetectionStrategy,
    LoopDetector,
    Workflow,
    WorkflowNode,
    WorkflowState,
    WorkflowStatus,
)


class SimpleNode(WorkflowNode):
    """测试用简单节点"""

    def __init__(self, name: str):
        self._name = name

    @property
    def name(self) -> str:
        return self._name

    @property
    def description(self) -> str:
        return f"测试节点 {self._name}"

    async def run(self, state: WorkflowState) -> WorkflowState:
        state = await super().run(state)
        state.setdefault("context", {})[f"{self.name}_done"] = True
        return state


class TestLoopDetector(unittest.TestCase):
    """循环检测器测试"""

    def test_detect_by_iteration_count_uses_loop_iteration_count(self):
        """测试迭代检测读取 loop_iteration_count 字段"""
        state = WorkflowState(
            workflow_name="test_workflow",
            loop_iteration_count=3,
        )

        self.assertTrue(LoopDetector.detect_by_iteration_count(state, 2))

    def test_detect_by_iteration_count_ignores_legacy_iteration_count(self):
        """测试迭代检测不再读取旧的 iteration_count 字段"""
        state = WorkflowState(
            workflow_name="test_workflow",
            loop_iteration_count=0,
            iteration_count=999,
        )

        self.assertFalse(LoopDetector.detect_by_iteration_count(state, 2))


class TestWorkflowExecution(unittest.TestCase):
    """工作流执行测试"""

    def test_linear_workflow_has_zero_loop_iterations(self):
        """测试线性工作流不会产生循环迭代计数"""
        workflow = Workflow("linear", "线性工作流")
        workflow.add_node(SimpleNode("start"))
        workflow.add_node(SimpleNode("end"))
        workflow.add_edge("start", "end")
        workflow.add_edge("end", END)
        workflow.set_start_node("start")
        workflow.compile()

        result = asyncio.run(workflow.run())
        summary = workflow.get_execution_summary(result)

        self.assertEqual(result["status"], WorkflowStatus.COMPLETED)
        self.assertEqual(result["step_count"], 2)
        self.assertEqual(result["loop_iteration_count"], 0)
        self.assertEqual(summary["loop_iteration_count"], 0)

    def test_repeated_node_updates_loop_iteration_count(self):
        """测试重复访问节点会更新循环迭代计数"""
        workflow = Workflow(
            "repeat",
            "重复访问工作流",
            loop_config=LoopControlConfig(
                max_iterations=10,
                detection_strategy=LoopDetectionStrategy.ITERATION_COUNT,
            ),
        )
        workflow.add_node(SimpleNode("repeat"))
        workflow.add_edge(
            "repeat",
            [
                ConditionalEdge(
                    "repeat",
                    lambda state: state.get("node_visit_history", {}).get("repeat", 0) < 2,
                    priority=0,
                ),
                ConditionalEdge(END, lambda state: True, priority=1),
            ],
        )
        workflow.set_start_node("repeat")
        workflow.compile()

        result = asyncio.run(workflow.run())

        self.assertEqual(result["status"], WorkflowStatus.COMPLETED)
        self.assertEqual(result["node_visit_history"]["repeat"], 2)
        self.assertEqual(result["loop_iteration_count"], 1)

    def test_conditional_edge_without_match_ends_workflow(self):
        """测试条件边无匹配时默认稳定结束"""
        workflow = Workflow("no_match", "无匹配条件工作流")
        workflow.add_node(SimpleNode("start"))
        workflow.add_edge("start", [ConditionalEdge(END, lambda state: False)])
        workflow.set_start_node("start")
        workflow.compile()

        result = asyncio.run(workflow.run())

        self.assertEqual(result["status"], WorkflowStatus.COMPLETED)
        self.assertEqual(result["execution_path"], ["start"])
        self.assertEqual(result["loop_iteration_count"], 0)

    def test_zero_start_time_is_reinitialized(self):
        """测试 start_time 为 0 时会被重置为当前时间"""
        workflow = Workflow("start_time", "开始时间测试")
        workflow.add_node(SimpleNode("start"))
        workflow.add_edge("start", END)
        workflow.set_start_node("start")
        workflow.compile()

        result = asyncio.run(workflow.run(WorkflowState(start_time=0)))
        summary = workflow.get_execution_summary(result)

        self.assertGreaterEqual(summary["duration_seconds"], 0)
        self.assertLess(summary["duration_seconds"], 60)


if __name__ == '__main__':
    unittest.main()
