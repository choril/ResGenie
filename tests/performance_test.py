"""ResGenie 工作流引擎性能测试"""
import os
import sys
import time
import asyncio
import statistics
from typing import Dict, Any

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["RESGENIE_ENV"] = "development"

from src.core.workflow import (
    Workflow, WorkflowNode, WorkflowState, WorkflowStatus
)
from src.core.logging import get_logger

logger = get_logger(__name__)

class TestNode(WorkflowNode):
    """测试节点"""
    
    def __init__(self, name: str = "test_node", sleep_time: float = 0.1):
        """初始化测试节点
        
        Args:
            name: 节点名称
            sleep_time: 模拟处理时间（秒）
        """
        self._name = name
        self.sleep_time = sleep_time
    
    @property
    def name(self) -> str:
        return self._name
    
    @property
    def description(self) -> str:
        return "测试节点"
    
    async def run(self, state: WorkflowState) -> WorkflowState:
        """执行节点逻辑"""
        state = await super().run(state)
        # 模拟处理时间
        await asyncio.sleep(self.sleep_time)
        return state

class TestNode2(WorkflowNode):
    """测试节点2"""
    
    def __init__(self, sleep_time: float = 0.1):
        """初始化测试节点
        
        Args:
            sleep_time: 模拟处理时间（秒）
        """
        self.sleep_time = sleep_time
    
    @property
    def name(self) -> str:
        return "test_node_2"
    
    @property
    def description(self) -> str:
        return "测试节点2"
    
    async def run(self, state: WorkflowState) -> WorkflowState:
        """执行节点逻辑"""
        state = await super().run(state)
        # 模拟处理时间
        await asyncio.sleep(self.sleep_time)
        return state

async def test_workflow_performance():
    """测试工作流性能"""
    results = {
        "node_count": [],
        "execution_times": [],
        "memory_usage": [],  # 占位符，实际需要使用内存监控工具
        "throughput": []
    }
    
    # 测试不同节点数量的性能
    for node_count in [2, 5, 10, 20]:
        logger.info(f"测试节点数量: {node_count}")
        
        # 创建工作流
        workflow = Workflow(
            name=f"performance_test_{node_count}",
            description=f"性能测试工作流 ({node_count} 节点)"
        )
        
        # 添加节点
        nodes = []
        for i in range(node_count):
            node = TestNode(name=f"node_{i}", sleep_time=0.01)
            workflow.add_node(node)
            nodes.append(node)
        
        # 添加边
        for i in range(node_count - 1):
            workflow.add_edge(f"node_{i}", f"node_{i+1}")
        
        # 设置起始节点
        workflow.set_start_node("node_0")
        
        # 编译工作流
        workflow.compile()
        
        # 运行多次取平均值
        execution_times = []
        for _ in range(10):
            start_time = time.time()
            
            # 运行工作流
            initial_state = WorkflowState(
                workflow_id=f"test_{node_count}_{_}",
                workflow_name=f"performance_test_{node_count}",
                status=WorkflowStatus.RUNNING,
                current_node="node_0",
                agent_states={},
                context={},
                error="",
                metadata={},
                step_count=0,
                start_time=start_time,
                end_time=0
            )
            
            await workflow.run(initial_state)
            
            end_time = time.time()
            execution_time = end_time - start_time
            execution_times.append(execution_time)
        
        # 计算统计数据
        avg_time = statistics.mean(execution_times)
        min_time = min(execution_times)
        max_time = max(execution_times)
        std_time = statistics.stdev(execution_times) if len(execution_times) > 1 else 0
        
        logger.info(f"节点数: {node_count}, 平均时间: {avg_time:.4f}s, 最小时间: {min_time:.4f}s, 最大时间: {max_time:.4f}s, 标准差: {std_time:.4f}s")
        
        # 记录结果
        results["node_count"].append(node_count)
        results["execution_times"].append({
            "average": avg_time,
            "min": min_time,
            "max": max_time,
            "std": std_time
        })
        
        # 计算吞吐量（每秒处理的工作流数）
        throughput = 1 / avg_time
        results["throughput"].append(throughput)
        logger.info(f"吞吐量: {throughput:.2f} 工作流/秒")
    
    # 生成性能报告
    generate_performance_report(results)

