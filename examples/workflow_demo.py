"""ResGenie 工作流引擎使用示例

本示例展示了如何使用 ResGenie 工作流引擎框架创建和运行工作流，
特别演示了循环检测与控制机制。

示例场景：
1. 基本工作流 - 无循环的线性流程
2. 带迭代的工作流 - 受控的循环迭代
3. 循环检测示例 - 展示如何检测和处理无限循环
4. 复杂工作流 - 包含条件分支和循环的综合示例
"""
import os
import sys
import asyncio

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.core.workflow import (
    Workflow, WorkflowEngine, WorkflowNode, WorkflowState, WorkflowStatus,
    ConditionalEdge, LoopControlConfig, LoopDetectionStrategy,
    LoopDetectedError
)
from src.core.logging import get_logger

logger = get_logger(__name__)

class PlannerNode(WorkflowNode):
    """计划节点 - 负责任务规划和分解"""
    
    @property
    def name(self) -> str:
        return "planner"
    
    @property
    def description(self) -> str:
        return "任务规划与分解"
    
    async def run(self, state: WorkflowState) -> WorkflowState:
        state = await super().run(state)
        print("执行任务规划...")
        
        # 获取当前节点的执行次数
        node_visit_history = state.get("node_visit_history", {})
        iteration = node_visit_history.get(self.name, 0)
        
        if iteration == 0:
            # 第一次执行
            state["context"]["tasks"] = [
                "搜索相关文献",
                "分析文献内容",
                "生成调研报告"
            ]
            state["context"]["plan_completed"] = True
            state["context"]["iteration_needed"] = True
        else:
            # 后续执行
            review_passed = state.get("context", {}).get("review_passed", False)
            state["context"]["iteration_needed"] = not review_passed
            if review_passed:
                print(f"迭代 {iteration - 1} 完成，审核通过")
            else:
                print(f"迭代 {iteration - 1} 完成，准备进行下一次迭代")
        
        return state

class ResearcherNode(WorkflowNode):
    """研究节点 - 负责信息采集与检索"""
    
    @property
    def name(self) -> str:
        return "researcher"
    
    @property
    def description(self) -> str:
        return "信息采集与检索"
    
    async def run(self, state: WorkflowState) -> WorkflowState:
        state = await super().run(state)
        print("执行信息检索...")
        
        # 获取当前节点的执行次数
        node_visit_history = state.get("node_visit_history", {})
        iteration = node_visit_history.get(self.name, 0)
        
        state["context"]["research_results"] = {
            "papers": [f"论文{i}_{iteration}" for i in range(1, 4)],
            "websites": [f"网站{i}_{iteration}" for i in range(1, 3)]
        }
        state["context"]["research_completed"] = True
        
        return state

class AnalyzerNode(WorkflowNode):
    """分析节点 - 负责内容分析与摘要"""
    
    @property
    def name(self) -> str:
        return "analyzer"
    
    @property
    def description(self) -> str:
        return "内容分析与摘要"
    
    async def run(self, state: WorkflowState) -> WorkflowState:
        state = await super().run(state)
        print("执行内容分析...")
        
        # 获取当前节点的执行次数
        node_visit_history = state.get("node_visit_history", {})
        iteration = node_visit_history.get(self.name, 0)
        
        state["context"]["analysis_results"] = {
            "key_findings": [f"发现{i}_{iteration}" for i in range(1, 4)],
            "summary": f"分析摘要 (迭代 {iteration})"
        }
        state["context"]["analysis_completed"] = True
        
        return state

class WriterNode(WorkflowNode):
    """写作节点 - 负责报告生成与格式化"""
    
    @property
    def name(self) -> str:
        return "writer"
    
    @property
    def description(self) -> str:
        return "报告生成与格式化"
    
    async def run(self, state: WorkflowState) -> WorkflowState:
        state = await super().run(state)
        print("执行报告生成...")
        
        # 获取当前节点的执行次数
        node_visit_history = state.get("node_visit_history", {})
        iteration = node_visit_history.get(self.name, 0)
        
        state["context"]["report"] = {
            "title": f"研究报告 (迭代 {iteration})",
            "content": "这是完整的研究报告内容",
            "format": "markdown"
        }
        state["context"]["report_completed"] = True
        
        return state

