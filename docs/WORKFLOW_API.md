# ResGenie 工作流引擎 API 文档

## 1. 当前状态

ResGenie 工作流引擎位于 `src.core.workflow`，基于 LangGraph 实现。当前已经提供基础编排能力，包括节点定义、普通边、条件边、状态传递、循环检测、执行摘要和工作流注册运行。

当前推荐导入方式：

```python
from src.core.workflow import (
    Workflow,
    WorkflowEngine,
    WorkflowNode,
    WorkflowState,
    WorkflowStatus,
    ConditionalEdge,
    LoopControlConfig,
    LoopDetectionStrategy,
)
```

> 注意：具体 Planner / Researcher / Analyzer / Writer 业务智能体尚未实现，当前工作流引擎主要作为基础框架和示例能力使用。

## 2. 核心组件

### 2.1 WorkflowNode

`WorkflowNode` 是工作流的基本执行单元。所有节点至少需要实现：

- `name`：节点唯一名称
- `description`：节点描述
- `run(state: WorkflowState) -> WorkflowState`：节点执行逻辑

默认 `run()` 会更新：

- `current_node`
- `step_count`
- `node_visit_history`
- `execution_path`

示例：

```python
class MyNode(WorkflowNode):
    @property
    def name(self) -> str:
        return "my_node"

    @property
    def description(self) -> str:
        return "我的自定义节点"

    async def run(self, state: WorkflowState) -> WorkflowState:
        state = await super().run(state)
        state["context"]["done"] = True
        return state
```

### 2.2 WorkflowState

`WorkflowState` 是节点间传递的全局状态。当前主要字段包括：

- `workflow_id`：工作流实例 ID
- `workflow_name`：工作流名称
- `status`：运行状态
- `current_node`：当前节点
- `agent_states`：各智能体状态映射
- `context`：业务上下文
- `error`：错误信息
- `metadata`：元数据
- `step_count`：执行步骤数
- `start_time`：开始时间戳
- `end_time`：结束时间戳
- `node_visit_history`：节点访问次数，例如 `{"planner": 1}`
- `loop_iteration_count`：循环重复次数，按“节点最大访问次数 - 1”计算
- `loop_detected`：是否检测到循环
- `execution_path`：节点执行路径

### 2.3 Workflow

`Workflow` 表示一个完整工作流定义。

常用方法：

- `add_node(node)`：添加节点
- `add_edge(source, target)`：添加普通边或条件边
- `set_start_node(node_name)`：设置起始节点
- `compile()`：编译为 LangGraph 图
- `run(initial_state=None)`：异步运行工作流
- `get_execution_summary(state)`：获取执行摘要

基本示例：

```python
from langgraph.graph import END
from src.core.workflow import Workflow, WorkflowNode, WorkflowState

class StartNode(WorkflowNode):
    @property
    def name(self) -> str:
        return "start"

    @property
    def description(self) -> str:
        return "开始节点"

    async def run(self, state: WorkflowState) -> WorkflowState:
        state = await super().run(state)
        state["context"]["message"] = "ok"
        return state

workflow = Workflow("simple", "简单工作流")
workflow.add_node(StartNode())
workflow.add_edge("start", END)
workflow.set_start_node("start")
workflow.compile()
result = await workflow.run()
```

### 2.4 ConditionalEdge

`ConditionalEdge` 用于条件分支。

字段：

- `target_node`：目标节点或 `END`
- `condition`：接收 `WorkflowState` 并返回布尔值的函数
- `description`：条件说明
- `priority`：优先级，数值越小越先判断

示例：

```python
workflow.add_edge(
    "review",
    [
        ConditionalEdge("rewrite", lambda state: not state["context"].get("passed"), priority=0),
        ConditionalEdge(END, lambda state: state["context"].get("passed"), priority=1),
    ],
)
```

如果条件边没有任何条件命中，当前实现会记录 warning，并默认结束到 `END`，避免返回 `None` 造成运行时异常。

### 2.5 LoopControlConfig 与 LoopDetector

循环控制配置：

```python
LoopControlConfig(
    max_iterations=10,
    max_node_visits=100,
    max_total_steps=1000,
    detection_strategy=LoopDetectionStrategy.COMBINED,
    enable_loop_detection=True,
    break_on_loop=True,
)
```

支持策略：

- `NODE_VISIT_COUNT`：按单节点访问次数检测
- `PATH_HISTORY`：按执行路径重复模式检测
- `ITERATION_COUNT`：按 `loop_iteration_count` 检测
- `COMBINED`：综合检测

`loop_iteration_count` 当前定义为：

```text
max(0, max(node_visit_history.values()) - 1)
```

因此线性工作流为 `0`，任一节点第二次访问时为 `1`。

### 2.6 WorkflowEngine

`WorkflowEngine` 负责注册和运行多个工作流：

```python
engine = WorkflowEngine()
engine.register_workflow(workflow)
result = await engine.run_workflow("simple")
```

常用方法：

- `register_workflow(workflow)`
- `get_workflow(workflow_name)`
- `get_workflows()`
- `run_workflow(workflow_name, initial_state=None)`
- `get_engine_info()`

## 3. 执行摘要

`Workflow.get_execution_summary(state)` 返回：

- `workflow_name`
- `status`
- `step_count`
- `loop_iteration_count`
- `duration_seconds`
- `node_visit_summary`
- `execution_path`
- `loop_detected`
- `error`

示例：

```python
summary = workflow.get_execution_summary(result)
print(summary["status"])
print(summary["execution_path"])
```

## 4. 当前限制

- 该模块是基础工作流框架，不包含具体学术研究业务逻辑。
- `agent_states` 字段已预留，但具体 Agent 接入仍需后续实现。
- 条件边无匹配时默认结束适合提升稳定性，但复杂业务仍建议显式配置默认分支。
- 数据库持久化、任务进度同步和报告生成尚未由工作流引擎自动完成。