async def test_concurrent_workflows():
    """测试并发工作流性能"""
    logger.info("测试并发工作流性能")
    
    # 创建工作流
    workflow = Workflow(
        name="concurrent_test",
        description="并发测试工作流"
    )
    
    # 添加节点
    node1 = TestNode(sleep_time=0.05)
    node2 = TestNode2(sleep_time=0.05)
    workflow.add_node(node1).add_node(node2)
    workflow.add_edge("test_node", "test_node_2")
    workflow.set_start_node("test_node")
    workflow.compile()
    
    # 测试不同并发数
    for concurrency in [1, 5, 10, 20]:
        logger.info(f"测试并发数: {concurrency}")
        
        start_time = time.time()
        
        # 并发运行工作流
        tasks = []
        for i in range(concurrency):
            initial_state = WorkflowState(
                workflow_id=f"concurrent_{concurrency}_{i}",
                workflow_name="concurrent_test",
                status=WorkflowStatus.RUNNING,
                current_node="test_node",
                agent_states={},
                context={},
                error="",
                metadata={},
                step_count=0,
                start_time=start_time,
                end_time=0
            )
            tasks.append(workflow.run(initial_state))
        
        await asyncio.gather(*tasks)
        
        end_time = time.time()
        total_time = end_time - start_time
        throughput = concurrency / total_time
        
        logger.info(f"并发数: {concurrency}, 总时间: {total_time:.4f}s, 吞吐量: {throughput:.2f} 工作流/秒")

async def test_state_size_performance():
    """测试状态大小对性能的影响"""
    logger.info("测试状态大小对性能的影响")
    
    # 创建工作流
    workflow = Workflow(
        name="state_size_test",
        description="状态大小测试工作流"
    )
    
    # 添加节点
    node1 = TestNode(sleep_time=0.01)
    node2 = TestNode2(sleep_time=0.01)
    workflow.add_node(node1).add_node(node2)
    workflow.add_edge("test_node", "test_node_2")
    workflow.set_start_node("test_node")
    workflow.compile()
    
    # 测试不同状态大小
    for state_size in [10, 100, 1000, 10000]:
        logger.info(f"测试状态大小: {state_size} 条数据")
        
        # 创建大状态
        large_context = {f"key_{i}": f"value_{i}" for i in range(state_size)}
        
        start_time = time.time()
        
        # 运行工作流
        initial_state = WorkflowState(
            workflow_id=f"state_size_{state_size}",
            workflow_name="state_size_test",
            status=WorkflowStatus.RUNNING,
            current_node="test_node",
            agent_states={},
            context=large_context,
            error="",
            metadata={},
            step_count=0,
            start_time=start_time,
            end_time=0
        )
        
        await workflow.run(initial_state)
        
        end_time = time.time()
        execution_time = end_time - start_time
        
        logger.info(f"状态大小: {state_size}, 执行时间: {execution_time:.4f}s")


def generate_performance_report(results: Dict[str, Any]):
    """生成性能报告"""
    logger.info("\n=== 性能测试报告 ===")
    logger.info(f"测试时间: {time.strftime('%Y-%m-%d %H:%M:%S')}")
    logger.info("\n1. 节点数量性能测试:")
    
    for i, node_count in enumerate(results["node_count"]):
        exec_time = results["execution_times"][i]
        throughput = results["throughput"][i]
        logger.info(f"节点数: {node_count}")
        logger.info(f"  平均执行时间: {exec_time['average']:.4f}s")
        logger.info(f"  最小执行时间: {exec_time['min']:.4f}s")
        logger.info(f"  最大执行时间: {exec_time['max']:.4f}s")
        logger.info(f"  执行时间标准差: {exec_time['std']:.4f}s")
        logger.info(f"  吞吐量: {throughput:.2f} 工作流/秒")
    
    logger.info("\n=== 性能测试报告结束 ===")

async def main():
    """主函数"""
    logger.info("开始性能测试...")
    
    # 测试工作流性能
    await test_workflow_performance()
    
    # 测试并发性能
    await test_concurrent_workflows()
    
    # 测试状态大小性能（状态、上下文大小对性能的影响）
    await test_state_size_performance()
    
    logger.info("性能测试完成！")

if __name__ == "__main__":
    asyncio.run(main())