class ReviewNode(WorkflowNode):
    """审核节点 - 负责报告审核"""
    
    @property
    def name(self) -> str:
        return "reviewer"
    
    @property
    def description(self) -> str:
        return "报告审核"
    
    async def run(self, state: WorkflowState) -> WorkflowState:
        state = await super().run(state)
        print("执行报告审核...")
        
        # 获取当前节点的执行次数
        node_visit_history = state.get("node_visit_history", {})
        iteration = node_visit_history.get(self.name, 0)
        max_iterations = state.get("context", {}).get("max_iterations", 3)
        
        if iteration < max_iterations:
            state["context"]["review_passed"] = False
            state["context"]["review_comments"] = f"需要改进 (迭代 {iteration}/{max_iterations})"
            print(f"审核未通过，需要迭代改进 ({iteration}/{max_iterations})")
        else:
            state["context"]["review_passed"] = True
            state["context"]["review_comments"] = "报告质量良好，审核通过"
            print(f"审核通过，迭代 {iteration} 完成")
        
        return state

class CounterNode(WorkflowNode):
    """计数器节点 - 用于演示循环检测"""
    
    def __init__(self, name: str = "counter"):
        self._name = name
        self._counter = 0
    
    @property
    def name(self) -> str:
        return self._name
    
    @property
    def description(self) -> str:
        return "计数器节点"
    
    async def run(self, state: WorkflowState) -> WorkflowState:
        state = await super().run(state)
        self._counter += 1
        state["context"]["counter"] = self._counter
        print(f"计数器: {self._counter}")
        return state

async def demo_basic_workflow():
    """演示基本工作流 - 无循环的线性流程"""
    print("=" * 60)
    print("示例 1: 基本工作流 - 无循环的线性流程")
    print("=" * 60)
    
    workflow = Workflow(
        name="basic_workflow",
        description="基本线性工作流"
    )
    
    planner = PlannerNode()
    researcher = ResearcherNode()
    analyzer = AnalyzerNode()
    writer = WriterNode()
    
    workflow.add_node(planner)
    workflow.add_node(researcher)
    workflow.add_node(analyzer)
    workflow.add_node(writer)
    
    workflow.add_edge("planner", "researcher")
    workflow.add_edge("researcher", "analyzer")
    workflow.add_edge("analyzer", "writer")
    
    workflow.set_start_node("planner")
    workflow.compile()
    
    result = await workflow.run()

    summary = workflow.get_execution_summary(result)
    print(f"执行摘要: {summary}")
    
    return result

async def demo_iterative_workflow():
    """演示带迭代的工作流 - 受控的循环迭代"""
    print("\n" + "=" * 60)
    print("示例 2: 带迭代的工作流 - 受控的循环迭代")
    print("=" * 60)
    
    loop_config = LoopControlConfig(
        max_iterations=5,
        max_node_visits=10,
        max_total_steps=50,
        detection_strategy=LoopDetectionStrategy.COMBINED,
        enable_loop_detection=True,
        break_on_loop=True
    )
    
    workflow = Workflow(
        name="iterative_workflow",
        description="带迭代的工作流",
        loop_config=loop_config
    )
    
    planner = PlannerNode()
    researcher = ResearcherNode()
    analyzer = AnalyzerNode()
    writer = WriterNode()
    reviewer = ReviewNode()
    
    workflow.add_node(planner)
    workflow.add_node(researcher)
    workflow.add_node(analyzer)
    workflow.add_node(writer)
    workflow.add_node(reviewer)
    
    workflow.add_edge("planner", "researcher")
    workflow.add_edge("researcher", "analyzer")
    workflow.add_edge("analyzer", "writer")
    workflow.add_edge("writer", "reviewer")
    
    def should_continue(state: WorkflowState) -> bool:
        review_passed = state.get("context", {}).get("review_passed", False)
        iteration_needed = state.get("context", {}).get("iteration_needed", True)
        return not review_passed and iteration_needed
    
    conditional_edges = [
        ConditionalEdge(
            target_node="planner",
            condition=should_continue,
            description="审核未通过，返回计划节点改进",
            priority=0
        ),
        ConditionalEdge(
            target_node="__end__",
            condition=lambda state: not should_continue(state),
            description="审核通过，结束工作流",
            priority=1
        )
    ]
    workflow.add_edge("reviewer", conditional_edges)
    
    workflow.set_start_node("planner")
    
    workflow.compile()
    
    initial_state = WorkflowState(
        workflow_id="iterative_workflow_001",
        workflow_name="iterative_workflow",
        status=WorkflowStatus.RUNNING,
        current_node="planner",
        agent_states={},
        context={
            "topic": "人工智能在医疗领域的应用",
            "max_iterations": 3
        },
        error="",
        metadata={},
        step_count=0,
        start_time=0,
        end_time=0
    )
    
    result = await workflow.run(initial_state)
    
    print(f"工作流状态: {result.get('status')}")
    print(f"执行步骤: {result.get('step_count')}")
    print(f"循环迭代次数: {result.get('loop_iteration_count')}")
    print(f"节点访问历史: {result.get('node_visit_history')}")
    print(f"执行路径: {' -> '.join(result.get('execution_path', []))}")
    

    return result

async def demo_loop_detection():
    """演示循环检测 - 展示如何检测和处理无限循环"""
    print("\n" + "=" * 60)
    print("示例 3: 循环检测 - 检测并中断无限循环")
    print("=" * 60)
    
    loop_config = LoopControlConfig(
        max_iterations=3,
        max_node_visits=5,
        max_total_steps=20,
        detection_strategy=LoopDetectionStrategy.COMBINED,
        enable_loop_detection=True,
        break_on_loop=True
    )
    
    workflow = Workflow(
        name="loop_detection_workflow",
        description="循环检测示例",
        loop_config=loop_config
    )
    
    counter1 = CounterNode("counter1")
    counter2 = CounterNode("counter2")
    
    workflow.add_node(counter1)
    workflow.add_node(counter2)
    
    workflow.add_edge("counter1", "counter2")
    workflow.add_edge("counter2", "counter1")
    
    workflow.set_start_node("counter1")
    
    workflow.compile()
    
    result = await workflow.run()
    
    print(f"工作流状态: {result.get('status')}")
    print(f"是否检测到循环: {result.get('loop_detected')}")
    print(f"执行步骤: {result.get('step_count')}")
    print(f"循环迭代次数: {result.get('loop_iteration_count')}")
    print(f"节点访问历史: {result.get('node_visit_history')}")
    print(f"错误信息: {result.get('error')}")
    
    return result

async def demo_no_break_loop():
    """演示不中断的循环检测 - 记录但不中断"""
    print("\n" + "=" * 60)
    print("示例 4: 不中断的循环检测 - 仅记录循环信息")
    print("=" * 60)
    
    loop_config = LoopControlConfig(
        max_iterations=2,
        max_node_visits=3,
        max_total_steps=10,
        detection_strategy=LoopDetectionStrategy.NODE_VISIT_COUNT,
        enable_loop_detection=True,
        break_on_loop=False
    )
    
    workflow = Workflow(
        name="no_break_loop_workflow",
        description="不中断循环检测示例",
        loop_config=loop_config
    )
    
    counter = CounterNode("loop_counter")
    end_node = CounterNode("end_node")
    
    workflow.add_node(counter)
    workflow.add_node(end_node)
    
    def should_continue_loop(state: WorkflowState) -> bool:
        counter = state.get("context", {}).get("counter", 0)
        return counter < 5
    
    conditional_edges = [
        ConditionalEdge(
            target_node="loop_counter",
            condition=should_continue_loop,
            description="继续循环",
            priority=0
        ),
        ConditionalEdge(
            target_node="end_node",
            condition=lambda state: not should_continue_loop(state),
            description="结束循环",
            priority=1
        )
    ]
    workflow.add_edge("loop_counter", conditional_edges)
    workflow.add_edge("end_node", "__end__")
    
    workflow.set_start_node("loop_counter")
    workflow.compile()
    
    result = await workflow.run()
    
    print(f"工作流状态: {result.get('status')}")
    print(f"是否检测到循环: {result.get('loop_detected')}")
    print(f"执行步骤: {result.get('step_count')}")
    print(f"节点访问历史: {result.get('node_visit_history')}")
    
    return result

async def demo_complex_workflow():
    """演示复杂工作流 - 包含条件分支和循环"""
    print("\n" + "=" * 60)
    print("示例 5: 复杂工作流 - 条件分支与循环综合")
    print("=" * 60)
    
    loop_config = LoopControlConfig(
        max_iterations=4,
        max_node_visits=8,
        max_total_steps=30,
        detection_strategy=LoopDetectionStrategy.COMBINED,
        enable_loop_detection=True,
        break_on_loop=True
    )
    
    workflow = Workflow(
        name="complex_workflow",
        description="复杂工作流示例",
        loop_config=loop_config
    )
    
    planner = PlannerNode()
    researcher = ResearcherNode()
    analyzer = AnalyzerNode()
    writer = WriterNode()
    reviewer = ReviewNode()
    
    workflow.add_node(planner)
    workflow.add_node(researcher)
    workflow.add_node(analyzer)
    workflow.add_node(writer)
    workflow.add_node(reviewer)
    
    workflow.add_edge("planner", "researcher")
    
    def need_more_research(state: WorkflowState) -> bool:
        results = state.get("context", {}).get("research_results", {})
        return len(results.get("papers", [])) < 5
    
    research_conditional = [
        ConditionalEdge(
            target_node="researcher",
            condition=need_more_research,
            description="需要更多研究",
            priority=0
        ),
        ConditionalEdge(
            target_node="analyzer",
            condition=lambda state: not need_more_research(state),
            description="研究充足，进入分析",
            priority=1
        )
    ]
    workflow.add_edge("researcher", research_conditional)
    
    workflow.add_edge("analyzer", "writer")
    workflow.add_edge("writer", "reviewer")
    
    def review_decision(state: WorkflowState) -> bool:
        return not state.get("context", {}).get("review_passed", False)
    
    review_conditional = [
        ConditionalEdge(
            target_node="planner",
            condition=review_decision,
            description="审核未通过，重新规划",
            priority=0
        ),
        ConditionalEdge(
            target_node="__end__",
            condition=lambda state: not review_decision(state),
            description="审核通过，完成",
            priority=1
        )
    ]
    workflow.add_edge("reviewer", review_conditional)
    
    workflow.set_start_node("planner")
    
    workflow.compile()
    
    workflow_info = workflow.get_workflow_info()
    print(f"工作流信息: {workflow_info}")
    
    initial_state = WorkflowState(
        workflow_id="complex_workflow_001",
        workflow_name="complex_workflow",
        status=WorkflowStatus.RUNNING,
        current_node="planner",
        agent_states={},
        context={
            "topic": "深度学习在自然语言处理中的应用",
            "max_iterations": 3
        },
        error="",
        metadata={
            "user_id": "user_001",
            "priority": "high"
        },
        step_count=0,
        start_time=0,
        end_time=0
    )
    
    result = await workflow.run(initial_state)
    
    print(f"工作流状态: {result.get('status')}")
    print(f"是否检测到循环: {result.get('loop_detected')}")
    print(f"执行步骤: {result.get('step_count')}")
    print(f"循环迭代次数: {result.get('loop_iteration_count')}")
    print(f"节点访问历史: {result.get('node_visit_history')}")
    
    summary = workflow.get_execution_summary(result)
    print(f"执行摘要: {summary}")       
    
    return result

async def demo_workflow_engine():
    """演示工作流引擎 - 管理多个工作流"""
    print("\n" + "=" * 60)
    print("示例 6: 工作流引擎 - 管理多个工作流")
    print("=" * 60)
    
    engine = WorkflowEngine()
    
    workflow1 = Workflow(
        name="simple_workflow_1",
        description="简单工作流1"
    )
    workflow1.add_node(PlannerNode())
    workflow1.add_node(WriterNode())
    workflow1.add_edge("planner", "writer")
    workflow1.set_start_node("planner")
    workflow1.compile()
    
    workflow2 = Workflow(
        name="simple_workflow_2",
        description="简单工作流2"
    )
    workflow2.add_node(ResearcherNode())
    workflow2.add_node(AnalyzerNode())
    workflow2.add_edge("researcher", "analyzer")
    workflow2.set_start_node("researcher")
    workflow2.compile()
    
    engine.register_workflow(workflow1)
    engine.register_workflow(workflow2)
    
    engine_info = engine.get_engine_info()
    print(f"引擎信息: {engine_info}")
    
    result1 = await engine.run_workflow("simple_workflow_1")
    print(f"工作流1状态: {result1.get('status')}")
    
    result2 = await engine.run_workflow("simple_workflow_2")
    print(f"工作流2状态: {result2.get('status')}")
    
    return engine

async def main():
    try:
        await demo_basic_workflow()
        await demo_iterative_workflow()
        await demo_loop_detection()
        await demo_no_break_loop()
        await demo_complex_workflow()
        await demo_workflow_engine()
        
    except Exception as e:
        logger.error(f"示例运行出错: {e}", exc_info=True)
        raise

if __name__ == "__main__":
    asyncio.run(main())
